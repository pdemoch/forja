"""Conservative joint simulation of removing existing eligible excess stock.

Not a physical release, disposal authorization, or cash forecast. Frozen
order commitments, explicit stock policy, all four scenarios replayed.
"""
import copy
from decimal import Decimal
from normalizer import require,qty,text
from financial_advanced import assumptions
from supply_scenarios import evaluate as supply_evaluate
from reschedule import passed,no_worse

ZERO=Decimal(0)
ACTIONS=("sale","supplier_return","disposal")
PLANS=("original_plan","scenario_plan")

def options(raw,snapshot):
    if raw is None:
        return {}
    require(isinstance(raw,dict),"Alternativas de destinação inválidas")
    result={}
    products=snapshot["data"]["products"]
    for sku,rows in raw.items():
        require(sku in products and isinstance(rows,list),"Produto/alternativas inválidos")
        seen=set()
        result[sku]=[]
        for row in rows:
            require(set(row)=={"id","action","unit","max_quantity","unit_proceeds","unit_cash_cost","source"},"Campos de alternativa inválidos")
            key=text(row["id"],"Referência da alternativa")
            require(key not in seen,"Alternativa duplicada: "+sku+"/"+key)
            seen.add(key)
            require(row["action"] in ACTIONS,"Destinação não suportada")
            require(row["unit"]==products[sku]["unit"],"Unidade de destinação divergente")
            proceeds=qty(row["unit_proceeds"],"Valor de recuperação por unidade")
            require(row["action"]!="disposal" or proceeds==ZERO,"Descarte sem venda não gera receita")
            result[sku].append({"id":key,"action":row["action"],"source":text(row["source"],"Origem da cotação"),
                                "max_quantity":qty(row["max_quantity"],"Quantidade máxima da cotação"),
                                "unit_proceeds":proceeds,"unit_cash_cost":qty(row["unit_cash_cost"],"Custo desembolsável da destinação")})
    return result

def removal_cap(snapshot,analysis,sku,maximum):
    stock=snapshot["data"]["stock"][sku]
    if sku in snapshot["data"].get("lot_control",{}).get("policy",{}):
        return ZERO,{"lot_specific_removal_required":ZERO}
    physical=stock["physical"]
    product=snapshot["data"]["products"][sku]
    safety=product["safety_stock"]
    excess=max(ZERO,physical-maximum)
    # Protect reported commitments even if a model already counts them.
    # Conservative independent upper bounds, not a second consumption.
    caps={"current_excess":excess,"uncommitted":max(ZERO,physical-stock["reported_commitment"]),
          "opening_safety":max(ZERO,physical-safety)}
    for key in PLANS:
        rows=analysis[key]["inventory"][sku]["days"]
        caps[key]=max(ZERO,min(r["exposure"] for r in rows)-safety)
    for key,screen in analysis["screens"].items():
        caps[key]=max(ZERO,min(r["stock"][sku] for r in screen["inventory"])-safety)
    return min(caps.values()),caps

def review_replay(before,after,snapshot):
    """Reject any new or altered requirement, loss of feasible OP, or worse
    daily deficit relative to the unchanged plans. Never rank by mixed units."""
    reasons=[]
    for key in PLANS:
        a,b=before[key],after[key]
        if a["proposals"]!=b["proposals"]:
            reasons.append(key+": necessidades propostas alteradas")
        for sku,item in snapshot["data"]["products"].items():
            safety=item["safety_stock"]
            x,y=a["inventory"][sku]["days"],b["inventory"][sku]["days"]
            require([r["date"] for r in x]==[r["date"] for r in y],"Horizontes MRP divergentes")
            if any(max(ZERO,safety-n["exposure"])>max(ZERO,safety-o["exposure"]) for o,n in zip(x,y)):
                reasons.append(key+": piora de exposição "+sku)
    if before["allocations"]!=after["allocations"]:
        reasons.append("Negociações de compras alteradas")
    require(set(before["screens"])==set(after["screens"]),"Cenários incompatíveis")
    for key,a in before["screens"].items():
        b=after["screens"][key]
        require([r["date"] for r in a["inventory"]]==[r["date"] for r in b["inventory"]],"Horizontes de capacidade divergentes")
        if not no_worse(a,b):
            reasons.append(key+": atendimento pior")
        if not passed(a)<=passed(b):
            reasons.append(key+": perda de OP viável")
        if a["purchase_scenario"]!=b["purchase_scenario"]:
            reasons.append(key+": hipóteses de compras alteradas")
        for sku,item in snapshot["data"]["products"].items():
            safety=item["safety_stock"]
            if any(max(ZERO,safety-n["stock"][sku])>max(ZERO,safety-o["stock"][sku]) for o,n in zip(a["inventory"],b["inventory"])):
                reasons.append(key+": piora do estoque de segurança "+sku)
    return reasons

def value(amount,cost):
    return ZERO if not amount else None if cost is None else amount*cost

def evaluate(data,params,raw_policy,raw_options=None):
    snapshot=data["snapshot"]
    policy=assumptions(raw_policy,snapshot)
    if policy is None:
        return None
    quotations=options(raw_options,snapshot)
    before=data["analysis"]
    require(before is not None and "screens" in before,"Triagem de capacidade indisponível")
    candidates=[]
    for sku,product in sorted(snapshot["data"]["products"].items()):
        stock=snapshot["data"]["stock"][sku]
        physical=stock["physical"]
        excluded=stock["excluded"]
        if not physical and not excluded:
            continue
        p=policy["items"].get(sku,{})
        c=params.get(sku,{})
        cost=c.get("stock_unit_cost")
        maximum=p.get("max_stock")
        if maximum is None:
            excess=None
            cap=ZERO
            bounds={}
        else:
            excess=max(ZERO,physical-maximum)
            cap,bounds=removal_cap(snapshot,before,sku,maximum)
        if maximum is not None and not excess and not excluded:
            continue
        candidates.append({"sku":sku,"unit":product["unit"],"physical":physical,"excluded":excluded,
                           "maximum":maximum,"excess":excess,"excess_value":None if excess is None else value(excess,cost),
                           "excluded_value":value(excluded,cost),"cap":cap,"bounds":bounds,"cost":cost,
                           "cost_source":c.get("source"),"policy_source":p.get("source"),
                           "quantity_checked":ZERO,"checked_value":ZERO,"alternatives":[]})
    proposed={r["sku"]:r["cap"] for r in candidates if r["cap"]>ZERO}
    reasons=[]
    if proposed:
        trial=copy.deepcopy(snapshot)
        for sku,q in proposed.items():
            trial["data"]["stock"][sku]["physical"]-=q
        after=supply_evaluate(trial,data["profile"]["planning_schedule"]["day_basis"],data["routes"],data["calendar"])
        reasons=review_replay(before,after,snapshot)
    accepted=bool(proposed) and not reasons
    for row in candidates:
        sku=row["sku"]
        q=row["cap"] if accepted else ZERO
        cost=row["cost"]
        row["quantity_checked"]=q
        row["checked_value"]=value(q,cost)
        row["status"]=("policy_missing" if row["maximum"] is None else
                       "joint_replay_passed" if q else
                       "joint_replay_rejected" if row["cap"] else "protected_or_no_excess")
        for opt in quotations.get(sku,[]):
            # Mutually exclusive options for the same stock, not a portfolio.
            amount=min(q,opt["max_quantity"])
            if not amount:
                continue
            net=amount*(opt["unit_proceeds"]-opt["unit_cash_cost"])
            book=value(amount,cost)
            row["alternatives"].append({**opt,"quantity":amount,"reference_book_value":book,
                                        "net_cash_estimate":net,"net_vs_book":None if book is None else net-book})
    values=[r["checked_value"] for r in candidates]
    return {"candidates":candidates,"joint_status":"passed" if accepted else "rejected" if proposed else "no_candidate",
            "replay_reasons":reasons,"checked_reference_value":None if any(v is None for v in values) else sum(values,ZERO),
            "limitations":["Retirada conjunta simulada na data-base; nenhum movimento ou autorização de destinação.",
                           "Protege saldo empenhado, segurança e todos os quatro cenários diários; mantém necessidades e hipóteses de compras.",
                           "Limites conservadores podem rejeitar alternativas viáveis; sem busca do máximo global.",
                           "Retirada agregada desativada para SKUs controlados por lote; exige escolha e replay por lote. Excluídos não são retirados; demanda posterior não modelada.",
                           "Reaproveitamento, substituição e transferência exigem validação técnica e dados de destino; não simulados.",
                           "Cotações independentes, não somar alternativas do mesmo saldo. Valor líquido estimado não é ganho contábil nem entrada realizada.",
                           "Destinação depende de aprovação, contrato, tributos e logística; não incorporada ao fluxo de caixa dos cenários."] }
