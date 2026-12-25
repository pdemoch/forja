"""Conditional recovery of known quarantined lots, with reserved capacity.

No release or requalification occurs in ERP. Only homogeneous single-step
recovery without incremental components, with original expiry retained.
"""
import copy
import hashlib
import json
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text
from pipeline import complete
from resource_policy import prepare
from supply_scenarios import evaluate as replay
from supplier_portfolio import candidate_metrics
from reschedule import no_worse

ZERO=Decimal(0)
SCREENS=("new_purchases_only","negotiation_and_residual_new")

def clean(data,raw):
    require(complete(data),"Pipeline incompleto")
    s=data["snapshot"]
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","source","reference_costs","alternatives"} and raw["company_id"]==s["company_id"] and raw["as_of"]==s["snapshot_date"],"Contrato de recuperação incompatível")
    source=text(raw["source"],"Fonte da hipótese")
    d=s["data"]
    require(not d.get("recovery_actions") and not d.get("transfer_receipts"),"Use snapshot original")
    lots={(x["sku"],x["id"]):x for x in d.get("lot_control",{}).get("exclusions",[]) if x["reason"]=="quality_blocked" and x["quality"]=="blocked"}
    net,_,_=prepare(d,data["routes"],data["calendar"],None)
    require(isinstance(raw["reference_costs"],dict),"Custo de referência inválido")
    costs={}
    for sku,x in raw["reference_costs"].items():
        require(sku in d["products"] and isinstance(x,dict) and set(x)=={"unit","unit_cost","source"} and x["unit"]==d["products"][sku]["unit"],"Custo/unidade incompatível")
        costs[sku]={"unit_cost":qty(x["unit_cost"],"Custo de compra"),"source":text(x["source"],"Fonte custo")}
    require(isinstance(raw["alternatives"],list) and 1<=len(raw["alternatives"])<=16,"Limite de alternativas inválido")
    cases=[("no_recovery",[])]
    ids={"no_recovery"}
    first,last=s["snapshot_date"],s["horizon_end"]
    for x in raw["alternatives"]:
        require(isinstance(x,dict) and set(x)=={"id","actions"} and isinstance(x["actions"],list) and bool(x["actions"]),"Alternativa incompleta")
        key=text(x["id"],"Alternativa")
        require(key not in ids,"Alternativa duplicada")
        ids.add(key)
        actions=[]
        refs=set()
        by_lot=defaultdict(lambda:ZERO)
        by_resource=defaultdict(lambda:ZERO)
        for m in x["actions"]:
            require(isinstance(m,dict) and set(m)=={"id","sku","lot","unit","input_quantity","recovered_quantity","resource","minutes","release_days","conversion_cost","disposal_unit_cost","quality_approval_source","no_additional_materials_attested"},"Recuperação incompleta")
            ref=text(m["id"],"Identificador")
            sku,lot=m["sku"],m["lot"]
            require(ref not in refs and (sku,lot) in lots and m["unit"]==d["products"][sku]["unit"],"Lote não em quarentena elegível ou UM divergente")
            refs.add(ref)
            require(m["no_additional_materials_attested"] is True,"Recuperação que consome componentes exige rota/BOM dedicada")
            amount=qty(m["input_quantity"],"Entrada",Decimal("0.000000001"))
            good=qty(m["recovered_quantity"],"Recuperado")
            require(good<=amount,"Recuperado excede entrada")
            by_lot[sku,lot]+=amount
            require(by_lot[sku,lot]<=lots[sku,lot]["quantity"],"Consumo excede saldo de quarentena")
            require(type(m["release_days"]) is int and 1<=m["release_days"]<=365,"Prazo de liberação inválido")
            due=(date.fromisoformat(first)+timedelta(days=m["release_days"])).isoformat()
            expiry=lots[sku,lot]["expiry"]
            require(due<=last and due<=expiry,"Recuperação fora do horizonte ou validade")
            resource=text(m["resource"],"Recurso")
            minutes=qty(m["minutes"],"Minutos",Decimal(1))
            require(minutes==minutes.to_integral_value(),"Minutos devem ser inteiros")
            by_resource[resource,first]+=minutes
            require((resource,first) in net and by_resource[resource,first]<=net[resource,first],"Capacidade de recuperação insuficiente")
            scrap=amount-good
            conversion=qty(m["conversion_cost"],"Conversão adicional")
            disposal=scrap*qty(m["disposal_unit_cost"],"Custo adicional de descarte")
            actions.append({"id":"recovery/"+ref,"sku":sku,"lot":lot,"unit":m["unit"],"input_quantity":amount,"quantity":good,"scrap":scrap,
                            "resource":resource,"minutes":minutes,"start":first,"due":due,"expiry":expiry,"conversion_cost":conversion,"disposal_cost":disposal,
                            "source":text(m["quality_approval_source"],"Evidência de processo e liberação condicional"),"confirmed":False})
        cases.append((key,actions))
    return source,costs,cases

def alter(snapshot,calendar,actions):
    s=copy.deepcopy(snapshot)
    cal=dict(calendar)
    if not actions:
        return s,cal
    d=s["data"]
    lots={(x["sku"],x["id"]):x for x in d["lot_control"]["exclusions"]}
    for x in actions:
        sku=x["sku"]
        lot=lots[sku,x["lot"]]
        lot["quantity"]-=x["input_quantity"]
        d["stock"][sku]["excluded"]-=x["input_quantity"]
        require(lot["quantity"]>=ZERO and d["stock"][sku]["excluded"]>=ZERO and x["input_quantity"]==x["quantity"]+x["scrap"],"Conservação de recuperação inválida")
        cal[x["resource"],x["start"]]-=x["minutes"]
    d["lot_control"]["exclusions"]=[x for x in d["lot_control"]["exclusions"] if x["quantity"]]
    d["recovery_actions"]=copy.deepcopy(actions)
    d["recovery_receipts"]=[{k:x[k] for k in ("id","sku","quantity","due","expiry","confirmed")} for x in actions if x["quantity"]]
    s["profile_hash"]=hashlib.sha256(json.dumps([s["profile_hash"],actions],sort_keys=True,default=str).encode()).hexdigest()
    return s,cal

def evaluate(data,raw):
    source,costs,cases=clean(data,raw)
    candidates=[]
    reference={}
    for key,actions in cases:
        s,cal=alter(data["snapshot"],data["calendar"],actions)
        a=replay(s,data["profile"]["planning_schedule"]["day_basis"],data["routes"],cal)
        metrics={}
        cost=sum((x["conversion_cost"]+x["disposal_cost"] for x in actions),ZERO)
        for name in SCREENS:
            sc=a["screens"][name]
            m=candidate_metrics(sc,a["original_plan"] if name=="new_purchases_only" else a["scenario_plan"],{},costs)
            if key=="no_recovery":
                reference[name]=sc
            else:
                base=reference[name]
                m["eligible"]=m["eligible"] and no_worse(base,sc) and {x["id"] for x in base["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}<={x["id"] for x in sc["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}
            m["recovery_cost"]=cost
            m["new_purchase_plus_recovery"]=None if m["new_included_cost"] is None else m["new_included_cost"]+cost
            m["screen"]=sc
            metrics[name]=m
        candidates.append({"id":key,"actions":actions,"screens":metrics})
    return {"company":data["company"],"as_of":data["snapshot"]["snapshot_date"],"source":source,"candidates":candidates,
            "limitations":["Recuperação hipotética de lote em quarentena, com processo sem insumo adicional, capacidade dedicada no corte e liberação em data posterior.",
                           "Quantidade boa + refugo = entrada. Validade original preservada, não há revalidação automática.",
                           "Custo de conversão e descarte separado de compromisso de compras; valor contábil, margem e caixa de recuperação não integrados.",
                           "Não libera material nem altera ERP; seleção de cenário não é aprovação de qualidade."]}

def show(r):
    from financial import money
    print("FORJA | RECUPERAÇÃO CONDICIONAL |",r["company"],r["as_of"])
    for c in r["candidates"]:
        print(c["id"],c["actions"])
        for key,x in c["screens"].items():
            print(key,"| elegível",x["eligible"],"| compra + recuperação",money(x["new_purchase_plus_recovery"]),"| atraso",x["ending_backlog"])
    for line in r["limitations"]:
        print("-",line)
