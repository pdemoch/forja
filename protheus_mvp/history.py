"""Historical order/movement reconciliation for the synthetic MVP.

Dates are current planned dates, not original promises. SD1 posting date
is not guaranteed physical dock receipt; SD3 output is not a production
start/finish time log. No historical posting is reapplied to inventory.
"""
import argparse
import sqlite3
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
from statistics import median

from normalizer import ROOT, ConfigurationError, Reader, day, qty, text, require, normalize
from planner import working
from order_review import lifecycle
from strategy_demo import build_strategy

ZERO=Decimal(0)

def elapsed(start,end,basis):
    a,b=date.fromisoformat(start),date.fromisoformat(end)
    require(a<=b,"Datas históricas invertidas")
    if basis=="calendar_days":
        return (b-a).days
    return sum(working(a+timedelta(days=i),basis) for i in range(1,(b-a).days+1))

def reconcile(profile,database,snapshot):
    policy=profile["history_policy"]
    require(policy["receipt_mode"]=="positive_fixture_only","Política histórica não suportada")
    included=set(policy["production_receipt_types"])
    excluded=set(policy["production_nonreceipt_types"])
    require(bool(included) and not included&excluded,"Tipos de movimento conflitantes")
    minimum=policy["min_complete_purchase_samples"]
    require(type(minimum) is int and minimum>=2,"Amostra mínima inválida")
    basis=profile["planning_schedule"]["day_basis"]
    require(basis in ("weekdays","calendar_days"),"Base de dias inválida")
    cutoff=snapshot["snapshot_date"]
    records=lifecycle(profile,database)
    lookup={(r["kind"],r["id"]):r for r in records}
    require(len(lookup)==len(records),"Ordens duplicadas")
    postings=defaultdict(list)
    issues=defaultdict(list)
    global_issues=[]
    metadata={}
    supplier_leads={}
    supplier_names={}
    seen=set()
    path=Path(database).resolve()
    require(path.is_file(),"Banco inexistente")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader=Reader(db,profile)
        for r in reader.rows("SC7",("C7_NUM","C7_ITEM","C7_LOCAL","C7_FORNECE","C7_LOJA")):
            key=("purchase",text(r["C7_NUM"],"PC")+" / "+text(r["C7_ITEM"],"Item"))
            require(key not in metadata,"PC duplicado")
            metadata[key]={"location":text(r["C7_LOCAL"],"Armazém"),"supplier":text(r["C7_FORNECE"],"Fornecedor")+"/"+text(r["C7_LOJA"],"Loja")}
        for r in reader.rows("SC2",("C2_NUM","C2_ITEM","C2_SEQUEN","C2_LOCAL")):
            key=("manufacture","".join(text(r[k],"OP") for k in ("C2_NUM","C2_ITEM","C2_SEQUEN")))
            require(key not in metadata,"OP duplicada")
            metadata[key]={"location":text(r["C2_LOCAL"],"Armazém")}
        for r in reader.rows("SA2",("A2_COD","A2_LOJA","A2_NOME")):
            key=text(r["A2_COD"],"Fornecedor")+"/"+text(r["A2_LOJA"],"Loja")
            require(key not in supplier_names,"Fornecedor duplicado")
            supplier_names[key]=text(r["A2_NOME"],"Nome fornecedor")
        for r in reader.rows("SA5",("A5_PRODUTO","A5_FORNECE","A5_LOJA","MVP_LEAD_DAYS")):
            key=(text(r["A5_PRODUTO"],"SKU"),text(r["A5_FORNECE"],"Fornecedor")+"/"+text(r["A5_LOJA"],"Loja"))
            require(key not in supplier_leads,"Parâmetro fornecedor duplicado")
            supplier_leads[key]=qty(r["MVP_LEAD_DAYS"],"Lead time fornecedor")
        def add(key,doc,identity,sku,location,amount,when,unknown=False):
            require(identity not in seen,"Movimentação duplicada: "+doc)
            seen.add(identity)
            if when>=cutoff:
                global_issues.append({"type":"posting_at_or_after_snapshot","document":doc,"order_id":key[1]})
                if key in lookup:
                    issues[key].append("posting_at_or_after_snapshot")
                return
            if key not in lookup:
                global_issues.append({"type":"unlinked_movement","document":doc,"order_id":key[1]})
                return
            if unknown:
                issues[key].append("unmapped_movement_type")
                return
            if sku!=lookup[key]["sku"] or location!=metadata[key]["location"]:
                issues[key].append("movement_sku_or_location_mismatch")
                return
            postings[key].append({"document":doc,"date":when,"quantity":amount})
        for r in reader.rows("SD1",("D1_DOC","D1_ITEM","D1_COD","D1_LOCAL","D1_QUANT","D1_DTDIGIT","D1_PEDIDO","D1_ITEMPC")):
            doc=text(r["D1_DOC"],"Documento SD1")
            item=text(r["D1_ITEM"],"Item SD1")
            key=("purchase",str(r["D1_PEDIDO"] or "").strip()+" / "+str(r["D1_ITEMPC"] or "").strip())
            add(key,doc+"/"+item,("SD1",doc,item),text(r["D1_COD"],"SKU"),text(r["D1_LOCAL"],"Armazém"),
                qty(r["D1_QUANT"],"Recebimento SD1"),day(r["D1_DTDIGIT"],"Data SD1").isoformat())
        for r in reader.rows("SD3",("D3_DOC","D3_COD","D3_LOCAL","D3_QUANT","D3_EMISSAO","D3_TM","D3_OP")):
            tm=text(r["D3_TM"],"Tipo SD3")
            if tm in excluded:
                continue
            doc=text(r["D3_DOC"],"Documento SD3")
            sku=text(r["D3_COD"],"SKU")
            key=("manufacture",str(r["D3_OP"] or "").strip())
            add(key,doc,("SD3",doc,sku,key[1]),sku,text(r["D3_LOCAL"],"Armazém"),
                qty(r["D3_QUANT"],"Apontamento SD3"),day(r["D3_EMISSAO"],"Data SD3").isoformat(),tm not in included)
        from procurement import request_history
        sc_cycle=request_history(profile,reader,snapshot)
    rows=[]
    for r in records:
        key=(r["kind"],r["id"])
        events=sorted(postings[key],key=lambda x:(x["date"],x["document"]))
        total=sum((e["quantity"] for e in events),ZERO)
        problems=list(issues[key])
        if total!=r["completed"]:
            problems.append("movement_total_differs_from_order")
        if r["kind"]=="purchase" and any(e["date"]<r["start"] for e in events):
            problems.append("receipt_before_issue")
        if r["kind"]=="manufacture" and any(e["date"]<r["start"] for e in events):
            problems.append("output_before_current_planned_start")
        if r["kind"]=="purchase" and metadata[key]["supplier"] not in supplier_names:
            problems.append("unknown_supplier")
        cumulative=ZERO
        full_date=None
        for e in events:
            cumulative+=e["quantity"]
            if cumulative>=r["quantity"] and full_date is None and r["quantity"]>ZERO:
                full_date=e["date"]
        reconciled=not problems
        full=bool(full_date) and reconciled and r["quantity"]==total
        mature=r["due"]<cutoff
        # Historical performance cohort: closed and due before cutoff.
        # Cancelled, open, inconsistent and non-mature records are excluded.
        eligible=r["status"]=="closed" and mature and reconciled and r["quantity"]>ZERO
        on_time_full=bool(full and full_date<=r["due"]) if eligible else None
        row={**r,"supplier":metadata[key].get("supplier"),"movement_total":total,"movements":events,
             "first_posting":events[0]["date"] if events else None,
             "last_posting":events[-1]["date"] if events else None,
             "full_posting_date":full_date if full else None,"reconciled":reconciled,"issues":sorted(set(problems)),
             "eligible_closed_cohort":eligible,"on_time_full_vs_current_due":on_time_full,
             "actual_lead_days":elapsed(r["start"],full_date,basis) if eligible and full and r["kind"]=="purchase" else None,
             "completion_deviation_calendar_days":(date.fromisoformat(full_date)-date.fromisoformat(r["due"])).days if eligible and full else None}
        rows.append(row)
    groups=defaultdict(list)
    for r in rows:
        if r["eligible_closed_cohort"]:
            groups[(r["kind"],r["sku"],r["supplier"])].append(r)
    indicators=[]
    for (kind,sku,supplier),group in sorted(groups.items(),key=lambda x:str(x[0])):
        leads=[r["actual_lead_days"] for r in group if r["actual_lead_days"] is not None]
        deviations=[r["completion_deviation_calendar_days"] for r in group if r["completion_deviation_calendar_days"] is not None]
        configured=supplier_leads.get((sku,supplier)) if kind=="purchase" else None
        observed=median(leads) if leads else None
        indicators.append({"kind":kind,"sku":sku,"supplier":supplier,"supplier_name":supplier_names.get(supplier),
                           "eligible_closed":len(group),"full":sum(r["full_posting_date"] is not None for r in group),
                           "on_time_full":sum(r["on_time_full_vs_current_due"] for r in group),
                           "incomplete_closed":sum(r["full_posting_date"] is None for r in group),
                           "lead_samples":len(leads),"observed_lead_median":observed,"configured_supplier_lead":configured,
                           "median_completion_deviation_calendar_days":median(deviations) if deviations else None,
                           "parameter_review":("review" if observed is not None and configured is not None and observed!=configured else "no_difference")
                               if kind=="purchase" and len(leads)>=minimum and configured is not None else "insufficient_evidence"})
    return {"company_id":snapshot["company_id"],"cutoff_exclusive":cutoff,"day_basis":basis,"orders":rows,
            "indicators":indicators,"unlinked_or_future_movements":global_issues,"audit":reader.audit,
            "minimum_complete_purchase_samples":minimum,"purchase_cycle":sc_cycle}

def show(r):
    print("FORJA | HISTÓRICO OPERACIONAL — reconciliação de movimentos")
    print("Empresa:",r["company_id"],"| Movimentos anteriores a:",r["cutoff_exclusive"],"| Base de prazo:",r["day_basis"])
    print("\nORDEM | SKU | Status | Original | Apontado no pedido/OP | Movimentos | Data prevista atual | Data total observada")
    for row in r["orders"]:
        print(" | ".join(str(row[k]) for k in ("id","sku","status","quantity","completed","movement_total","due","full_posting_date")))
        if row["issues"]:
            print("  REVISAR:",", ".join(row["issues"]))
    print("\nINDICADORES | Tipo | SKU | Fornecedor | Encerradas elegíveis | Completas | Completas no prazo atual | Lead mediano | Lead cadastrado")
    for row in r["indicators"]:
        print(" | ".join(str(row[k]) for k in ("kind","sku","supplier","eligible_closed","full","on_time_full","observed_lead_median","configured_supplier_lead")))
        print("  Revisão de parâmetros:",row["parameter_review"],"| Amostras completas:",row["lead_samples"])
    for x in r["unlinked_or_future_movements"]:
        print("REVISAR MOVIMENTO:",x)
    print("\nNão é OTIF contratual: datas prometidas originais e histórico de reprogramação não estão disponíveis.")
    print("SD1 usa data de digitação e SD3 data do movimento; não medem horário real nem tempo efetivo de fabricação.")
    print("Movimentos históricos não são somados ao estoque atual. Sem ajuste automático de parâmetro ou escrita no ERP.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args=parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"history.sqlite"
            profile=build_strategy(args.company,path)
            show(reconcile(profile,path,normalize(profile,path)))
    except (ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
