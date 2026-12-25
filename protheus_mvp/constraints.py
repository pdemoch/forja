"""Fixed-date material and finite-capacity screening for the synthetic MVP.

This is not an APS optimizer. It screens the MRP target dates and does not
automatically reschedule blocked orders. The conditional scenario assumes the
proposed purchases arrive at their earliest allowed dates, not confirmation.
"""
import argparse
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from normalizer import (
    ROOT, ConfigurationError, Reader, day, index_unique, load_profile, normalize,
    qty, require, text,
)
from planner import plan
from routing import allocate, preferred_targets, validate_route
from route_sources import from_rows, routing_fields, routing_mode, operations
import hourly
from lot_inventory import pools
from commercial_service import Queue
from manufacturing_yield import details as yield_details
import resource_policy

ZERO = Decimal(0)
ONE = timedelta(days=1)

def read_routes(profile,database,snapshot):
    path=Path(database).resolve()
    require(path.is_file(),"Banco sintético inexistente")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader=Reader(db,profile)
        return from_rows(reader.rows("SG2",routing_fields(profile)),snapshot["data"]["products"],routing_mode(profile))

def read_calendar(profile,database):
    path=Path(database).resolve()
    require(path.is_file(),"Banco sintético inexistente")
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader=Reader(db,profile)
        calendar={}
        for r in reader.rows(profile["rules"]["calendar_source"],("DAY","RESOURCE","AVAILABLE_MIN")):
            d=day(r["DAY"],"Calendário data").isoformat()
            resource=text(r["RESOURCE"],"Calendário recurso")
            key=(resource,d)
            require(key not in calendar,"Calendário duplicado: "+resource+"/"+d)
            calendar[key]=qty(r["AVAILABLE_MIN"],"Minutos disponíveis")
        return calendar

def read_capacity(profile,database,snapshot):
    """Read fixture routes and calendar; callers may use independent readers."""
    return read_routes(profile,database,snapshot),read_calendar(profile,database)

def screen(snapshot, planning, routes, calendar, include_proposed_purchases=False, shift_windows=None, proposed_sequence="due"):
    require(proposed_sequence in ("due","sku_group","small_load"),"Sequência de propostas inválida")
    require(type(include_proposed_purchases) is bool,"Cenário de compras inválido")
    require(planning["company_id"]==snapshot["company_id"] and planning["profile_hash"]==snapshot["profile_hash"] and
            planning["snapshot_date"]==snapshot["snapshot_date"] and planning["horizon_end"]==snapshot["horizon_end"],
            "Plano e snapshot incompatíveis")
    first,last = date.fromisoformat(snapshot["snapshot_date"]),date.fromisoformat(snapshot["horizon_end"])
    first_s,last_s = first.isoformat(),last.isoformat()
    data = snapshot["data"]
    gross_calendar=dict(calendar)
    calendar,maintenance,setup=resource_policy.prepare(data,routes,calendar,shift_windows)
    last_group={}
    hourly_mode=shift_windows is not None
    windows={}
    booked=defaultdict(list)
    if hourly_mode:
        windows,calendar=hourly.prepare(shift_windows,calendar,routes,first_s,last_s)
    days = [(first+timedelta(days=i)).isoformat() for i in range((last-first).days+1)]
    data = snapshot["data"]
    require(planning.get("conditional_receipts",[])==data.get("conditional_receipts",[]),"Hipóteses de recebimento incompatíveis")
    require(planning.get("transfer_receipts",[])==data.get("transfer_receipts",[]),"Hipótese de transferência incompatível")
    require(planning.get("recovery_receipts",[])==data.get("recovery_receipts",[]),"Hipótese de recuperação incompatível")
    products = data["products"]
    jobs = {}
    by_start = defaultdict(list)
    supply = defaultdict(list)
    commercial = defaultdict(list)
    results = {}
    purchase_scenario = []
    demands_by_op = defaultdict(list)
    for r in data["commitments"]:
        demands_by_op[r["op_id"]].append(r)
    for r in data["demand"]:
        if r["due"]<=last_s:
            commercial[max(first_s,r["due"])].append(r)
    for r in data["confirmed_receipts"]+data.get("conditional_receipts",[]):
        if first_s<=r["due"]<=last_s:
            supply[r["due"]].append((r["sku"],r["quantity"],r["id"],"conditional_receipts" if "order_id" in r else "confirmed_receipts",r.get("order_id")))
    for r in data.get("transfer_receipts",[]):
        if first_s<=r["due"]<=last_s:
            supply[r["due"]].append((r["sku"],r["quantity"],r["id"],"transfer_receipts",None))
    for r in data.get("recovery_receipts",[]):
        if first_s<=r["due"]<=last_s:
            supply[r["due"]].append((r["sku"],r["quantity"],r["id"],"recovery_receipts",None))
    for p in planning["proposals"]:
        if p["kind"]!="purchase":
            continue
        actual = max(p["receipt_date"],p["earliest_receipt_if_started_now"])
        record = {"id":p["id"],"sku":p["sku"],"quantity":p["quantity"],"target":p["receipt_date"],
                  "conditional_arrival":actual,"included":include_proposed_purchases and first_s<=actual<=last_s}
        purchase_scenario.append(record)
        if record["included"]:
            supply[actual].append((p["sku"],p["quantity"],p["id"],"new_purchase",None))
    def register(job):
        job.update(yield_details(products[job["sku"]],job["quantity"]))
        key = job["id"]
        require(key not in jobs,"OP duplicada no cenário: "+key)
        jobs[key] = job
        if job["start"]>last_s:
            results[key] = {"status":"outside_horizon","reasons":[]}
        elif job["start"]<first_s:
            results[key] = {"status":"blocked","reasons":[{"type":"start_before_snapshot"}]}
        elif job["finish"]<=job["start"]:
            # Daily buckets cannot establish intraday completion/consumption.
            results[key] = {"status":"blocked","reasons":[{"type":"intraday_or_invalid_dates"}]}
        elif job["unsupported_commitment_dates"]:
            results[key] = {"status":"blocked","reasons":[{"type":"commitments_not_on_start_day"}]}
        elif not job["materials"]:
            results[key] = {"status":"blocked","reasons":[{"type":"no_remaining_material_evidence"}]}
        else:
            by_start[job["start"]].append(job)
    for r in data["production"]:
        key = "existing/"+r["id"]
        commitments = demands_by_op[r["id"]]
        register({"id":key,"sku":r["sku"],"quantity":r["quantity"],"start":r["start"],"finish":r["due"],
                  "priority":0,"origin":"existing",
                  "materials":[(c["sku"],c["quantity"]) for c in commitments],
                  "unsupported_commitment_dates":any(c["due"]!=r["start"] for c in commitments)})
    # The planner's own dated pegging identifies components of proposed OPs.
    by_parent = defaultdict(list)
    for sku,inv in planning["inventory"].items():
        for row in inv["days"]:
            for event in row["demand_sources"]:
                if event["origin"]=="proposed_parent":
                    by_parent[event["ref"]].append((sku,event["quantity"]))
    planned_materials = defaultdict(list)
    for sku,inv in planning["inventory"].items():
        for row in inv["days"]:
            for event in row["demand_sources"]:
                if event["origin"]=="planned_parent":
                    planned_materials[event["ref"]].append((sku,event["quantity"]))
    require(planning.get("planned_production",[])==data.get("planned_production",[]),"Carteira planejada incompatível")
    for r in data.get("planned_production",[]):
        register({"id":"planned/"+r["id"],"sku":r["sku"],"quantity":r["quantity"],"start":r["start"],
                  "finish":r["due"],"priority":1,"origin":"planned",
                  "materials":planned_materials[r["id"]],"unsupported_commitment_dates":False})
    for p in planning["proposals"]:
        if p["kind"]=="manufacture":
            register({"id":p["id"],"sku":p["sku"],"quantity":p["quantity"],"start":p["release_date"],
                      "finish":p["receipt_date"],"priority":2,"origin":"proposed",
                      "materials":by_parent[p["id"]],"unsupported_commitment_dates":False})
    # All target loads are shown, even when materials later block an order.
    for route in routes.values():
        if "operations" in route:
            validate_route(route)
    target_load = defaultdict(lambda:ZERO)
    for job in jobs.values():
        if not first_s<=job["start"]<=last_s:
            continue
        route = routes.get(job["sku"])
        if not route:
            continue
        if hourly_mode:
            # Desired load on the first preferred resource/start date only;
            # actual allocated load is separately reported by resource/day.
            for op in operations(route):
                alt=op["alternatives"][0]
                key=(alt["resource"],job["start"])
                if key in calendar:
                    target_load[key]+=Decimal(hourly.duration(alt,job.get("process_quantity",job["quantity"])))
            continue
        if "operations" in route:
            for res,when,minutes in preferred_targets(route,job.get("process_quantity",job["quantity"]),job["start"],job["finish"]):
                if (res,when) in calendar:
                    target_load[res,when]+=minutes
            continue
        key = (route["resource"],job["start"])
        if key not in calendar:
            continue
        target_load[key] += route["setup_minutes"] + route["minutes_per_unit"]*job.get("process_quantity",job["quantity"])
    stock = {sku:r["physical"] for sku,r in data["stock"].items()}
    lot_pools=pools(data)
    service=Queue(snapshot) if "commercial_service" in data else None
    backlog = {sku:ZERO for sku in stock}
    used = defaultdict(lambda:ZERO)
    inventory = []
    material_issues=[]
    trace_cost=data.get("manufacturing_cost_trace",False)
    if trace_cost:
        require(service is not None,"Custeio de fabricação exige atendimento por item")
    def dispatch_key(job):
        default=(job["priority"],job["finish"],job["id"])
        if job["origin"]!="proposed" or proposed_sequence=="due":
            return default
        if proposed_sequence=="sku_group":
            return (job["priority"],job["sku"],job["finish"],job["id"])
        route=routes.get(job["sku"])
        q=job.get("process_quantity",job["quantity"])
        if not route:
            estimate=Decimal("Infinity")
        elif "operations" in route:
            estimate=sum((min(a["setup_minutes"]+a["minutes_per_unit"]*q for a in op["alternatives"]) for op in operations(route)),ZERO)
        else:
            estimate=route["setup_minutes"]+route["minutes_per_unit"]*q
        return (job["priority"],estimate,job["finish"],job["id"])
    for d in days:
        # Daily assumption: scheduled receipts are available before demands
        # and starts on the same day; no intraday sequencing is asserted.
        for sku,pool in lot_pools.items():
            pool.expire(d)
            stock[sku]=pool.stock()
        for sku,amount,ref,origin,order_id in supply[d]:
            if sku in lot_pools:
                pool=lot_pools[sku]
                pool.receive(origin,ref,amount,d,order_id)
                stock[sku]=pool.stock()
            else:
                stock[sku] += amount
        if service is not None:
            backlog=service.day(d,stock,lot_pools)
        else:
            for sku in stock:
                if sku in lot_pools:
                    pool=lot_pools[sku]
                    served=pool.take(backlog[sku],d,"commercial_backlog",pool.policy["commercial_min_days"])
                    stock[sku]=pool.stock()
                else:
                    served = min(stock[sku],backlog[sku])
                    stock[sku] -= served
                backlog[sku] -= served
            for r in commercial[d]:
                sku = r["sku"]
                if sku in lot_pools:
                    pool=lot_pools[sku]
                    served=pool.take(r["quantity"],d,"commercial/"+sku+"/"+r["due"],pool.policy["commercial_min_days"])
                    stock[sku]=pool.stock()
                else:
                    served = min(stock[sku],r["quantity"])
                    stock[sku] -= served
                backlog[sku] += r["quantity"]-served
        for job in sorted(by_start[d],key=dispatch_key):
            route = routes.get(job["sku"])
            required = defaultdict(lambda:ZERO)
            for sku,amount in job["materials"]:
                required[sku] += amount
            reasons = []
            assignments=[]
            setup_event=None
            if not route:
                reasons.append({"type":"missing_route"})
            elif hourly_mode:
                assignments,errors=hourly.allocate(route,job.get("process_quantity",job["quantity"]),d,min(job["finish"],(last+ONE).isoformat()),windows,booked)
                reasons.extend(errors)
            elif "operations" in route:
                assignments,errors=allocate(route,job.get("process_quantity",job["quantity"]),d,min(job["finish"],(last+ONE).isoformat()),calendar,used)
                reasons.extend(errors)
            else:
                key = (route["resource"],d)
                extra,setup_event=resource_policy.transition(setup,last_group,key[0],d,job["sku"])
                load = route["setup_minutes"] + route["minutes_per_unit"]*job.get("process_quantity",job["quantity"])+extra
                if key not in calendar:
                    reasons.append({"type":"missing_calendar","resource":key[0]})
                elif load>calendar[key]-used[key]:
                    reasons.append({"type":"capacity_shortage","resource":key[0],"needed_minutes":load,
                                    "available_minutes":calendar[key]-used[key]})
            for sku,amount in sorted(required.items()):
                free=service.available_for_production(sku,stock) if service is not None else stock[sku]
                if free<amount:
                    reasons.append({"type":"material_shortage","sku":sku,"required":amount,
                                    "available":free,"shortage":amount-free,**({"reserved_future_mandatory":stock[sku]-free} if free!=stock[sku] else {})})
            if reasons:
                results[job["id"]] = {"status":"blocked","reasons":reasons}
                continue
            for sku,amount in required.items():
                if trace_cost:
                    material_issues.append({"op":job["id"],"sku":sku,"quantity":amount,"date":d})
                if sku in lot_pools:
                    require(lot_pools[sku].take(amount,d,job["id"],reserved=service.reserved_lots.get(sku,{}) if service is not None else None)==amount,"Consumo de OP não reconciliado")
                    stock[sku]=lot_pools[sku].stock()
                else:
                    stock[sku] -= amount
            if hourly_mode:
                hourly.reserve(assignments,booked,used)
            elif "operations" in route:
                for op in assignments:
                    used[op["resource"],op["date"]]+=op["minutes"]
            else:
                used[key] += load
                if setup_event is not None:
                    last_group[key]=setup_event["to"]
            if job["finish"]<=last_s:
                supply[job["finish"]].append((job["sku"],job["quantity"],job["id"],"production",None))
            if hourly_mode or "operations" in route:
                results[job["id"]]={"status":"passes_fixed_date_screen","reasons":[],"resource":assignments[0]["resource"],"load_minutes":sum((op["minutes"] for op in assignments),ZERO),"operations":assignments}
            else:
                results[job["id"]] = {"status":"passes_fixed_date_screen","reasons":[],
                                      "resource":route["resource"],"load_minutes":load,**({"sequence_setup":setup_event} if setup_event is not None else {})}
        inventory.append({"date":d,"stock":dict(stock),"commercial_backlog":dict(backlog)})
    for pool in lot_pools.values():
        pool.assert_conservation()
    capacity = [{"resource":res,"date":d,"available_minutes":available,
                 "target_minutes":target_load[res,d],"allocated_minutes":used[res,d],
                 "overload_minutes":max(ZERO,target_load[res,d]-available),
                 **({"gross_minutes":gross_calendar[res,d],"maintenance_minutes":maintenance.get((res,d),ZERO)} if "resource_policy" in data else {})}
                for (res,d),available in sorted(calendar.items()) if first_s<=d<=last_s]
    return {"company_id":snapshot["company_id"],"scenario":("conditional_existing_and_new" if include_proposed_purchases else "conditional_existing_only") if data.get("conditional_receipts") else ("conditional_purchases" if include_proposed_purchases else "confirmed_only"),
            "orders":[{**{k:v for k,v in job.items() if k not in ("materials","priority","unsupported_commitment_dates")},**results[key]}
                      for key,job in sorted(jobs.items())],
            "purchase_scenario":purchase_scenario,"conditional_receipts":list(data.get("conditional_receipts",[])),"capacity":capacity,"inventory":inventory,
            **({"lot_events":{sku:pool.events for sku,pool in lot_pools.items()},"lot_opening_exclusions":data["lot_control"]["exclusions"],"lot_ending":{sku:[dict(x) for x in pool.lots if x["remaining"]] for sku,pool in lot_pools.items()}} if lot_pools else {}),
            **({"commercial_service":service.report()} if service is not None else {}),
            **({"material_issues":material_issues} if trace_cost else {}),
            **({"resource_policy":data["resource_policy"]} if "resource_policy" in data else {}),
            **({"transfer_receipts":list(data["transfer_receipts"]),"transfer_assumption":True} if data.get("transfer_receipts") else {}),
            **({"recovery_actions":list(data["recovery_actions"]),"recovery_receipts":list(data.get("recovery_receipts",[]))} if data.get("recovery_actions") else {}),
            **({"timing_mode":"hourly","shift_source":"explicit_dated_windows"} if hourly_mode else {}),
            "limitations":["Triagem de datas fixas: não reprograma OPs bloqueadas.",
                           "Horários explícitos; operação indivisível, sem atravessar pausa ou meia-noite; minutos arredondados para cima. Carga alvo ilustrativa no dia inicial; entrada de produto apenas na data alvo." if hourly_mode else "Roteiro simples: carga no início. Roteiro canônico múltiplo: uma operação por dia, alternativas autorizadas, sem sequência intradiária.",
                           "Recebimentos no início do dia, atendimento comercial antes da fabricação; OP existente tem prioridade.",
                           "OP existente só recebe saldo se passar na triagem e os empenhos restantes estiverem no dia de início.",
                           "Compras propostas no cenário condicional não são pedidos ou entregas confirmadas.",
                           "FEFO, validade e qualidade inicial apenas para SKUs configurados; entradas futuras condicionadas à validade informada/hipotética e liberação. Sem conversões, transferências, segurança como reserva ou capacidade externa."]}

def show(result):
    print("\nFORJA | TRIAGEM DE RESTRIÇÕES —",result["scenario"])
    print("OP | SKU | Quantidade | Início | Fim | Resultado")
    for r in result["orders"]:
        print(r["id"],"|",r["sku"],"|",r["quantity"],"|",r["start"],"|",r["finish"],"|",
              "BLOQUEADA" if r["status"]=="blocked" else "PASSOU TRIAGEM" if r["status"]=="passes_fixed_date_screen" else "FORA DO HORIZONTE")
        for reason in r["reasons"]:
            if reason["type"]=="material_shortage":
                print("  Material:",reason["sku"],"| necessário:",reason["required"],"| disponível:",reason["available"],"| falta:",reason["shortage"])
            elif reason["type"]=="capacity_shortage":
                print("  Capacidade:",reason["resource"],"| necessário:",reason["needed_minutes"],"min | livre:",reason["available_minutes"],"min")
            else:
                print(" ",reason["type"])
    print("\nCAPACIDADE | Recurso | Data | Carga alvo | Disponível | Alocada | Sobrecarga (min)")
    for r in result["capacity"]:
        if r["target_minutes"] or r["allocated_minutes"]:
            print(" | ".join(str(r[k]) for k in ("resource","date","target_minutes","available_minutes","allocated_minutes","overload_minutes")))
    print("\nDEMANDA COMERCIAL EM ATRASO NO FIM DO HORIZONTE")
    for sku,amount in sorted(result["inventory"][-1]["commercial_backlog"].items()):
        if amount:
            print(sku,"|",amount)
    print("\nLimitações:")
    for line in result["limitations"]:
        print("-",line)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args = parser.parse_args()
    try:
        profile = load_profile(args.company)
        db = ROOT/(args.company+".sqlite")
        snapshot = normalize(profile,db)
        planning = plan(snapshot,profile["planning_schedule"]["day_basis"])
        routes,calendar = read_capacity(profile,db,snapshot)
        for conditional in (False,True):
            show(screen(snapshot,planning,routes,calendar,conditional))
    except (ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
