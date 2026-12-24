"""Greedy forward recovery of proposed manufacturing dates.

Replays the existing finite-capacity/material screen for each candidate.
Existing ERP orders, purchase assumptions, quantities and target requirements
are frozen. No writes, no global optimizer, no promise of actual execution.
"""
import argparse
import copy
import sqlite3
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal

from normalizer import ROOT, ConfigurationError, load_profile, normalize, require
from planner import plan, working, move_workdays
from constraints import read_capacity, screen
from routing import allocate
import hourly
from manufacturing_yield import process_quantity
from commercial_service import no_worse as service_no_worse
from supply_scenarios import reuse_pending

ZERO=Decimal(0)
ONE=timedelta(days=1)
PASSED="passes_fixed_date_screen"

def passed(result):
    return {r["id"] for r in result["orders"] if r["status"]==PASSED}

def backlog_metrics(result):
    """Per SKU; quantity-days use calendar days and daily closing backlog."""
    rows=result["inventory"]
    return {sku:{"end_backlog":rows[-1]["commercial_backlog"][sku],
                 "backlog_quantity_days":sum((d["commercial_backlog"][sku] for d in rows),ZERO),
                 "first_backlog":next((d["date"] for d in rows if d["commercial_backlog"][sku]>ZERO),None)}
            for sku in rows[0]["commercial_backlog"]}

def no_worse(before,after):
    return service_no_worse(before,after) and all(new["commercial_backlog"][sku]<=old["commercial_backlog"][sku]
               for old,new in zip(before["inventory"],after["inventory"])
               for sku in old["commercial_backlog"])

def recover(snapshot,planning,routes,calendar,include_proposed_purchases=False,shift_windows=None,max_trials=None):
    """Find earliest accepted later start per blocked proposed OP.

    Every trial replays ALL orders from the original stock. Accept only if
    all previously passing OPs still pass and no SKU/day commercial backlog
    increases. Preserve BOM quantities; changed validity requires new MRP.
    """
    first=date.fromisoformat(snapshot["snapshot_date"])
    last=date.fromisoformat(snapshot["horizon_end"])
    basis=planning["day_basis"]
    original=copy.deepcopy(planning)
    current=copy.deepcopy(planning)
    require(max_trials is None or (type(max_trials) is int and max_trials>=0),"Limite de tentativas inválido")
    fixed=screen(snapshot,current,routes,calendar,include_proposed_purchases,shift_windows=shift_windows)
    windows=None
    if shift_windows is not None:
        windows,_=hourly.prepare(shift_windows,calendar,routes,first.isoformat(),last.isoformat())
    result=fixed
    trials=0
    exhausted=False
    targets={p["id"]:p for p in original["proposals"] if p["kind"]=="manufacture"}
    materials=defaultdict(lambda:defaultdict(lambda:ZERO))
    for sku,inv in original["inventory"].items():
        for row in inv["days"]:
            for event in row["demand_sources"]:
                if event["origin"]=="proposed_parent":
                    materials[event["ref"]][sku]+=event["quantity"]
    def same_bom(p,start):
        actual=defaultdict(lambda:ZERO)
        for link in snapshot["data"]["bom"]:
            if link["parent"]==p["sku"] and link["valid_from"]<=start<=link["valid_to"]:
                actual[link["component"]]+=link["quantity"]*process_quantity(snapshot["data"]["products"][p["sku"]],p["quantity"])
        return bool(actual) and dict(actual)==dict(materials[p["id"]])
    moves=[]
    # Finite: each accepted move adds one passing order and cannot lose one.
    # Retry unresolved jobs after each progress sweep for dependencies.
    while True:
        progress=False
        for key,p in sorted(targets.items(),key=lambda x:(x[1]["receipt_date"],x[1]["release_date"],x[0])):
            if key in passed(result):
                continue
            item=snapshot["data"]["products"][p["sku"]]
            if item["lead_days"]<=0:
                continue
            start=max(first,date.fromisoformat(p["release_date"])+ONE)
            while start<=last:
                if not working(start,basis):
                    start+=ONE
                    continue
                finish=move_workdays(start,item["lead_days"],basis)
                if finish>last:
                    break
                s,f=start.isoformat(),finish.isoformat()
                route=routes.get(p["sku"])
                if not route:
                    start+=ONE
                    continue
                if windows is not None:
                    _,errors=hourly.allocate(route,process_quantity(item,p["quantity"]),s,f,windows,{})
                    if errors:
                        start+=ONE
                        continue
                elif "operations" in route:
                    _,errors=allocate(route,process_quantity(item,p["quantity"]),s,f,calendar,{})
                    if errors:
                        start+=ONE
                        continue
                elif calendar.get((route["resource"],s),ZERO)<route["setup_minutes"]+route["minutes_per_unit"]*process_quantity(item,p["quantity"]):
                    start+=ONE
                    continue
                if not same_bom(p,s):
                    start+=ONE
                    continue
                trial=copy.deepcopy(current)
                row=next(r for r in trial["proposals"] if r["id"]==key)
                row.update(release_date=s,receipt_date=f,bom_reference_date=s)
                # Demand pegging quantities remain frozen in the planner
                # ledger; screen consumes them at the updated start.
                if max_trials is not None and trials>=max_trials:
                    exhausted=True
                    break
                trials+=1
                simulated=screen(snapshot,trial,routes,calendar,include_proposed_purchases,shift_windows=shift_windows)
                prior=passed(result)
                if key in passed(simulated) and prior<=passed(simulated) and no_worse(result,simulated):
                    moves.append({"id":key,"sku":p["sku"],"quantity":p["quantity"],"original_start":p["release_date"],
                                  "original_finish":p["receipt_date"],"new_start":s,"new_finish":f,
                                  "delay_calendar_days":(finish-date.fromisoformat(p["receipt_date"])).days})
                    current,result=trial,simulated
                    progress=True
                    break
                start+=ONE
            if exhausted:
                break
        if exhausted or not progress:
            break
    return {"scenario":fixed["scenario"],"moves":moves,"fixed_screen":fixed,"recovered_screen":result,
            "unresolved":[r for r in result["orders"] if r["status"]=="blocked"],
            "before":backlog_metrics(fixed),"after":backlog_metrics(result),
            "policy":"greedy_forward_frozen_quantities","trials":trials,"budget_exhausted":exhausted}

def evaluate(snapshot,basis,routes,calendar):
    planning=plan(snapshot,basis)
    negotiated=reuse_pending(snapshot,basis)
    return {
        "confirmed_only":recover(snapshot,planning,routes,calendar,False),
        "new_purchases_only":recover(snapshot,planning,routes,calendar,True),
        "negotiation_and_residual_new":recover(negotiated["scenario_snapshot"],negotiated["scenario_plan"],routes,calendar,True),
    }

def show(results):
    print("FORJA | REPROGRAMAÇÃO DE OPs PROPOSTAS — simulação")
    for name,r in results.items():
        print("\nCENÁRIO:",name)
        print("SKU | Quantidade | Início original -> novo | Fim original -> novo | Atraso dias corridos")
        for m in r["moves"]:
            print(m["sku"],"|",m["quantity"],"|",m["original_start"],"->",m["new_start"],"|",
                  m["original_finish"],"->",m["new_finish"],"|",m["delay_calendar_days"])
        if not r["moves"]:
            print("Nenhuma mudança aceita.")
        print("OPs ainda bloqueadas:",len(r["unresolved"]))
        for row in r["unresolved"]:
            print(" ",row["id"],"|",", ".join(x["type"] for x in row["reasons"]))
        print("SKU | Saldo comercial em atraso final antes -> depois | Quantidade-dias de atraso antes -> depois")
        for sku,b in sorted(r["before"].items()):
            a=r["after"][sku]
            if b["backlog_quantity_days"] or a["backlog_quantity_days"]:
                print(sku,"|",b["end_backlog"],"->",a["end_backlog"],"|",b["backlog_quantity_days"],"->",a["backlog_quantity_days"])
    print("\nCompras condicionais não são confirmadas. OPs existentes não são reprogramadas automaticamente.")
    print("Heurística por data; preserva quantidades, testa BOM vigente, estoque e minutos por recurso.")
    print("Sem ótimo global, fracionamento de OP, ajuste de compras, sequência intradiária ou calendário completo de lead time.")
    print("Saldo final zerado não implica entrega no prazo. Nenhuma escrita no ERP.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args=parser.parse_args()
    try:
        profile=load_profile(args.company)
        db=ROOT/(args.company+".sqlite")
        snapshot=normalize(profile,db)
        routes,calendar=read_capacity(profile,db,snapshot)
        show(evaluate(snapshot,profile["planning_schedule"]["day_basis"],routes,calendar))
    except (ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
