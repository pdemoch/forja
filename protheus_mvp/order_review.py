"""Single-order exception review against frozen MRP requirements.

Read-only synthetic MVP. Each alternative is independent, not a combined
plan. No ERP changes, no promise of supplier or machine availability.
"""
import argparse
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from normalizer import ROOT, ConfigurationError, Reader, REQUIRED, day, qty, text, require, load_profile, normalize
from planner import plan, working
from constraints import read_capacity, screen

ZERO = Decimal(0)

def lifecycle(profile, database):
    path = Path(database).resolve()
    require(path.is_file(), "Banco inexistente")
    states = profile["roles"]["states"]
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader = Reader(db,profile)
        result = []
        seen = set()
        for alias,prefix,kind,active in (("SC7","C7","purchase",("purchase_confirmed","purchase_pending")),
                                         ("SC2","C2","manufacture",("production_open","production_planned") if "production_planned" in states else ("production_open",))):
            fields = REQUIRED[alias]+(("C7_EMISSAO",) if alias=="SC7" else ())
            for r in reader.rows(alias,fields):
                raw = text(r["MVP_STATUS"],"Status")
                matches = [k for k in (*active,"closed","cancelled") if raw in states[k]]
                require(len(matches)==1,"Status ambíguo ou desconhecido: "+raw)
                total,done = qty(r[prefix+"_QUANT"],"Quantidade original"),qty(r[prefix+"_QUJE"],"Quantidade atendida")
                require(done<=total,"Quantidade atendida excede original")
                if alias=="SC7":
                    ref = text(r["C7_NUM"],"Pedido")+" / "+text(r["C7_ITEM"],"Item")
                    start = day(r["C7_EMISSAO"],"Emissão").isoformat()
                else:
                    ref = "".join(text(r[k],"Chave OP") for k in ("C2_NUM","C2_ITEM","C2_SEQUEN"))
                    start = day(r["C2_DATPRI"],"Início").isoformat()
                key=(kind,ref)
                require(key not in seen,"Chave de ordem duplicada: "+ref)
                seen.add(key)
                due=day(r[prefix+"_DATPRF"],"Data prevista").isoformat()
                require(start<=due,"Datas invertidas: "+ref)
                result.append({"kind":kind,"id":ref,"sku":text(r[prefix+"_PRODUTO"],"Produto"),
                               "start":start,"due":due,"status":matches[0],"quantity":total,
                               "completed":done,"remaining":total-done,"source":alias})
        return sorted(result,key=lambda r:(r["kind"],r["id"]))

def review(snapshot, planning, records, fixed_screen=None):
    require(planning["company_id"]==snapshot["company_id"] and planning["profile_hash"]==snapshot["profile_hash"] and
            planning["snapshot_date"]==snapshot["snapshot_date"] and planning["horizon_end"]==snapshot["horizon_end"],
            "Plano e snapshot incompatíveis")
    data=snapshot["data"]
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    dates=[r["date"] for r in next(iter(planning["inventory"].values()))["days"]]
    base={sku:{r["date"]:r["exposure"] for r in inv["days"]} for sku,inv in planning["inventory"].items()}
    safety={sku:inv["safety_stock"] for sku,inv in planning["inventory"].items()}
    firm={(kind,r["id"]):r for kind,rows in (("purchase",data["confirmed_receipts"]),("manufacture",data["production"])) for r in rows}
    pending={r["id"]:r for r in data["pending_purchases"]}
    blocked={r["id"][len("existing/"):]:r["reasons"] for r in (fixed_screen or {}).get("orders",[]) if r["origin"]=="existing" and r["status"]=="blocked"}
    def shortage(sku,balance):
        return max(ZERO,safety[sku]-balance)
    def events_for(record,new_due):
        # Move an existing receipt and, for OP, its remaining dated commitments
        # by the same calendar-day offset. Never modify the source snapshot.
        sku,old,amount=record["sku"],record["due"],record["remaining"]
        events=defaultdict(list)
        is_firm=(record["kind"],record["id"]) in firm
        if is_firm and first<=old<=last:
            events[sku].append((old,-amount))
        if new_due is not None:
            events[sku].append((new_due,amount))
        if record["kind"]=="manufacture":
            shift=(date.fromisoformat(new_due)-date.fromisoformat(old)).days if new_due else 0
            for c in data["commitments"]:
                if c["op_id"]!=record["id"]:
                    continue
                original=max(first,c["due"])
                if original<=last:
                    events[c["sku"]].append((original,c["quantity"]))
                if new_due is not None:
                    moved=(date.fromisoformat(c["due"])+timedelta(days=shift)).isoformat()
                    if not first<=moved<=last or not working(date.fromisoformat(moved),planning["day_basis"]):
                        return None
                    events[c["sku"]].append((moved,-c["quantity"]))
        return events
    def compare(record,new_due):
        events=events_for(record,new_due)
        if events is None:
            return None
        improved=False
        safe=True
        no_worse=True
        current_deficit=ZERO
        alternate_deficit=ZERO
        for sku,changes in events.items():
            for d in dates:
                before=base[sku][d]
                after=before+sum((q for when,q in changes if when<=d),ZERO)
                old,new=shortage(sku,before),shortage(sku,after)
                no_worse &= new<=old
                safe &= new==ZERO
                if sku==record["sku"]:
                    improved |= new<old
                    current_deficit=max(current_deficit,max(ZERO,-before))
                    alternate_deficit=max(alternate_deficit,max(ZERO,-after))
        return {"no_worse":bool(no_worse),"safe":bool(safe),"improved":bool(improved),
                "max_negative_before":current_deficit,"max_negative_after":alternate_deficit}
    result=[]
    for record in records:
        r=dict(record)
        sku,old,key=r["sku"],r["due"],(r["kind"],r["id"])
        r.update({"action":"maintain_review","suggested_due":None,"suggested_start":None,"impact":None,
                  "date_state":"past" if old<first else "beyond_horizon" if old>last else "in_horizon",
                  "review_required":True})
        def finish(action,reason,new_due=None,impact=None):
            r.update(action=action,reason=reason,suggested_due=new_due,impact=impact)
            if new_due and r["kind"]=="manufacture":
                shift=date.fromisoformat(new_due)-date.fromisoformat(old)
                r["suggested_start"]=(date.fromisoformat(r["start"])+shift).isoformat()
            result.append(r)
        if r["status"] in ("closed","cancelled"):
            finish("historical_only","Ordem encerrada/cancelada; diferença nominal não é saldo ativo.")
            continue
        if r["remaining"]==ZERO:
            finish("review_close_fulfilled","Ordem aberta totalmente atendida; verificar apontamentos e encerramento administrativo.")
            continue
        if old<first:
            finish("chase_overdue_purchase" if r["kind"]=="purchase" else "review_overdue_production",
                   "Saldo vencido não garante entrada; reconciliar recebimentos/apontamentos e obter nova data.")
            continue
        if r["kind"]=="manufacture" and r["start"]<first:
            finish("review_in_progress","Início anterior ao snapshot: confirmar execução e capacidade restantes antes de reprogramar.")
            continue
        if old>last:
            # Beyond the model horizon the requirements are incomplete; no
            # cancellation or postponement conclusion is permitted.
            finish("review_beyond_horizon","Ampliar horizonte antes de decidir sobre esta ordem.")
            continue
        if r["status"]=="production_planned":
            finish("review_planned_production","OP do plano mestre sem explosão; revisar cobertura virtual e capacidade antes de alterar.")
            continue
        if key not in firm and not (r["kind"]=="purchase" and r["id"] in pending):
            finish("review_unmatched","Ordem não reconciliada com o plano normalizado.")
            continue
        require(sku in base,"Produto sem projeção: "+sku)
        candidates=[d for d in dates if working(date.fromisoformat(d),planning["day_basis"])]
        earlier=[d for d in candidates if d<old]
        if r["kind"]=="manufacture":
            duration=date.fromisoformat(old)-date.fromisoformat(r["start"])
            earlier=[d for d in earlier if (date.fromisoformat(d)-duration).isoformat()>=first and
                     working(date.fromisoformat(d)-duration,planning["day_basis"])]
        # Try a late-enough earlier receipt that improves the SKU and does not
        # worsen any material's daily safety deficit.
        options=[]
        for d in earlier:
            impact=compare(r,d)
            if impact and impact["improved"] and impact["no_worse"]:
                options.append((d,impact))
        if options:
            # Maximize reduction of physical deficit; when tied, choose the
            # latest date that avoids unnecessary early inventory.
            target,impact=min(options,key=lambda x:(x[1]["max_negative_after"],-date.fromisoformat(x[0]).toordinal()))
            action="review_advance_purchase" if r["kind"]=="purchase" else "review_advance_production"
            finish(action,"Antecipação hipotética melhora exposição sem piorar déficits modelados; confirmar fornecedor ou recursos.",target,impact)
            continue
        if r["kind"]=="purchase" and r["id"] in pending:
            impact=compare(r,old)
            if impact and impact["improved"]:
                finish("review_confirm_purchase","Pedido pendente pode reduzir insuficiência; confirmar antes de emitir compra duplicada.",old,impact)
            else:
                finish("review_pending_purchase","Pedido sem confirmação; não é recebimento garantido.")
            continue
        if r["kind"]=="manufacture" and r["id"] in blocked:
            r["screen_reasons"]=blocked[r["id"]]
            finish("review_reschedule_production","Triagem das datas originais bloqueada; simular materiais e capacidade antes de definir nova data.")
            continue
        removal=compare(r,None)
        if removal and removal["safe"] and removal["no_worse"]:
            finish("review_close_surplus","Sem o saldo restante, requisitos congelados e segurança são atendidos no horizonte; verificar demanda posterior, compromissos e execução.",impact=removal)
            continue
        later=[d for d in candidates if d>old]
        if r["kind"]=="manufacture":
            duration=date.fromisoformat(old)-date.fromisoformat(r["start"])
            later=[d for d in later if working(date.fromisoformat(d)-duration,planning["day_basis"])]
        for d in reversed(later):
            impact=compare(r,d)
            if impact and impact["no_worse"]:
                finish("review_postpone_purchase" if r["kind"]=="purchase" else "review_postpone_production",
                       "Postergação isolada não piora déficits diários modelados; validar capacidade, fornecedor e outras ações.",d,impact)
                break
        else:
            finish("maintain_review","Não foi encontrada alteração isolada segura com os requisitos atuais.")
    return result

LABELS={
"review_planned_production":"REVISAR OP PLANEJADA",
"historical_only":"HISTÓRICO","review_close_fulfilled":"REVISAR ENCERRAMENTO (ATENDIDA)",
"chase_overdue_purchase":"COBRAR PEDIDO VENCIDO","review_overdue_production":"REVISAR OP VENCIDA",
"review_in_progress":"REVISAR OP EM ANDAMENTO","review_beyond_horizon":"AMPLIAR HORIZONTE",
"review_unmatched":"RECONCILIAR ORDEM","review_advance_purchase":"AVALIAR ANTECIPAÇÃO DE COMPRA",
"review_advance_production":"AVALIAR ANTECIPAÇÃO DE OP","review_confirm_purchase":"CONFIRMAR PEDIDO",
"review_pending_purchase":"REVISAR PEDIDO PENDENTE","review_reschedule_production":"REPROGRAMAR OP (REVISÃO)",
"review_close_surplus":"REVISAR ENCERRAMENTO POR EXCESSO","review_postpone_purchase":"AVALIAR POSTERGAÇÃO DE COMPRA",
"review_postpone_production":"AVALIAR POSTERGAÇÃO DE OP","maintain_review":"MANTER SOB REVISÃO"}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args=parser.parse_args()
    try:
        profile=load_profile(args.company)
        db=ROOT/(args.company+".sqlite")
        snapshot=normalize(profile,db)
        planning=plan(snapshot,profile["planning_schedule"]["day_basis"])
        routes,calendar=read_capacity(profile,db,snapshot)
        fixed=screen(snapshot,planning,routes,calendar,False)
        rows=review(snapshot,planning,lifecycle(profile,db),fixed)
        print("FORJA | CARTEIRA DE ORDENS — hipóteses individuais, somente leitura")
        print("Empresa:",args.company,"| Base:",snapshot["snapshot_date"],"| Horizonte:",snapshot["horizon_end"])
        for r in rows:
            print(r["source"],"|",r["id"],"|",r["sku"],"| saldo nominal:",r["remaining"],"| data:",r["due"],"|",LABELS[r["action"]])
            print(" ",r["reason"])
            if r["suggested_due"]:
                print("  Data alvo:",r["suggested_due"],"| início alvo:",r["suggested_start"] or "não aplicável")
            if r["impact"]:
                print("  Déficit máximo do SKU:",r["impact"]["max_negative_before"],"->",r["impact"]["max_negative_after"])
        print("\nAlternativas isoladas: não aplicar em conjunto sem recalcular. Sem confirmação de prazo, capacidade ou cancelamento.")
        print("Histórico: datas previstas e quantidades acumuladas, não datas reais de recebimento/encerramento.")
    except (ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
