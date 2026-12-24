"""Bounded supplier alternatives across an integrated industrial snapshot.

Not a purchase award or a global economic optimizer. One supplier per SKU
per candidate/horizon. Existing orders stay on their original suppliers.
"""
import copy
import itertools
from decimal import Decimal
from collections import defaultdict
from normalizer import normalize,require,qty,text
from pipeline import run_pipeline,complete
from procurement import STAGES,whole_days
from commercial_service import eligible as service_eligible,no_worse as service_no_worse

ZERO=Decimal(0)
SCREENS=("new_purchases_only","negotiation_and_residual_new")
MAX_COMBINATIONS=64

def parse(snapshot,raw):
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","source","reference_costs","options","max_combinations"},"Contrato de fornecedores inválido")
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"],"Cenário de outra empresa ou corte")
    products=snapshot["data"]["products"]
    tracked=snapshot["data"].get("lot_control",{}).get("policy",{})
    limit=raw["max_combinations"]
    require(type(limit) is int and 1<=limit<=MAX_COMBINATIONS,"Limite de combinações inválido")
    require(isinstance(raw["reference_costs"],dict),"Custos de referência inválidos")
    costs={}
    for sku,x in raw["reference_costs"].items():
        require(sku in products and products[sku]["kind"]=="raw","Custo de compra de SKU inválido")
        require(isinstance(x,dict) and set(x)=={"unit","unit_cost","source"} and x["unit"]==products[sku]["unit"],"Unidade/fonte de custo inválida")
        costs[sku]={"unit_cost":qty(x["unit_cost"],sku+" custo"),"source":text(x["source"],"Origem do custo")}
    require(isinstance(raw["options"],dict) and bool(raw["options"]),"Informe alternativas")
    opts={}
    count=1
    for sku,rows in sorted(raw["options"].items()):
        require(sku in products and products[sku]["kind"]=="raw" and products[sku]["planning_enabled"],"SKU de alternativa inválido")
        require(isinstance(rows,list) and bool(rows),"Lista de fornecedores vazia")
        seen=set()
        clean=[]
        for x in rows:
            names={"id","unit","minimum_lot","lot_multiple","supplier_code","supplier_store",*STAGES,"unit_cost","max_horizon_quantity","new_shelf_days","source"}
            require(isinstance(x,dict) and set(x)==names,"Alternativa incompleta: "+sku)
            ref=text(x["id"],"Alternativa")
            require(ref not in seen,"Alternativa duplicada: "+sku+"/"+ref)
            seen.add(ref)
            require(x["unit"]==products[sku]["unit"],"Unidade divergente: "+sku)
            shelf=x["new_shelf_days"]
            require((shelf is not None)==(sku in tracked),"Vida útil exige SKU rastreado, e vice-versa")
            if shelf is not None:
                require(type(shelf) is int and 0<=shelf<=3650,"Vida útil inválida")
            p={"unit":x["unit"],"minimum_lot":str(qty(x["minimum_lot"],"Mínimo")),
               "lot_multiple":str(qty(x["lot_multiple"],"Múltiplo",Decimal("0.000000001"))),
               "supplier_code":text(x["supplier_code"],"Fornecedor"),"supplier_store":text(x["supplier_store"],"Loja"),
               "source":text(x["source"],"Cotação"),**{k:whole_days(x[k],k) for k in STAGES}}
            clean.append({"id":ref,"policy":p,"unit_cost":qty(x["unit_cost"],"Custo da nova compra"),
                          "capacity":qty(x["max_horizon_quantity"],"Capacidade de novas compras no horizonte"),"shelf":shelf})
        count*=len(clean)
        require(count<=limit,"Combinações excedem limite explícito; reduza o escopo")
        opts[sku]=sorted(clean,key=lambda x:x["id"])
    return costs,opts,text(raw["source"],"Origem do estudo")

def candidate_metrics(screen,planning,choices,costs):
    included=defaultdict(lambda:ZERO)
    target=defaultdict(lambda:ZERO)
    for x in screen["purchase_scenario"]:
        target[x["sku"]]+=x["quantity"]
        if x["included"]:
            included[x["sku"]]+=x["quantity"]
    missing=[]
    def value(q):
        total=ZERO
        for sku,amount in q.items():
            if not amount:
                continue
            p=choices.get(sku) or costs.get(sku)
            if p is None:
                missing.append(sku)
                continue
            total+=amount*p["unit_cost"]
        return total
    planned_cost=value(target)
    included_cost=value(included)
    # Unknown cost makes candidate incomparable; never use zero as cost.
    blocked=[{"sku":sku,"required":target[sku],"maximum":x["capacity"]} for sku,x in choices.items() if target[sku]>x["capacity"]]
    expiries={sku:sum((x["quantity"] for x in events if x["type"]=="expiry"),ZERO) for sku,events in screen.get("lot_events",{}).items()}
    return {"eligible":not blocked and not missing and service_eligible(screen),"commercial_service":screen.get("commercial_service"),"missing_costs":sorted(set(missing)),"supplier_capacity_violations":blocked,
            "new_target_cost":None if missing else planned_cost,"new_included_cost":None if missing else included_cost,
            "new_target_qty":dict(target),"new_included_qty":dict(included),"expiry_by_sku":expiries,
            "fixed_blocked":sorted(x["id"] for x in screen["orders"] if x["origin"]!="proposed" and x["status"]=="blocked"),
            "all_blocked_count":sum(x["status"]=="blocked" for x in screen["orders"]),
            "daily_backlog":{x["date"]:x["commercial_backlog"] for x in screen["inventory"]},
            "ending_backlog":screen["inventory"][-1]["commercial_backlog"],
            "ending_stock":screen["inventory"][-1]["stock"],
            "purchase_proposals":[x for x in planning["proposals"] if x["kind"]=="purchase"]}

def dominates(a,b):
    if not a["eligible"] or not b["eligible"]:
        return False
    if not service_no_worse({"commercial_service":b.get("commercial_service")},{"commercial_service":a.get("commercial_service")}):
        return False
    if set(a["daily_backlog"])!=set(b["daily_backlog"]) or set(a["expiry_by_sku"])!=set(b["expiry_by_sku"]):
        return False
    if not set(a["fixed_blocked"])<=set(b["fixed_blocked"]):
        return False
    pairs=[(a[k],b[k]) for k in ("new_target_cost","new_included_cost")]
    for d,row in a["daily_backlog"].items():
        other=b["daily_backlog"][d]
        if set(row)!=set(other):
            return False
        pairs.extend((q,other[sku]) for sku,q in row.items())
    pairs.extend((q,b["expiry_by_sku"][sku]) for sku,q in a["expiry_by_sku"].items())
    return all(x<=y for x,y in pairs) and (any(x<y for x,y in pairs) or set(a["fixed_blocked"])<set(b["fixed_blocked"]))

def evaluate(profile,database,raw):
    original=normalize(profile,database)
    costs,options,source=parse(original,raw)
    candidates=[]
    for rows in itertools.product(*(options[k] for k in options)):
        choices=dict(zip(options,rows))
        # A complete new profile produces a new canonical snapshot/hash. No
        # reuse of stale MRP, existing PC costs, or original capacity screen.
        p=copy.deepcopy(profile)
        items=p.setdefault("supply_parameters",{"items":{}})["items"]
        for sku,x in choices.items():
            items[sku]=x["policy"]
            if x["shelf"] is not None:
                p["lot_control"]["items"][sku]["new_shelf_days"]=x["shelf"]
        d=run_pipeline(p,database)
        identity=[{"sku":sku,"option":x["id"],"supplier":x["policy"]["supplier_code"]+"/"+x["policy"]["supplier_store"],"unit_cost":x["unit_cost"]} for sku,x in choices.items()]
        key=len(candidates)
        if not complete(d):
            candidates.append({"id":key,"choices":identity,"status":"blocked","stages":d["stages"],"screens":{}})
            continue
        # Only source-backed policy changes are allowed. Original orders and
        # demand remain exactly the same; no creation of a fictitious supplier.
        for k in ("production","planned_production","confirmed_receipts","pending_purchases","purchase_requests","demand","stock","bom"):
            require(original["data"].get(k)==d["snapshot"]["data"].get(k),"Dados originais mudaram durante a comparação: "+k)
        a=d["analysis"]
        screens={k:candidate_metrics(a["screens"][k],a["original_plan"] if k=="new_purchases_only" else a["scenario_plan"],choices,costs) for k in SCREENS}
        candidates.append({"id":key,"choices":identity,"status":"calculated","screens":screens})
    frontier={}
    for k in SCREENS:
        eligible=[x for x in candidates if x["status"]=="calculated" and x["screens"][k]["eligible"]]
        frontier[k]=[x["id"] for x in eligible if not any(dominates(y["screens"][k],x["screens"][k]) for y in eligible if y["id"]!=x["id"])]
    return {"company":original["company_id"],"as_of":original["snapshot_date"],"source":source,"candidates":candidates,"frontier":frontier,
            "limitations":["Uma escolha de fornecedor por SKU no horizonte; combinação limitada e sem garantia de ótimo global.",
                           "Custo apenas de novas compras, não reprecifica PCs existentes; valor de compromisso, não desembolso.",
                           "Compara custo de compra novo, atraso diário por SKU, OPs fixas bloqueadas e vencimento por SKU; não soma unidades nem confunde com margem/caixa.",
                           "Capacidade de fornecimento é limite total para novas propostas no horizonte, não capacidade diária/confirmada.",
                           "Alternativa não dominada pode ter ruptura, restrição contratual ou custo de descarte ainda não valorado; não é autorização nem ranking financeiro global."]}

def show(r):
    from financial import money
    print("FORJA | ALTERNATIVAS DE FORNECEDOR |",r["company"],r["as_of"],"|",r["source"])
    for c in r["candidates"]:
        print("CANDIDATO",c["id"],c["choices"],c["status"])
        for key,x in c["screens"].items():
            print(key,"| custo novo alvo:",money(x["new_target_cost"]),"| custo incluído:",money(x["new_included_cost"]),
                  "| fim em atraso:",x["ending_backlog"],"| OPs bloqueadas:",x["all_blocked_count"],"| vencimentos:",x["expiry_by_sku"],
                  "| elegível:",x["eligible"],"| limites:",x["supplier_capacity_violations"],"| custos faltantes:",x["missing_costs"])
        for key,x in c["screens"].items():
            if x.get("commercial_service") and not x["commercial_service"]["eligible"]:
                print("  COMPROMISSOS",key,x["commercial_service"]["mandatory_violations"],"pendentes além horizonte:",x["commercial_service"]["mandatory_pending_beyond_horizon"])
        if c["status"]=="blocked":
            print(c["stages"])
    print("FRONTEIRAS CONDICIONAIS:",r["frontier"])
    for x in r["limitations"]:
        print("-",x)
