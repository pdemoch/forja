"""Explicit lot and procurement cycle policies, no ERP writes.
Selected supplier is a planning assumption, not a sourcing award.
"""
from decimal import Decimal,ROUND_CEILING
from collections import defaultdict
from statistics import median
from datetime import date,timedelta
from normalizer import require,qty,text,day,index_unique

ZERO=Decimal(0)
STAGES=("request_to_order_days","order_approval_days","dispatch_days")
HISTORY_SC1=("C1_NUM","C1_ITEM","C1_PRODUTO","C1_EMISSAO","MVP_STATUS")
HISTORY_SC7=("C7_NUM","C7_ITEM","C7_PRODUTO","C7_EMISSAO","C7_NUMSC","C7_ITEMSC","C7_FORNECE","C7_LOJA","MVP_STATUS")

def whole_days(value,label):
    n=qty(value,label)
    require(n==n.to_integral_value() and n<=3650,label+": dias inteiros de 0 a 3650")
    return int(n)

def apply_policy(profile,reader,products):
    raw=profile.get("supply_parameters")
    if raw is None:
        return
    require(isinstance(raw,dict) and set(raw)=={"items"} and isinstance(raw["items"],dict),"Política de lotes/prazos inválida")
    selected=raw["items"]
    require(set(selected)<=set(products),"SKU de política não cadastrado")
    leads={}
    suppliers={}
    if any(products[k]["kind"]=="raw" for k in selected):
        suppliers=index_unique(reader.rows("SA2",("A2_COD","A2_LOJA","A2_NOME")),lambda r:(text(r["A2_COD"],"Fornecedor"),text(r["A2_LOJA"],"Loja")),"SA2")
        leads=index_unique(reader.rows("SA5",("A5_PRODUTO","A5_FORNECE","A5_LOJA","MVP_LEAD_DAYS")),lambda r:(text(r["A5_PRODUTO"],"SKU"),text(r["A5_FORNECE"],"Fornecedor"),text(r["A5_LOJA"],"Loja")),"SA5")
    for sku,r in selected.items():
        p=products[sku]
        common={"unit","minimum_lot","lot_multiple","source"}
        extra={"supplier_code","supplier_store",*STAGES} if p["kind"]=="raw" else set()
        require(isinstance(r,dict) and set(r)==common|extra,sku+": campos de política inválidos")
        require(r["unit"]==p["unit"],sku+": unidade de lote divergente")
        p["minimum_lot"]=qty(r["minimum_lot"],sku+" lote mínimo")
        p["lot_multiple"]=qty(r["lot_multiple"],sku+" múltiplo",Decimal("0.000000001"))
        p["lot_policy_source"]=text(r["source"],sku+" origem")
        if p["kind"]=="raw":
            supplier=(text(r["supplier_code"],"Fornecedor escolhido"),text(r["supplier_store"],"Loja"))
            require(supplier in suppliers,sku+": fornecedor escolhido ausente em SA2")
            require((sku,*supplier) in leads,sku+": relação produto/fornecedor ausente em SA5")
            # The mapped SA5 logical value must mean dispatch-to-receipt,
            # not the already aggregated product or issue-to-receipt lead.
            external=whole_days(leads[(sku,*supplier)]["MVP_LEAD_DAYS"],sku+" prazo externo")
            cycle={k:whole_days(r[k],sku+"/"+k) for k in STAGES}
            cycle.update(supplier="/".join(supplier),supplier_lead_days=external,source=p["lot_policy_source"],supplier_lead_source="SA5.MVP_LEAD_DAYS (mapeado)")
            p["purchase_cycle"]=cycle
            p["legacy_lead_days"]=p["lead_days"]
            p["lead_days"]=sum(cycle[k] for k in STAGES)+external

def lot_quantity(need,item):
    minimum=item.get("minimum_lot",ZERO)
    multiple=item["lot_multiple"]
    return (max(need,minimum)/multiple).to_integral_value(rounding=ROUND_CEILING)*multiple

def dates_for_purchase(item,receipt,earliest_start,basis,move):
    cycle=item.get("purchase_cycle")
    if cycle is None:
        return None
    external=cycle["supplier_lead_days"]
    dispatch=move(receipt,-external,basis)
    approved=move(dispatch,-cycle["dispatch_days"],basis)
    order=move(approved,-cycle["order_approval_days"],basis)
    request=move(order,-cycle["request_to_order_days"],basis)
    earliest_order=move(earliest_start,cycle["request_to_order_days"],basis)
    earliest_approved=move(earliest_order,cycle["order_approval_days"],basis)
    earliest_dispatch=move(earliest_approved,cycle["dispatch_days"],basis)
    earliest_receipt=move(earliest_dispatch,external,basis)
    return {**cycle,"request_date":request.isoformat(),"order_issue_date":order.isoformat(),
            "approval_date":approved.isoformat(),"dispatch_date":dispatch.isoformat(),
            "earliest_order_issue":earliest_order.isoformat(),"earliest_approval":earliest_approved.isoformat(),
            "earliest_dispatch":earliest_dispatch.isoformat(),"earliest_receipt":earliest_receipt.isoformat()}

def elapsed(a,b,basis):
    require(a<=b,"Datas de compras invertidas")
    return sum(basis=="calendar_days" or (a+timedelta(days=i)).weekday()<5 for i in range(1,(b-a).days+1))

def request_history(profile,reader,snapshot):
    """Measure observed SC issue -> linked PC issue, not approval/dispatch.
    One SC can link to several PC items. Never infer joins from SKU/date.
    """
    enabled=profile.get("purchase_cycle_history",False)
    require(type(enabled) is bool,"Configuração de histórico SC/PC inválida")
    if not enabled:
        return None
    basis=profile["planning_schedule"]["day_basis"]
    cutoff=date.fromisoformat(snapshot["snapshot_date"])
    sc=index_unique(reader.rows("SC1",HISTORY_SC1),lambda r:(text(r["C1_NUM"],"SC"),text(r["C1_ITEM"],"Item SC")),"SC1")
    pcs=index_unique(reader.rows("SC7",HISTORY_SC7),lambda r:(text(r["C7_NUM"],"PC"),text(r["C7_ITEM"],"Item PC")),"SC7")
    cancelled=set(profile["roles"]["states"]["cancelled"])
    accepted=set().union(*(set(profile["roles"]["states"][k]) for k in ("purchase_confirmed","purchase_pending","closed")))
    linked=defaultdict(list)
    issues=[]
    for key,p in sorted(pcs.items()):
        pc="/".join(key)
        status=text(p["MVP_STATUS"],"Status PC")
        require(status in accepted|cancelled,"Status PC não mapeado")
        if status in cancelled:
            continue
        a,b=p["C7_NUMSC"],p["C7_ITEMSC"]
        require(isinstance(a,str) and isinstance(b,str),"Vínculo SC/PC inválido")
        ref=(a.strip(),b.strip())
        if not any(ref):
            issues.append({"pc":pc,"reason":"sem_vinculo_sc"})
            continue
        if not all(ref) or ref not in sc:
            issues.append({"pc":pc,"reason":"sc_ausente_ou_vinculo_incompleto"})
            continue
        r=sc[ref]
        status_sc=text(r["MVP_STATUS"],"Status SC")
        require(status_sc in accepted|cancelled,"Status SC não mapeado")
        if status_sc in cancelled or text(r["C1_PRODUTO"],"SKU SC")!=text(p["C7_PRODUTO"],"SKU PC"):
            issues.append({"pc":pc,"reason":"sc_cancelada_ou_sku_divergente"})
            continue
        start=day(r["C1_EMISSAO"],"Emissão SC")
        end=day(p["C7_EMISSAO"],"Emissão PC")
        if end<start or end>=cutoff or start>=cutoff:
            issues.append({"pc":pc,"reason":"data_invertida_ou_fora_do_corte"})
            continue
        linked[ref].append({"pc":pc,"supplier":text(p["C7_FORNECE"],"Fornecedor")+"/"+text(p["C7_LOJA"],"Loja"),
                            "sc_issue":start.isoformat(),"pc_issue":end.isoformat(),"days":elapsed(start,end,basis)})
    rows=[]
    for key,links in sorted(linked.items()):
        links.sort(key=lambda r:(r["pc_issue"],r["pc"]))
        rows.append({"sc":"/".join(key),"sku":text(sc[key]["C1_PRODUTO"],"SKU"),"first_pc_days":links[0]["days"],
                     "last_observed_pc_days":links[-1]["days"],"links":links})
    by_sku=defaultdict(list)
    for r in rows:
        by_sku[r["sku"]].append(r["first_pc_days"])
    minimum=profile["history_policy"]["min_complete_purchase_samples"]
    return {"rows":rows,"issues":issues,"basis":basis,"indicators":[{"sku":sku,"samples":len(v),"median_first_pc_days":median(v),
              "review_status":"review" if len(v)>=minimum else "insufficient_evidence"} for sku,v in sorted(by_sku.items())],
            "limitations":["Emissão SC até primeira emissão PC vinculada; última emissão observada não prova conversão integral.",
                           "SC sem vínculo, cancelada, divergente ou posterior ao corte não entra na mediana.",
                           "Sem carimbos reais de aprovação, envio, trânsito ou inspeção; não ajustar parâmetros automaticamente."]}
