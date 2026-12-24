"""Conditional internal transfer scenarios from explicitly releasable lots.

Only same planning branch and excluded source warehouse to eligible warehouse.
Source demand is not modelled: approved retention and lot release are required.
"""
import copy
import hashlib
import json
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text,ROLE_FOR_KIND
from supply_scenarios import evaluate as supply_evaluate
from supplier_portfolio import candidate_metrics,dominates
from reschedule import no_worse

ZERO=Decimal(0)
MAX_CANDIDATES=32
SCREENS=("new_purchases_only","negotiation_and_residual_new")

def parse(profile,snapshot,raw):
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","currency","source","source_policies","reference_costs","alternatives"},"Contrato de transferências inválido")
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"] and raw["currency"]=="BRL","Empresa, corte ou moeda divergente")
    require(not snapshot["data"].get("transfer_receipts") and not snapshot["data"].get("conditional_receipts"),"Use snapshot original")
    source=text(raw["source"],"Fonte do estudo")
    data=snapshot["data"]
    control=data.get("lot_control",{})
    locations={(x["sku"],x["location"]):x for x in control.get("excluded_locations",[])}
    lots={(x["sku"],x["id"]):x for x in control.get("exclusions",[]) if x["reason"]=="excluded_location"}
    require(isinstance(raw["source_policies"],list) and bool(raw["source_policies"]),"Informe origens homologadas")
    policies={}
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    for x in raw["source_policies"]:
        require(isinstance(x,dict) and set(x)=={"sku","location","unit","retained_quantity","releasable_lots","source"},"Política de origem incompleta")
        sku,loc=text(x["sku"],"SKU"),text(x["location"],"Local")
        key=(sku,loc)
        require(key in locations and key not in policies,"Origem excluída não conciliada ou duplicada")
        require(x["unit"]==data["products"][sku]["unit"],"Unidade de transferência divergente")
        retained=qty(x["retained_quantity"],"Retenção adicional")
        require(isinstance(x["releasable_lots"],dict) and bool(x["releasable_lots"]),"Informe liberação específica por lote")
        releasable={}
        for ref,value in x["releasable_lots"].items():
            lot=lots.get((sku,ref))
            require(lot is not None and lot["location"]==loc and lot["quality"]=="released" and lot["expiry"]>=first,"Lote sem liberação, vencido ou em outra origem: "+str(ref))
            amount=qty(value,"Quantidade autorizada",Decimal("0.000000001"))
            require(amount<=lot["quantity"],"Liberação excede saldo do lote")
            releasable[ref]=amount
        eligible=sum((x["quantity"] for (s,_),x in lots.items() if s==sku and x["location"]==loc and x["quality"]=="released" and x["expiry"]>=first),ZERO)
        loc_row=locations[key]
        cap=max(ZERO,eligible-loc_row["commitment"]-loc_row["reserve"]-retained)
        policies[key]={"cap":cap,"releasable":releasable,"source":text(x["source"],"Evidência de liberação e retenção")}
    costs={}
    require(isinstance(raw["reference_costs"],dict),"Custos de referência inválidos")
    for sku,x in raw["reference_costs"].items():
        require(sku in data["products"] and isinstance(x,dict) and set(x)=={"unit","unit_cost","source"} and x["unit"]==data["products"][sku]["unit"],"Custo/unidade de referência inválido")
        costs[sku]={"unit_cost":qty(x["unit_cost"],"Custo de compra de referência"),"source":text(x["source"],"Origem custo")}
    require(isinstance(raw["alternatives"],list) and 1<=len(raw["alternatives"])<=MAX_CANDIDATES,"Limite de alternativas inválido")
    dest_roles=profile["roles"]["warehouses"]
    alternatives=[("no_transfer",[])]
    ids={"no_transfer"}
    for a in raw["alternatives"]:
        require(isinstance(a,dict) and set(a)=={"id","moves"} and isinstance(a["moves"],list) and bool(a["moves"]),"Alternativa incompleta")
        aid=text(a["id"],"Alternativa")
        require(aid not in ids,"Alternativa duplicada")
        ids.add(aid)
        group=defaultdict(lambda:ZERO)
        allocated=defaultdict(lambda:ZERO)
        moves=[]
        move_ids=set()
        for m in a["moves"]:
            require(isinstance(m,dict) and set(m)=={"id","sku","origin","destination","lot","quantity","lead_days","payment_days","unit_cost","fixed_cost","source"},"Movimento incompleto")
            ref=text(m["id"],"Movimento")
            require(ref not in move_ids,"Movimento duplicado")
            move_ids.add(ref)
            sku,loc,lot_id=(text(m[k],k) for k in ("sku","origin","lot"))
            key=(sku,loc)
            require(key in policies and lot_id in policies[key]["releasable"],"Lote/origem não autorizado")
            policy=policies[key]
            require(data["products"][sku]["planning_enabled"],"SKU não planejado")
            destination=text(m["destination"],"Destino")
            require(destination in dest_roles[ROLE_FOR_KIND[data["products"][sku]["kind"]]],"Destino fora do papel elegível")
            for k in ("lead_days","payment_days"):
                require(type(m[k]) is int and 0<=m[k]<=3650,"Prazo inválido: "+k)
            due=(date.fromisoformat(first)+timedelta(days=m["lead_days"])).isoformat()
            lot=lots[sku,lot_id]
            require(due<=last and due<=lot["expiry"],"Transferência fora do horizonte ou vencida em trânsito")
            amount=qty(m["quantity"],"Quantidade",Decimal("0.000000001"))
            group[key]+=amount
            allocated[sku,lot_id]+=amount
            require(group[key]<=policy["cap"] and allocated[sku,lot_id]<=policy["releasable"][lot_id],"Transferência excede saldo liberável ou retenção da origem")
            cost=amount*qty(m["unit_cost"],"Custo variável de transferência")+qty(m["fixed_cost"],"Custo fixo")
            moves.append({"id":"transfer/"+ref,"sku":sku,"origin":loc,"destination":destination,"source_lot":lot_id,
                          "quantity":amount,"dispatch":first,"due":due,"expiry":lot["expiry"],"cost":cost,
                          "payment_date":(date.fromisoformat(first)+timedelta(days=m["payment_days"])).isoformat(),
                          "source":text(m["source"],"Cotação/rota")+" | "+policy["source"],"confirmed":False})
        alternatives.append((aid,sorted(moves,key=lambda x:x["id"])))
    return source,costs,alternatives

def replay_snapshot(snapshot,moves):
    s=copy.deepcopy(snapshot)
    if not moves:
        return s
    data=s["data"]
    c=data["lot_control"]
    lots={(x["sku"],x["id"]):x for x in c["exclusions"]}
    locations={(x["sku"],x["location"]):x for x in c["excluded_locations"]}
    total_before={k:v["physical"]+v["excluded"] for k,v in data["stock"].items()}
    dispatched=defaultdict(lambda:ZERO)
    for m in moves:
        q=m["quantity"]
        lots[m["sku"],m["source_lot"]]["quantity"]-=q
        locations[m["sku"],m["origin"]]["quantity"]-=q
        data["stock"][m["sku"]]["excluded"]-=q
        dispatched[m["sku"]]+=q
        require(lots[m["sku"],m["source_lot"]]["quantity"]>=ZERO and locations[m["sku"],m["origin"]]["quantity"]>=ZERO and data["stock"][m["sku"]]["excluded"]>=ZERO,"Saldo origem negativo")
    c["exclusions"]=[x for x in c["exclusions"] if x["quantity"]]
    data["transfer_receipts"]=copy.deepcopy(moves)
    for k,v in data["stock"].items():
        require(v["physical"]+v["excluded"]+dispatched[k]==total_before[k],"Conservação da transferência falhou")
    s["profile_hash"]=hashlib.sha256(json.dumps([s["profile_hash"],moves],sort_keys=True,default=str).encode()).hexdigest()
    return s

def evaluate(profile,data,raw):
    from pipeline import complete
    require(complete(data),"Pipeline original incompleto")
    snapshot=data["snapshot"]
    require(profile==data["profile"],"Perfil incompatível com pipeline")
    source,costs,alternatives=parse(profile,snapshot,raw)
    candidates=[]
    reference={}
    for aid,moves in alternatives:
        s=replay_snapshot(snapshot,moves)
        a=supply_evaluate(s,profile["planning_schedule"]["day_basis"],data["routes"],data["calendar"])
        cost=sum((m["cost"] for m in moves),ZERO)
        metrics={}
        for k in SCREENS:
            screen=a["screens"][k]
            m=candidate_metrics(screen,a["original_plan"] if k=="new_purchases_only" else a["scenario_plan"],{},costs)
            if aid=="no_transfer":
                reference[k]=screen
            else:
                base=reference[k]
                m["eligible"]=m["eligible"] and no_worse(base,screen) and {x["id"] for x in base["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}<={x["id"] for x in screen["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}
            m["transfer_cost"]=cost
            m["purchase_target_before_transfer_cost"]=m["new_target_cost"]
            m["purchase_included_before_transfer_cost"]=m["new_included_cost"]
            # Cost proxy: new purchase commitments plus incremental transfer
            # expense. Neither is a realized P&L or complete cash requirement.
            if m["new_target_cost"] is not None:
                m["new_target_cost"]+=cost
                m["new_included_cost"]+=cost
            m["negotiated_qty_by_sku"]={}
            if k=="negotiation_and_residual_new":
                for alloc in a["allocations"]:
                    sku=alloc["sku"]
                    m["negotiated_qty_by_sku"][sku]=m["negotiated_qty_by_sku"].get(sku,ZERO)+alloc["quantity"]
            m["transfer_events"]=[e for events in screen.get("lot_events",{}).values() for e in events if e["origin"]=="transfer_receipts"]
            metrics[k]=m
        candidates.append({"id":aid,"moves":moves,"screens":metrics})
    frontier={}
    for k in SCREENS:
        eligible=[x for x in candidates if x["screens"][k]["eligible"]]
        frontier[k]=[x["id"] for x in eligible if not any(dominates(y["screens"][k],x["screens"][k]) for y in eligible if y["id"]!=x["id"])]
    return {"company":snapshot["company_id"],"as_of":snapshot["snapshot_date"],"source":source,"candidates":candidates,"frontier":frontier,
            "limitations":["Somente mesma filial lógica; origem excluída explicitamente liberada e destino elegível agregado.",
                           "Expedição hipotética na data-base, chegada após lead em dias corridos, validade original preservada.",
                           "Retenção e liberação de lotes dependem de evidência externa; demanda da origem não é planejada.",
                           "Fronteira usa compromisso novo + custo de transferência, vencimento no destino, atraso e OP fixa. Não é lucro, caixa total ou economia realizada.",
                           "Saldo original imutável; sem movimento ERP, múltiplas filiais, roteirização ou otimização de quantidades."]}

def show(r):
    from financial import money
    print("FORJA | TRANSFERÊNCIAS CONDICIONAIS |",r["company"],r["as_of"],"|",r["source"])
    for c in r["candidates"]:
        print("CANDIDATO",c["id"],c["moves"])
        for key,m in c["screens"].items():
            print(key,"| compras novas:",money(m["purchase_included_before_transfer_cost"]),"| transferência:",money(m["transfer_cost"]),
                  "| proxy de custo:",money(m["new_included_cost"]),"| elegível:",m["eligible"],
                  "| atraso fim:",m["ending_backlog"],"| vencimentos:",m["expiry_by_sku"],"| OPs bloqueadas:",m["all_blocked_count"])
    print("FRONTEIRAS:",r["frontier"])
    for x in r["limitations"]:
        print("-",x)
