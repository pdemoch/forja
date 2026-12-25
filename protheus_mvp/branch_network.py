"""Two independently normalized branches, explicit conditional lot transfers.

Protect the origin's own planning, no cross-legal-entity or ERP movement.
"""
import copy
import hashlib
import json
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text,ROLE_FOR_KIND
from pipeline import complete
from supply_scenarios import evaluate as replay
from supplier_portfolio import candidate_metrics
from commercial_service import eligible
from reschedule import no_worse,passed

ZERO=Decimal(0)
SCREENS=("new_purchases_only","negotiation_and_residual_new")

def clean(origin,destination,raw):
    require(complete(origin) and complete(destination),"Filial sem pipeline completo")
    a,b=origin["snapshot"],destination["snapshot"]
    require(a["company_id"]!=b["company_id"] and a["snapshot_date"]==b["snapshot_date"] and a["horizon_end"]==b["horizon_end"],"Escopos de filial/corte/horizonte incompatíveis")
    require(isinstance(raw,dict) and set(raw)=={"legal_company","origin","destination","as_of","source","same_owner_attested","retention","reference_costs","alternatives"},"Contrato de rede incompleto")
    require(raw["same_owner_attested"] is True and raw["origin"]==a["company_id"] and raw["destination"]==b["company_id"] and raw["as_of"]==a["snapshot_date"],"Identidade/titularidade não homologada")
    legal=text(raw["legal_company"],"Empresa legal")
    source=text(raw["source"],"Evidência de titularidade e rota")
    require(isinstance(raw["retention"],dict) and bool(raw["retention"]),"Retenção e liberação por SKU obrigatórias")
    require(isinstance(raw["reference_costs"],dict) and set(raw["reference_costs"])=={a["company_id"],b["company_id"]},"Custos por filial obrigatórios")
    costs={}
    for s in (a,b):
        values=raw["reference_costs"][s["company_id"]]
        require(isinstance(values,dict),"Custos por SKU inválidos")
        costs[s["company_id"]]={}
        for sku,x in values.items():
            require(sku in s["data"]["products"] and isinstance(x,dict) and set(x)=={"unit","unit_cost","source"} and x["unit"]==s["data"]["products"][sku]["unit"],"Custo/UM inválido")
            costs[s["company_id"]][sku]={"unit_cost":qty(x["unit_cost"],"Custo de compra BRL"),"source":text(x["source"],"Fonte")}
    control=a["data"].get("lot_control",{})
    tracked=b["data"].get("lot_control",{}).get("policy",{})
    lots={(sku,x["id"]):x for sku,rows in control.get("opening",{}).items() for x in rows}
    retained={}
    for sku,x in raw["retention"].items():
        require(sku in control.get("policy",{}) and sku in tracked and isinstance(x,dict) and set(x)=={"unit","additional_quantity","released_lots","source"},"SKU não rastreado em ambas ou política incompleta")
        pa,pb=a["data"]["products"][sku],b["data"]["products"][sku]
        require(pa["unit"]==pb["unit"]==x["unit"] and pa["kind"]==pb["kind"] and pa["planning_enabled"] and pb["planning_enabled"],"SKU/UM/papel divergente entre filiais")
        reserve=qty(x["additional_quantity"],"Retenção adicional")
        require(isinstance(x["released_lots"],dict) and bool(x["released_lots"]),"Liberação por lote obrigatória")
        released={}
        for ref,value in x["released_lots"].items():
            require((sku,ref) in lots,"Lote não elegível na origem")
            q=qty(value,"Liberação",Decimal("0.000000001"))
            require(q<=lots[sku,ref]["quantity"],"Liberação excede lote")
            released[ref]=q
        stock=a["data"]["stock"][sku]
        cap=max(ZERO,stock["physical"]-stock["reported_commitment"]-pa["safety_stock"]-reserve)
        retained[sku]={"cap":cap,"released":released,"source":text(x["source"],"Evidência liberação")}
    require(isinstance(raw["alternatives"],list) and 1<=len(raw["alternatives"])<=16,"Limite de alternativas inválido")
    alternatives=[("no_transfer",[])]
    seen={"no_transfer"}
    first,last=a["snapshot_date"],a["horizon_end"]
    for x in raw["alternatives"]:
        require(isinstance(x,dict) and set(x)=={"id","moves"} and isinstance(x["moves"],list) and bool(x["moves"]),"Alternativa incompleta")
        key=text(x["id"],"Alternativa")
        require(key not in seen,"Alternativa duplicada")
        seen.add(key)
        moves=[]
        refs=set()
        totals=defaultdict(lambda:ZERO)
        by_lot=defaultdict(lambda:ZERO)
        for m in x["moves"]:
            require(isinstance(m,dict) and set(m)=={"id","sku","source_lot","destination_location","quantity","lead_days","payment_days","unit_cost","fixed_cost","source"},"Movimento entre filiais incompleto")
            ref=text(m["id"],"Movimento")
            sku=m["sku"]
            lot=m["source_lot"]
            require(ref not in refs and sku in retained and lot in retained[sku]["released"],"Movimento duplicado ou lote não liberado")
            refs.add(ref)
            dest=text(m["destination_location"],"Armazém destino")
            require(dest in destination["profile"]["roles"]["warehouses"][ROLE_FOR_KIND[b["data"]["products"][sku]["kind"]]],"Armazém destino inelegível")
            require(type(m["lead_days"]) is int and 1<=m["lead_days"]<=365 and type(m["payment_days"]) is int and 0<=m["payment_days"]<=3650,"Prazo inválido")
            due=(date.fromisoformat(first)+timedelta(days=m["lead_days"])).isoformat()
            expiry=lots[sku,lot]["expiry"]
            require(due<=last and due<=expiry,"Transferência vencida em trânsito ou fora do horizonte")
            q=qty(m["quantity"],"Quantidade",Decimal("0.000000001"))
            totals[sku]+=q
            by_lot[sku,lot]+=q
            require(totals[sku]<=retained[sku]["cap"] and by_lot[sku,lot]<=retained[sku]["released"][lot],"Transferência excede reserva/liberação")
            moves.append({"id":"network/"+ref,"sku":sku,"source_lot":lot,"origin":lots[sku,lot]["location"],"destination":dest,
                          "quantity":q,"dispatch":first,"due":due,"expiry":expiry,"confirmed":False,
                          "cost":q*qty(m["unit_cost"],"Frete variável")+qty(m["fixed_cost"],"Frete fixo"),
                          "payment_date":(date.fromisoformat(first)+timedelta(days=m["payment_days"])).isoformat(),
                          "source":text(m["source"],"Fonte rota")+" | "+retained[sku]["source"]})
        alternatives.append((key,moves))
    return legal,source,costs,alternatives

def alter(origin,destination,moves):
    a,b=copy.deepcopy(origin),copy.deepcopy(destination)
    if not moves:
        return a,b
    d=a["data"]
    e=b["data"]
    require(not d.get("transfer_receipts") and not e.get("transfer_receipts"),"Use snapshots sem transferências anteriores")
    totals=defaultdict(lambda:ZERO)
    for m in moves:
        sku=m["sku"]
        lot=next(x for x in d["lot_control"]["opening"][sku] if x["id"]==m["source_lot"])
        lot["quantity"]-=m["quantity"]
        d["stock"][sku]["physical"]-=m["quantity"]
        totals[sku]+=m["quantity"]
        require(lot["quantity"]>=ZERO and d["stock"][sku]["physical"]>=ZERO,"Saldo de origem negativo")
    for sku,q in totals.items():
        d["lot_control"]["opening"][sku]=[x for x in d["lot_control"]["opening"][sku] if x["quantity"]]
        require(origin["data"]["stock"][sku]["physical"]==d["stock"][sku]["physical"]+q,"Conservação de expedição")
    e["transfer_receipts"]=copy.deepcopy(moves)
    for s in (a,b):
        s["profile_hash"]=hashlib.sha256(json.dumps([s["profile_hash"],moves],sort_keys=True,default=str).encode()).hexdigest()
    return a,b

def nonincrease(a,b):
    return all(b.get(k,ZERO)<=a.get(k,ZERO) for k in set(a)|set(b))

def allocation_qty(a):
    result=defaultdict(lambda:ZERO)
    for x in a["allocations"]:
        result[x["order_id"]]+=x["quantity"]
    return result

def protect_origin(snapshot,baseline,changed,base_m,new_m,base_a,new_a,scenario):
    reasons=[]
    if not no_worse(baseline,changed) or not passed(baseline)<=passed(changed):
        reasons.append("origin_service_or_orders")
    if not nonincrease(base_m["new_target_qty"],new_m["new_target_qty"]) or not nonincrease(base_m["new_included_qty"],new_m["new_included_qty"]):
        reasons.append("origin_new_purchase_increase")
    if scenario=="negotiation_and_residual_new" and not nonincrease(allocation_qty(base_a),allocation_qty(new_a)):
        reasons.append("origin_negotiation_increase")
    for old,new in zip(baseline["inventory"],changed["inventory"]):
        require(old["date"]==new["date"],"Horizonte divergente")
        if any(max(ZERO,snapshot["data"]["products"][sku]["safety_stock"]-new["stock"][sku])>max(ZERO,snapshot["data"]["products"][sku]["safety_stock"]-q) for sku,q in old["stock"].items()):
            reasons.append("origin_safety_shortfall")
            break
    return reasons

def evaluate(origin,destination,raw,trace_cost=False):
    legal,source,costs,alternatives=clean(origin,destination,raw)
    snaps=(origin["snapshot"],destination["snapshot"])
    inputs=(origin,destination)
    candidates=[]
    base=None
    for key,moves in alternatives:
        altered=alter(*snaps,moves)
        if trace_cost:
            for snapshot in altered:
                snapshot["data"]["manufacturing_cost_trace"]=True
        analyses=[replay(s,d["profile"]["planning_schedule"]["day_basis"],d["routes"],d["calendar"]) for s,d in zip(altered,inputs)]
        screens={}
        for name in SCREENS:
            rows=[x["screens"][name] for x in analyses]
            metrics=[candidate_metrics(row,a["original_plan"] if name=="new_purchases_only" else a["scenario_plan"],{},costs[s["company_id"]]) for row,a,s in zip(rows,analyses,altered)]
            reasons=[]
            if any(not x["eligible"] for x in metrics):
                reasons.append("missing_cost_or_mandatory_service")
            if base is not None:
                b_rows=[x["screens"][name] for x in base["analyses"]]
                b_metrics=base["screens"][name]["branches"]
                reasons+=protect_origin(snaps[0],b_rows[0],rows[0],b_metrics[snaps[0]["company_id"]],metrics[0],base["analyses"][0],analyses[0],name)
                if not no_worse(b_rows[1],rows[1]) or not {x["id"] for x in b_rows[1]["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}<={x["id"] for x in rows[1]["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}:
                    reasons.append("destination_service_or_orders")
            cost=sum((m["cost"] for m in moves),ZERO)
            proxy=None if any(x["new_included_cost"] is None for x in metrics) else sum((x["new_included_cost"] for x in metrics),ZERO)+cost
            screens[name]={"eligible":not reasons,"reasons":reasons,"transfer_cost":cost,"new_purchase_plus_transfer":proxy,
                           "branches":{s["company_id"]:m for s,m in zip(altered,metrics)}}
        result={"id":key,"moves":moves,"screens":screens,"analyses":analyses}
        candidates.append(result)
        if base is None:
            base=result
    return {"legal_company":legal,"source":source,"as_of":snaps[0]["snapshot_date"],"candidates":candidates,
            "eligible":{name:[c["id"] for c in candidates if c["screens"][name]["eligible"]] for name in SCREENS},
            "limitations":["Duas filiais independentes de uma titularidade declarada, transferência unidirecional de lote liberado; não é otimização global de rede.",
                           "Origem recalculada com retirada no corte, destino recebe na chegada, validade original preservada.",
                           "Não piorar serviço, OPs previamente viáveis, segurança ou compra/negociação na origem, nem serviço/OP fixa no destino.",
                           "Custo combinado de novas compras + transporte é proxy, não margem ou caixa consolidado; custo fiscal e titularidade exigem validação.",
                           "Sem compartilhamento de recursos, fornecedores, BOM ou documentos entre filiais; não autoriza movimento."]}

def show(r):
    from financial import money
    print("FORJA | REDE DE FILIAIS |",r["legal_company"],r["as_of"])
    for c in r["candidates"]:
        for name,m in c["screens"].items():
            print(c["id"],name,"| elegível",m["eligible"],"| compras + transporte",money(m["new_purchase_plus_transfer"]),"| restrições",m["reasons"])
    print("ELEGÍVEIS:",r["eligible"])
    for line in r["limitations"]:
        print("-",line)
