"""Deterministic operational stress replay of fixed planned decisions.

Explicit hypotheses, not probability forecasts, Monte Carlo or an optimized
response. No ERP writes; no rescheduling/new purchases after the shock.
"""
import copy
import hashlib
import json
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text
from constraints import screen
from pipeline import complete
from reschedule import passed,no_worse,backlog_metrics
from commercial_service import eligible

ZERO=Decimal(0)
ONE=Decimal(1)
SCENARIOS=("confirmed_only","new_purchases_only","negotiation_only","negotiation_and_residual_new")
MAX_SHOCKS=16

def clean(data,raw):
    s=data["snapshot"]
    require(complete(data),"Pipeline original incompleto")
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","source","shocks"},"Contrato de estresse incompleto")
    require(raw["company_id"]==s["company_id"] and raw["as_of"]==s["snapshot_date"],"Empresa/corte divergente")
    require(isinstance(raw["shocks"],list) and 1<=len(raw["shocks"])<=MAX_SHOCKS,"Limite de cenários de risco inválido")
    d=s["data"]
    products=d["products"]
    confirmed={x["id"] for x in d["confirmed_receipts"]}
    pending={x["id"] for x in d["pending_purchases"]}
    forecast={x["sku"] for x in d["forecast"] if s["snapshot_date"]<=x["due"]<=s["horizon_end"]}
    seen={"reference"}
    clean=[]
    def delays(values,known):
        require(isinstance(values,dict) and set(values)<=known,"Atraso referencia item/documento desconhecido")
        require(all(type(v) is int and 0<=v<=365 for v in values.values()),"Atraso em dias corridos inválido")
        return dict(values)
    for x in raw["shocks"]:
        require(isinstance(x,dict) and set(x)=={"id","source","confirmed_delay_days","pending_delay_days","new_purchase_delay_days","forecast_multiplier","outages"},"Hipótese de risco incompleta")
        key=text(x["id"],"Cenário")
        require(key not in seen,"Cenário duplicado")
        seen.add(key)
        require(isinstance(x["forecast_multiplier"],dict) and set(x["forecast_multiplier"])<=forecast,"Previsão de SKU desconhecido no horizonte")
        multipliers={sku:qty(v,"Multiplicador de previsão") for sku,v in x["forecast_multiplier"].items()}
        require(all(v<=5 for v in multipliers.values()),"Multiplicador fora do limite de estresse")
        require(isinstance(x["outages"],list),"Paradas de estresse inválidas")
        outages=[]
        keys=set()
        for o in x["outages"]:
            require(isinstance(o,dict) and set(o)=={"resource","date","minutes"},"Parada incompleta")
            resource=text(o["resource"],"Recurso")
            when=date.fromisoformat(o["date"]).isoformat()
            k=resource,when
            require(when==o["date"] and s["snapshot_date"]<=when<=s["horizon_end"] and k in data["calendar"] and k not in keys,"Parada duplicada ou sem calendário")
            keys.add(k)
            m=qty(o["minutes"],"Minutos de parada")
            require(ZERO<m<=1440 and m==m.to_integral_value(),"Parada inválida")
            outages.append({"resource":resource,"date":when,"minutes":m})
        clean.append({"id":key,"source":text(x["source"],"Fonte hipótese"),"confirmed_delay_days":delays(x["confirmed_delay_days"],confirmed),
                      "pending_delay_days":delays(x["pending_delay_days"],pending),
                      "new_purchase_delay_days":delays(x["new_purchase_delay_days"],{sku for sku,p in products.items() if p["kind"]=="raw"}),
                      "forecast_multiplier":multipliers,"outages":outages})
    return text(raw["source"],"Fonte do estudo"),clean

def date_shift(when,delay):
    return (date.fromisoformat(when)+timedelta(days=delay)).isoformat()

def alter(snapshot,planning,shock):
    s=copy.deepcopy(snapshot)
    p=copy.deepcopy(planning)
    d=s["data"]
    first,last=s["snapshot_date"],s["horizon_end"]
    changed=[]
    for key,mapping in (("confirmed_receipts",shock["confirmed_delay_days"]),("conditional_receipts",shock["pending_delay_days"])):
        for x in d.get(key,[]):
            ref=x.get("order_id",x["id"])
            delay=mapping.get(ref,0)
            if delay:
                # An overdue receipt was excluded in the base. Do not revive it
                # merely because a stress delay moves it inside the horizon.
                if x["due"]<first:
                    continue
                old=x["due"]
                x["due"]=date_shift(old,delay)
                changed.append({"kind":key,"id":x["id"],"sku":x["sku"],"quantity":x["quantity"],"from":old,"to":x["due"]})
    p["conditional_receipts"]=copy.deepcopy(d.get("conditional_receipts",[]))
    for x in p["proposals"]:
        if x["kind"]!="purchase":
            continue
        delay=shock["new_purchase_delay_days"].get(x["sku"],0)
        if delay:
            old=max(x["receipt_date"],x["earliest_receipt_if_started_now"])
            x["earliest_receipt_if_started_now"]=date_shift(old,delay)
            changed.append({"kind":"new_purchase","id":x["id"],"sku":x["sku"],"quantity":x["quantity"],"from":old,"to":x["earliest_receipt_if_started_now"]})
    # Keep firm orders, production dates, BOM, purchase quantities and
    # original demand peg ledger frozen. Only forecast demand is stressed.
    for x in d["forecast"]:
        if first<=x["due"]<=last:
            x["quantity"]*=shock["forecast_multiplier"].get(x["sku"],ONE)
    demand=defaultdict(lambda:{"orders":ZERO,"forecast":ZERO})
    for kind,rows in (("orders",d["sales"]),("forecast",d["forecast"])):
        for x in rows:
            demand[x["sku"],x["due"]][kind]+=x["quantity"]
    mto=s["planning_strategy"]=="MTO"
    d["demand"]=[{"sku":k[0],"due":k[1],**v,"quantity":v["orders"] if mto else max(v.values())} for k,v in sorted(demand.items()) if not mto or v["orders"]>ZERO]
    if shock["outages"]:
        policy=d.setdefault("resource_policy",{"source":"Hipótese de estresse","maintenance":[],"sequence_setup":{}})
        for i,x in enumerate(shock["outages"]):
            ref="stress/"+shock["id"]+"/"+str(i)
            require(all(v["id"]!=ref for v in policy["maintenance"]),"ID de parada em conflito")
            policy["maintenance"].append({**x,"id":ref,"kind":"corrective","source":shock["source"]})
    s["profile_hash"]=hashlib.sha256(json.dumps([snapshot["profile_hash"],shock],sort_keys=True,default=str).encode()).hexdigest()
    p["profile_hash"]=s["profile_hash"]
    return s,p,changed

def summarize(reference,stressed,changed):
    base=backlog_metrics(reference)
    new=backlog_metrics(stressed)
    lost=sorted(passed(reference)-passed(stressed))
    return {"lost_passing_orders":lost,"blocked_orders":sum(x["status"]=="blocked" for x in stressed["orders"]),
            "no_worse_than_reference":not lost and no_worse(reference,stressed),
            "mandatory_service_eligible":eligible(stressed) if "commercial_service" in stressed else None,
            "backlog":new,"backlog_delta":{sku:{k:new[sku][k]-base[sku][k] for k in ("end_backlog","backlog_quantity_days")} for sku in base},
            "receipt_delays":changed,"screen":stressed}

def evaluate(data,raw):
    source,shocks=clean(data,raw)
    a=data["analysis"]
    s=data["snapshot"]
    cases=[]
    for shock in shocks:
        screens={}
        for name in SCENARIOS:
            adjusted=name in ("negotiation_only","negotiation_and_residual_new")
            snapshot=a["scenario_snapshot"] if adjusted else s
            planning=a["scenario_plan"] if adjusted else a["original_plan"]
            changed,plan,delays=alter(snapshot,planning,shock)
            stressed=screen(changed,plan,data["routes"],data["calendar"],name in ("new_purchases_only","negotiation_and_residual_new"))
            screens[name]=summarize(a["screens"][name],stressed,delays)
        cases.append({"id":shock["id"],"source":shock["source"],"screens":screens})
    worst={}
    for name in SCENARIOS:
        screens=[x["screens"][name] for x in cases]
        worst[name]={"no_worse_in_all":all(x["no_worse_than_reference"] for x in screens),
                     "mandatory_service_in_all":None if screens[0]["mandatory_service_eligible"] is None else all(x["mandatory_service_eligible"] for x in screens),
                     "worst_end_backlog":{sku:max(x["backlog"][sku]["end_backlog"] for x in screens) for sku in screens[0]["backlog"]},
                     "worst_backlog_quantity_days":{sku:max(x["backlog"][sku]["backlog_quantity_days"] for x in screens) for sku in screens[0]["backlog"]},
                     "lost_passing_orders":sorted(set().union(*(set(x["lost_passing_orders"]) for x in screens)))}
    return {"company":s["company_id"],"as_of":s["snapshot_date"],"source":source,"cases":cases,"worst":worst,
            "limitations":["Estresse determinístico, sem probabilidade calibrada; não é previsão de risco ou Monte Carlo.",
                           "Plano e ordens congelados; não gera novas decisões após o choque. Recebimentos são hipóteses atrasadas, não alteração de PC real.",
                           "Previsão MTO não é demanda efetiva. Não altera carteira firme, validade original dos PCs ou estoque inicial.",
                           "Paradas adicionais sobre calendário bruto, não duplicar manutenção; capacidade diária, sem eventos intradiários.",
                           "Pior valor de cada SKU pode vir de choques diferentes. Não somar quantidades heterogêneas nem interpretar como cenário conjunto.",
                           "Não é análise de margem/caixa sob risco; exige revaloração separada com trilha financeira."]}

def show(r):
    print("FORJA | TESTES DE ESTRESSE |",r["company"],r["as_of"])
    for case in r["cases"]:
        print(case["id"],case["source"])
        for name,x in case["screens"].items():
            print(" ",name,"| não piorou:",x["no_worse_than_reference"],"| OPs perdidas:",x["lost_passing_orders"],
                  "| atraso adicional:",{sku:v["end_backlog"] for sku,v in x["backlog_delta"].items() if v["end_backlog"]})
    print("PIORES RESULTADOS POR SKU:",r["worst"])
    for line in r["limitations"]:
        print("-",line)
