"""Compare feasible, conditional scenarios without inventing cost or commitments.

A bounded deterministic search, not a mathematical global optimum. Never
changes ERP orders, the original snapshot, or supplier commitments.
"""
import argparse
import copy
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

from normalizer import ConfigurationError,require
from constraints import screen
from planner import plan
from reschedule import recover,backlog_metrics
from supply_scenarios import reuse_pending,quantities
from commercial_service import eligible as service_eligible,no_worse as service_no_worse

ZERO=Decimal(0)
PASSED="passes_fixed_date_screen"
POLICIES={
    "no_negotiation":"Sem negociação de pedidos pendentes",
    "confirm_current":"Negociar confirmação nas datas atuais",
    "advance":"Negociar confirmação e antecipação",
}

def by_sku(rows):
    amounts=defaultdict(lambda:ZERO)
    for r in rows:
        amounts[r["sku"]]+=r["quantity"]
    return dict(amounts)

def metrics(result,allocations,products):
    # All measures remain per SKU; no arbitrary aggregation across units.
    assumed=[r for r in result["purchase_scenario"] if r["included"]]
    advancement=defaultdict(lambda:ZERO)
    for r in allocations:
        days=(date.fromisoformat(r["original_due"])-date.fromisoformat(r["due"])).days
        require(days>=0,"Antecipação negativa")
        advancement[r["sku"]]+=r["quantity"]*days
    fixed_failed={r["id"] for r in result["orders"] if r["origin"] in ("existing","planned") and r["status"]=="blocked"}
    return {"backlog":backlog_metrics(result),"new_assumed":by_sku(assumed),
            "negotiated":by_sku(allocations),"advance_quantity_days":dict(advancement),
            "fixed_blocked":sorted(fixed_failed),
            "blocked_proposed":sum(r["origin"]=="proposed" and r["status"]=="blocked" for r in result["orders"]),
            "units":{k:p["unit"] for k,p in products.items()}}

def dominates(left,right):
    """Pareto comparison: backlog per SKU/day and distinct fixed OP identities.

    Less conditional purchasing/negotiation is preferred only when service
    and other objectives are not worse. No total order or hidden weights.
    """
    if not service_eligible(left["screen"]) or not service_no_worse(right["screen"],left["screen"]):
        return False
    a,b=left["metrics"],right["metrics"]
    strict=False
    failed_a,failed_b=set(a["fixed_blocked"]),set(b["fixed_blocked"])
    if not failed_a<=failed_b:
        return False
    strict=failed_a<failed_b
    ai,bi=left["screen"]["inventory"],right["screen"]["inventory"]
    require(len(ai)==len(bi),"Horizontes incompatíveis")
    for x,y in zip(ai,bi):
        require(x["date"]==y["date"] and set(x["commercial_backlog"])==set(y["commercial_backlog"]),"Demanda incompatível")
        for sku,v in x["commercial_backlog"].items():
            w=y["commercial_backlog"][sku]
            if v>w:
                return False
            strict=strict or v<w
    for metric in ("new_assumed","negotiated","advance_quantity_days"):
        for sku in a[metric].keys()|b[metric].keys():
            x,y=a[metric].get(sku,ZERO),b[metric].get(sku,ZERO)
            if x>y:
                return False
            strict=strict or x<y
    # Proposed OP identities differ across MRP recalculations. Do not rank
    # by their count or assume that fewer proposed orders means better.
    return strict

def frontier(candidates):
    return [a["id"] for a in candidates if service_eligible(a["screen"]) and not any(b is not a and dominates(b,a) for b in candidates)]

def optimize(snapshot,basis,routes,calendar,shift_windows=None,max_trials=100):
    require(type(max_trials) is int and 0<=max_trials<=10000,"Limite de tentativas por cenário inválido")
    require(not snapshot["data"].get("conditional_receipts"),"Use o snapshot original")
    products=snapshot["data"]["products"]
    original=plan(snapshot,basis)
    sources=[("no_negotiation",snapshot,original,[])]
    for policy,allow in (("confirm_current",False),("advance",True)):
        n=reuse_pending(snapshot,basis,allow_advance=allow)
        sources.append((policy,n["scenario_snapshot"],n["scenario_plan"],n["allocations"]))
    candidates=[]
    def record(policy,allow_new,mode,result,planning,allocations,moves,trials,budget):
        key=policy+"/"+("new" if allow_new else "no_new")+"/"+mode
        candidates.append({"id":key,"policy":policy,"new_purchase_hypothesis":allow_new,"mode":mode,
            "conditional":bool(allocations or any(r["included"] for r in result["purchase_scenario"])),
            "metrics":metrics(result,allocations,products),"screen":result,
            "negotiation_actions":copy.deepcopy(allocations),
            "new_purchase_actions":[dict(r) for r in result["purchase_scenario"] if r["included"]],
            "theoretical_new_requirements":quantities(planning),
            "moves":copy.deepcopy(moves),"trials":trials,"budget_exhausted":budget})
    for policy,s,p,allocations in sources:
        for allow_new in (False,True):
            r=recover(s,p,routes,calendar,allow_new,shift_windows=shift_windows,max_trials=max_trials)
            record(policy,allow_new,"fixed",r["fixed_screen"],p,allocations,[],0,False)
            record(policy,allow_new,"recovered",r["recovered_screen"],p,allocations,r["moves"],r["trials"],r["budget_exhausted"])
    ids=frontier(candidates)
    return {"company_id":snapshot["company_id"],"snapshot_date":snapshot["snapshot_date"],"horizon_end":snapshot["horizon_end"],
            "timing_mode":"hourly" if shift_windows is not None else "daily",
            "candidates":candidates,"pareto_ids":ids,"baseline_id":"no_negotiation/no_new/fixed",
            "max_trials_per_policy":max_trials,"total_trials":sum(r["trials"] for r in candidates),
            "search_limited":any(r["budget_exhausted"] for r in candidates),
            "limitations":["Comparação de hipóteses e busca limitada; não é ótimo global nem plano liberado.",
                           "Sem preço/custo homologado, não há objetivo financeiro; quantidades não são somadas entre SKUs.",
                           "Preserva OPs existentes e mestre; só sugere postergar OPs propostas.",
                           "Recuperação congela quantidades e compras; não recalcula lote ou necessidade após mover OP.",
                           "Compra pendente negociada não é confirmada; compras novas são hipotéticas.",
                           "Backlog representa demanda efetiva do modelo (inclui previsão na política MTS), não apenas vendas firmes."]}

def fmt_map(values,units):
    return "; ".join(f"{sku}: {v} {units[sku]}" for sku,v in sorted(values.items()) if v) or "Nenhum"

def show(result):
    print("FORJA | COMPARAÇÃO INTEGRADA DE ALTERNATIVAS |",result["company_id"])
    print("Horizonte:",result["snapshot_date"],"a",result["horizon_end"],"| modo:",result["timing_mode"])
    print("Alternativas avaliadas:",len(result["candidates"]),"| replays:",result["total_trials"],"| limite atingido:",result["search_limited"])
    for r in result["candidates"]:
        m=r["metrics"]
        print("\n",r["id"],"|","NÃO DOMINADA" if r["id"] in result["pareto_ids"] else "Restrição comercial não atendida" if not service_eligible(r["screen"]) else "Dominada")
        print(" ",POLICIES[r["policy"]],"| compra nova hipotética:", "Sim" if r["new_purchase_hypothesis"] else "Não")
        print("  Demanda não atendida ao fim:",fmt_map({k:v["end_backlog"] for k,v in m["backlog"].items()},m["units"]))
        print("  Quantidade-dias sem atendimento:",fmt_map({k:v["backlog_quantity_days"] for k,v in m["backlog"].items()},{k:u+"-dia" for k,u in m["units"].items()}))
        print("  Novas compras incluídas:",fmt_map(m["new_assumed"],m["units"]))
        print("  Compras pendentes a negociar:",fmt_map(m["negotiated"],m["units"]))
        print("  OPs da carteira bloqueadas:",", ".join(m["fixed_blocked"]) or "Nenhuma","| OPs propostas bloqueadas:",m["blocked_proposed"])
        if r["id"] in result["pareto_ids"]:
            for a in r["negotiation_actions"]:
                print("  NEGOCIAR",a["order_id"],a["sku"],a["quantity"],a["original_due"],"->",a["due"])
            for a in r["new_purchase_actions"]:
                print("  COMPRAR (hipótese)",a["sku"],a["quantity"],"receber",a["conditional_arrival"])
            for a in r["moves"]:
                print("  REPROGRAMAR PROPOSTA",a["id"],a["original_start"],"->",a["new_start"],"| fim",a["new_finish"])
    print("\nNão existe uma única melhor alternativa sem política de decisão e custos homologados.")
    for x in result["limitations"]:
        print("-",x)

def main():
    from decision_center import load_company
    from complements import Store
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=("empresa_a","empresa_b"))
    parser.add_argument("--turnos",type=Path)
    parser.add_argument("--cadastros",type=Path)
    parser.add_argument("--max-tentativas",type=int,default=100)
    args=parser.parse_args()
    try:
        entries,local=[],None
        if args.cadastros:
            require(args.cadastros.is_file(),"Banco FORJA inexistente")
            store=Store(args.cadastros)
            entries,local=store.read(args.company),store.read_routing(args.company)
        d=load_company(args.company,entries,local)
        require(d["analysis"] is not None and d["local_routing_valid"],"Dados de materiais ou roteiros indisponíveis")
        # A partial daily calendar must not be treated as usable daily capacity.
        require(args.turnos is not None or d["stages"]["capacity"]["status"]=="calculated","Capacidade diária indisponível; consulte Diagnóstico")
        rows=json.loads(args.turnos.read_text(encoding="utf-8")) if args.turnos else None
        show(optimize(d["snapshot"],d["profile"]["planning_schedule"]["day_basis"],d["routes"],d["calendar"],rows,args.max_tentativas))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
