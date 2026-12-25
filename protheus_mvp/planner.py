"""Deterministic daily MPS/MRP for the synthetic FORJA MVP.

Infinite capacity, lot multiples, date-based netting and multilevel BOM.
Proposed receipts are hypothetical, never ERP orders or confirmed supply.
"""
import argparse
import heapq
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal, ROUND_CEILING

from normalizer import ROOT, ConfigurationError, load_profile, normalize, require
from procurement import lot_quantity, dates_for_purchase
from lot_inventory import Pool
from manufacturing_yield import details as yield_details, process_quantity

ZERO = Decimal(0)
ONE_DAY = timedelta(days=1)

def parse_day(value):
    return date.fromisoformat(value)

def working(day, basis):
    return basis == "calendar_days" or day.weekday() < 5

def previous_workday(day, basis):
    while not working(day,basis):
        day -= ONE_DAY
    return day

def move_workdays(day, steps, basis):
    step = ONE_DAY if steps >= 0 else -ONE_DAY
    for _ in range(abs(steps)):
        day += step
        while not working(day,basis):
            day += step
    return day

def topological(products, bom):
    """Parents before children; conservative union of all horizon BOM versions."""
    children = {sku:set() for sku in products}
    indegree = {sku:0 for sku in products}
    intervals = defaultdict(list)
    for row in bom:
        parent, child = row["parent"], row["component"]
        start, end = parse_day(row["valid_from"]),parse_day(row["valid_to"])
        for a,b in intervals[parent,child]:
            require(end < a or start > b, "BOM com vigências sobrepostas: "+parent+"/"+child)
        intervals[parent,child].append((start,end))
        if child not in children[parent]:
            children[parent].add(child)
            indegree[child] += 1
    ready = [s for s,v in indegree.items() if not v]
    heapq.heapify(ready)
    result = []
    while ready:
        sku = heapq.heappop(ready)
        result.append(sku)
        for child in sorted(children[sku]):
            indegree[child] -= 1
            if indegree[child] == 0:
                heapq.heappush(ready,child)
    require(len(result)==len(products),"Ciclo de estrutura de produtos no horizonte")
    return result

def sum_events(events):
    return sum((e["quantity"] for e in events),ZERO)

def plan(snapshot, basis):
    require(basis in ("weekdays","calendar_days"), "Base de dias não suportada")
    first,last = parse_day(snapshot["snapshot_date"]),parse_day(snapshot["horizon_end"])
    days = [first+timedelta(days=i) for i in range((last-first).days+1)]
    require(bool(days),"Horizonte vazio")
    data = snapshot["data"]
    products,bom = data["products"],data["bom"]
    strategy=snapshot.get("planning_strategy","legacy")
    master_scope=data.get("mts_master_proposals",[])
    require(isinstance(master_scope,list) and len(set(master_scope))==len(master_scope) and all(isinstance(k,str) and k in products and products[k]["kind"]=="finished" and products[k]["planning_enabled"] for k in master_scope),"Escopo de prévia mestre inválido")
    require(not master_scope or strategy=="MTS","Prévia mestre exige MTS")
    master_scope=set(master_scope)
    order = topological(products,bom)
    by_parent=defaultdict(list)
    for link in bom:
        by_parent[link['parent']].append(link)
    mts_gaps=set()
    gross = defaultdict(list)
    committed_in = defaultdict(list)
    proposed_in = defaultdict(list)
    alerts = []
    proposals = []
    ledger = {}
    tracked=data.get("lot_control",{}).get("policy",{})
    def add_gross(row, origin, ref):
        if row["quantity"] <= ZERO:
            return
        original = parse_day(row["due"])
        if original > last:
            return
        d = max(first,original)
        gross[row["sku"],d].append({"quantity":row["quantity"],"origin":origin,"ref":ref,"original_due":original.isoformat()})
        if original < first:
            alerts.append({"type":"overdue_demand","sku":row["sku"],"date":original.isoformat(),"ref":ref})
    for r in data["demand"]:
        add_gross(r,"commercial",r["sku"]+"/"+r["due"])
    for r in data["commitments"]:
        add_gross(r,"existing_op_commitment",r["op_id"])
    for key in ("production","confirmed_receipts","conditional_receipts","transfer_receipts","recovery_receipts"):
        for r in data.get(key,[]):
            d = parse_day(r["due"])
            if d < first:
                alerts.append({"type":"overdue_supply_excluded","sku":r["sku"],"date":r["due"],"ref":r["id"]})
            elif d <= last:
                ev={"quantity":r["quantity"],"origin":key,"ref":r["id"]}
                if r["sku"] in tracked and key=="conditional_receipts":
                    ev["order_id"]=r["order_id"]
                committed_in[r["sku"],d].append(ev)
    # Planned OPs are intended supply, not confirmed receipts. Virtual
    # explosion is one level per order; the normal netting loop decides
    # whether intermediate stock/OPs cover requirements before exploding more.
    for r in data.get("planned_production",[]):
        start,finish=parse_day(r["start"]),parse_day(r["due"])
        if start>last:
            continue
        require(start>=first,"OP planejada com início vencido; revisar antes de explodir: "+r["id"])
        links=[x for x in by_parent[r["sku"]] if parse_day(x["valid_from"])<=start<=parse_day(x["valid_to"])]
        require(bool(links),"Sem estrutura vigente para OP planejada "+r["id"])
        if finish<=last:
            committed_in[r["sku"],finish].append({"quantity":r["quantity"],"origin":"planned_production","ref":r["id"]})
        gross_quantity=process_quantity(products[r["sku"]],r["quantity"])
        for link in links:
            add_gross({"sku":link["component"],"due":r["start"],"quantity":gross_quantity*link["quantity"]},"planned_parent",r["id"])
    # Requests and pending purchases are deliberately not receipts.
    # Only proposed manufacturing is exploded. Existing OP requirements
    # were already imported as dated SD4 commitments.
    for sku in order:
        item = products[sku]
        balance = data["stock"][sku]["physical"]
        safety = item["safety_stock"] if item["planning_enabled"] else ZERO
        pool=Pool(data,sku) if sku in tracked else None
        for d in days:
            events = gross[sku,d]
            if pool is None:
                balance += sum_events(committed_in[sku,d]) - sum_events(events)
                need=max(ZERO,safety-balance)
            else:
                balance=pool.step(d.isoformat(),committed_in[sku,d],events)
                target=max(first,previous_workday(d,basis))
                expiry=target+timedelta(days=pool.policy["new_shelf_days"])
                eligible=sum((e["remaining"] for e in pool.pending if expiry>=d+timedelta(days=e["min_days"])),ZERO)
                if eligible<pool.backlog():
                    alerts.append({"type":"lot_shelf_life_unmet","sku":sku,"date":d.isoformat(),"ref":"validade futura insuficiente"})
                # An incompatible lot cannot offset backlog. Do not buy
                # repeatedly to cover requirements impossible under this shelf policy.
                need=eligible+max(ZERO,safety-pool.stock()) if expiry>=d else ZERO
            if not item["planning_enabled"] or need<=ZERO:
                continue
            if strategy=="MTS" and item["kind"]=="finished" and sku not in master_scope:
                # PCP owns the finished-goods master schedule. Show gaps,
                # but do not silently issue competing planned finished OPs.
                if sku not in mts_gaps:
                    mts_gaps.add(sku)
                    alerts.append({"type":"mts_master_schedule_gap","sku":sku,"date":d.isoformat(),"ref":"revisar plano mestre"})
                continue
            lot = item["lot_multiple"]
            amount = lot_quantity(need,item)
            receipt = previous_workday(d,basis)
            release = move_workdays(receipt,-item["lead_days"],basis)
            effective_receipt = max(first,receipt)
            earliest_start = first
            while not working(earliest_start,basis):
                earliest_start += ONE_DAY
            earliest_receipt = move_workdays(earliest_start,item["lead_days"],basis)
            mode = "purchase" if item["kind"]=="raw" else "manufacture"
            proposal = {
                "id":mode+"/"+sku+"/"+d.isoformat(),"sku":sku,"unit":item["unit"],"kind":mode,
                "need_date":d.isoformat(),"release_date":release.isoformat(),"receipt_date":receipt.isoformat(),
                "quantity":amount,"net_requirement":need,"safety_stock":safety,
                "timing":"past_due" if release < first else "within_lead_time",
                "earliest_receipt_if_started_now":earliest_receipt.isoformat(),
                "sources":list(events),"capacity_verified":False,
            }
            proposal.update(minimum_lot=item.get("minimum_lot"),lot_multiple=lot,lot_excess=amount-need,
                            lead_days=item["lead_days"],parameter_source=item.get("lot_policy_source","Cadastro agregado legado; mínimo não informado"))
            if mode=="manufacture":
                proposal.update(yield_details(item,amount))
                if sku in master_scope:
                    proposal["master_preview"]=True
            if mode=="purchase":
                cycle=dates_for_purchase(item,receipt,earliest_start,basis,move_workdays)
                proposal["purchase_cycle"]=cycle
                if cycle is not None:
                    require(cycle["request_date"]==release.isoformat() and cycle["earliest_receipt"]==earliest_receipt.isoformat(),"Prazo de compra inconsistente")
            if release < first:
                alerts.append({"type":"release_past_due","sku":sku,"date":release.isoformat(),"ref":proposal["id"]})
            proposals.append(proposal)
            event={"quantity":amount,"origin":"proposal","ref":proposal["id"]}
            if pool is None:
                proposed_in[sku,effective_receipt].append(event)
                balance += amount
            else:
                # Do not retroactively serve a previous date. Expiry is still
                # anchored to the target receipt, not extended to the need date.
                event["expiry_base"]=effective_receipt.isoformat()
                proposed_in[sku,d].append(event)
                proposal["lot_pending_sources"]=[dict(x) for x in pool.pending]
                pool.receive("proposal",proposal["id"],amount,d.isoformat(),expiry_base=event["expiry_base"])
                pool.serve(d.isoformat())
                balance=pool.net()
            if mode=="manufacture":
                # For past-due starts the horizon snapshot is the earliest
                # available BOM reference; this is provisional, not a valid OP.
                structure_day = max(first,release)
                links = [r for r in by_parent[sku] if parse_day(r["valid_from"])<=structure_day<=parse_day(r["valid_to"])]
                require(bool(links),"Sem estrutura vigente para fabricar "+sku+" em "+structure_day.isoformat())
                proposal["bom_reference_date"] = structure_day.isoformat()
                gross_quantity=process_quantity(item,amount)
                for link in links:
                    add_gross({"sku":link["component"],"due":release.isoformat(),"quantity":gross_quantity*link["quantity"]},
                              "proposed_parent",proposal["id"])
        # Three distinct scenarios. The second deliberately includes dependent
        # demand from proposed production; it is not the existing-orders-only case.
        base = exposure = ideal = data["stock"][sku]["physical"]
        daily = []
        lot_ledgers={k:Pool(data,sku) for k in ("baseline","exposure","ideal")} if pool is not None else {}
        for d in days:
            events = gross[sku,d]
            existing = sum_events([e for e in events if e["origin"] not in ("proposed_parent","planned_parent")])
            all_demand = sum_events(events)
            conditional = sum_events([e for e in committed_in[sku,d] if e["origin"]=="conditional_receipts"])
            scheduled = sum_events([e for e in committed_in[sku,d] if e["origin"]=="planned_production"])
            virtual = sum_events([e for e in events if e["origin"]=="planned_parent"])
            transfer = sum_events([e for e in committed_in[sku,d] if e["origin"]=="transfer_receipts"])
            recovery = sum_events([e for e in committed_in[sku,d] if e["origin"]=="recovery_receipts"])
            firm = sum_events(committed_in[sku,d])-conditional-scheduled-transfer-recovery
            suggestions = sum_events(proposed_in[sku,d])
            if not lot_ledgers:
                base += firm+conditional+transfer+recovery-existing
                exposure += firm+conditional+transfer+recovery+scheduled-all_demand
                ideal += firm+conditional+transfer+recovery+scheduled+suggestions-all_demand
            else:
                receipts=committed_in[sku,d]
                base=lot_ledgers["baseline"].step(d.isoformat(),[e for e in receipts if e["origin"]!="planned_production"],[e for e in events if e["origin"] not in ("proposed_parent","planned_parent")])
                exposure=lot_ledgers["exposure"].step(d.isoformat(),receipts,events)
                ideal_pool=lot_ledgers["ideal"]
                ideal_pool.step(d.isoformat(),receipts,events)
                for e in proposed_in[sku,d]:
                    ideal_pool.receive(e["origin"],e["ref"],e["quantity"],d.isoformat(),e.get("order_id"),e.get("expiry_base"))
                ideal_pool.serve(d.isoformat())
                ideal=ideal_pool.net()
            daily.append({"date":d.isoformat(),"existing_demand":existing,"dependent_new_demand":all_demand-existing,
                          "confirmed_receipts":firm,"conditional_receipts":conditional,"planned_receipts":scheduled,"virtual_planned_demand":virtual,"proposed_receipts":suggestions,
                          "baseline":base,"exposure":exposure,"ideal":ideal,
                          "demand_sources":list(events),"receipt_sources":list(committed_in[sku,d]),
                          "proposal_sources":list(proposed_in[sku,d]),
                          **({"transfer_receipts":transfer} if data.get("transfer_receipts") else {}),
                          **({"recovery_receipts":recovery} if data.get("recovery_actions") else {})})
            if lot_ledgers:
                daily[-1]["lots"]={k:v.detail() for k,v in lot_ledgers.items()}
        for v in lot_ledgers.values():
            v.assert_conservation()
        if pool is not None:
            pool.assert_conservation()
        def first_date(column, predicate):
            return next((r["date"] for r in daily if predicate(r[column])),None)
        ledger[sku] = {"unit":item["unit"],"safety_stock":safety,"days":daily,
                       "baseline_first_shortage":first_date("baseline",lambda v:v<ZERO),
                       "exposure_first_shortage":first_date("exposure",lambda v:v<ZERO),
                       "exposure_first_zero_or_negative":first_date("exposure",lambda v:v<=ZERO),
                       "exposure_first_below_safety":first_date("exposure",lambda v:v<safety),
                       "ideal_first_shortage":first_date("ideal",lambda v:v<ZERO),
                       "max_exposure_deficit":max(ZERO,-min(r["exposure"] for r in daily))}
        if lot_ledgers:
            ledger[sku]["lot_events"]={k:v.events for k,v in lot_ledgers.items()}
    return {"company_id":snapshot["company_id"],"snapshot_date":first.isoformat(),"horizon_end":last.isoformat(),
            "profile_hash":snapshot["profile_hash"],"day_basis":basis,"status":"requirements_only",
            "planning_strategy":strategy,"planned_production":list(data.get("planned_production",[])),
            "conditional_receipts":list(data.get("conditional_receipts",[])),
            **({"transfer_receipts":list(data["transfer_receipts"])} if data.get("transfer_receipts") else {}),
            **({"recovery_receipts":list(data.get("recovery_receipts",[]))} if data.get("recovery_actions") else {}),
            "proposals":sorted(proposals,key=lambda r:(r["need_date"],r["sku"])),
            "inventory":ledger,"alerts":alerts,
            "limitations":["Capacidade infinita; sem sequenciamento ou confirmação de materiais.",
                           "Recebimentos hipotéticos podem exigir datas de início já vencidas.",
                           "Dias úteis significam segunda a sexta, sem feriados ou calendário real.",
                           "FEFO e validade apenas para SKUs configurados, validade de novos lotes hipotética; rendimento homogêneo opt-in por SKU, sem conversões de unidade, rendimento por operação ou coprodutos. Fornecedor e prazo segmentado dependem de política explícita."]}

def show_report(result):
    print("FORJA | MPS/MRP — necessidades teóricas, não plano viável")
    print("Empresa:",result["company_id"],"| Base:",result["snapshot_date"],"| Horizonte:",result["horizon_end"],"| Dias:",result["day_basis"])
    for kind,label in (("manufacture","PRODUÇÃO"),("purchase","AQUISIÇÃO")):
        print("\n"+label)
        print("SKU | Quantidade | Início/emissão limite | Recebimento/fim alvo | Prazo")
        for p in result["proposals"]:
            if p["kind"]==kind:
                status = "VENCIDO" if p["timing"]=="past_due" else "Prazo teórico"
                print(p["sku"],"|",p["quantity"],p["unit"],"|",p["release_date"],"|",p["receipt_date"],"|",status)
                if p["timing"]=="past_due":
                    print("  Primeira conclusão/entrega teórica se iniciar agora:",p["earliest_receipt_if_started_now"])
    print("\nRUPTURAS SEM NOVOS SUPRIMENTOS, incluindo consumo da produção proposta")
    print("SKU | Primeiro saldo negativo | Déficit máximo | Primeira ruptura só com carteira atual")
    for sku,r in sorted(result["inventory"].items()):
        print(sku,"|",r["exposure_first_shortage"] or "—","|",r["max_exposure_deficit"],r["unit"],"|",r["baseline_first_shortage"] or "—")
    print("\nAlertas:",len(result["alerts"]))
    for a in result["alerts"]:
        print(a["type"],"|",a["sku"],"|",a["date"],"|",a["ref"])
    print("\nLimitações:")
    for limit in result["limitations"]:
        print("-",limit)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    parser.add_argument("--sku",help="Exibir projeção diária de um SKU")
    args = parser.parse_args()
    try:
        profile = load_profile(args.company)
        result = plan(normalize(profile,ROOT/(args.company+".sqlite")),profile["planning_schedule"]["day_basis"])
        show_report(result)
        if args.sku:
            require(args.sku in result["inventory"],"SKU inexistente")
            print("\nData | Demanda atual | Demanda nova | Entradas confirmadas | Entradas sugeridas | Saldo atual | Exposição | Ideal")
            for r in result["inventory"][args.sku]["days"]:
                print(" | ".join(str(r[k]) for k in ("date","existing_demand","dependent_new_demand","confirmed_receipts","proposed_receipts","baseline","exposure","ideal")))
    except (ConfigurationError,ValueError,KeyError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
