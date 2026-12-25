"""Read-only MTS master proposal and bounded dispatch-sequence search."""
import copy
from normalizer import require,text
from pipeline import complete
from supply_scenarios import evaluate as replay
from constraints import screen
from reschedule import passed,no_worse,backlog_metrics
from commercial_service import eligible
from demand_forecast import evaluate as forecast_evaluate,preview_entries
from complements import apply
from simulation_identity import mark

SEQUENCES=("due","sku_group","small_load")

def scope(snapshot, policy):
    require(snapshot["planning_strategy"]=="MTS","Prévia mestre exclusiva MTS")
    require(isinstance(policy,dict) and set(policy)=={"company_id","as_of","profile_hash","source","skus"},"Contrato mestre incompleto")
    require(policy["company_id"]==snapshot["company_id"] and policy["as_of"]==snapshot["snapshot_date"] and policy["profile_hash"]==snapshot["profile_hash"],"Escopo mestre divergente")
    text(policy["source"],"Origem da hipótese mestre")
    products=snapshot["data"]["products"]; skus=policy["skus"]
    require(isinstance(skus,list) and 1<=len(skus)<=1000 and all(isinstance(k,str) and k in products and products[k]["kind"]=="finished" and products[k]["planning_enabled"] for k in skus) and len(set(skus))==len(skus),"Escopo de SKUs mestre inválido")
    return sorted(skus)

def alter(snapshot,policy):
    changed=copy.deepcopy(snapshot)
    changed["data"]["mts_master_proposals"]=scope(snapshot,policy)
    mark(changed,"master_preview",{"policy":policy})
    return changed

def preview(data,policy,forecast_raw=None):
    require(complete(data),"Pipeline original incompleto")
    s=data["snapshot"]
    changed=alter(s,policy)
    if forecast_raw is not None:
        rows=preview_entries(s,forecast_evaluate(s,forecast_raw),"Prévia mestre estatística")
        changed,_,_,_,_=apply(changed,{},rows,[])
        mark(changed,"forecast_preview",rows)
    a=replay(changed,data["profile"]["planning_schedule"]["day_basis"],data["routes"],data["calendar"])
    return {"status":"simulation_only","company_id":s["company_id"],"as_of":s["snapshot_date"],"profile_hash":s["profile_hash"],
            "simulation_hash":changed["profile_hash"],"snapshot":changed,"analysis":a,"master_proposals":[p for p in a["original_plan"]["proposals"] if p.get("master_preview")],
            "limitations":["Não substitui OP existente ou plano mestre; propostas teóricas e triagem separadas.",
                           "Forecast opcional em memória; nenhuma aprovação, escrita ou persistência."]}

def sequence_search(snapshot,planning,routes,calendar,include_proposed_purchases=False,shift_windows=None):
    """Compare three bounded dispatch heuristics within proposed orders only."""
    cases=[]
    for mode in SEQUENCES:
        result=screen(snapshot,planning,routes,calendar,include_proposed_purchases,shift_windows,proposed_sequence=mode)
        if not cases:
            base=result
        fixed={x["id"] for x in base["orders"] if x["origin"]!="proposed" and x["id"] in passed(base)}
        cases.append({"id":mode,"screen":result,"eligible":eligible(result) and fixed<=passed(result) and no_worse(base,result),
                      "passed":sorted(passed(result)),"backlog":backlog_metrics(result)})
    def dominates(a,b):
        if not a["eligible"] or not b["eligible"] or not set(b["passed"])<=set(a["passed"]) or not no_worse(b["screen"],a["screen"]):
            return False
        used=lambda c: sum(x["allocated_minutes"] for x in c["screen"]["capacity"])
        # Different completed jobs are not comparable by capacity alone.
        return set(b["passed"])<set(a["passed"]) or (a["passed"]==b["passed"] and used(a)<used(b)) or not no_worse(a["screen"],b["screen"])
    return {"cases":cases,"frontier":[x["id"] for x in cases if x["eligible"] and not any(dominates(y,x) for y in cases if y is not x)],
            "limitations":["Somente ordem de despacho de OPs propostas com mesmo dia de início; datas, quantidades e suprimentos congelados.",
                           "Ordens existentes e mestre mantêm precedência. Triagem, não APS global ou autorização."]}
