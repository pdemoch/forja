"""Conditional reuse of pending purchase balances before creating new orders.

The original snapshot is immutable. Only explicitly tagged scenario receipts
are added to a copy; they never become confirmed ERP supply.
"""
import argparse
import copy
import sqlite3
from collections import defaultdict
from decimal import Decimal

from normalizer import ROOT, ConfigurationError, load_profile, normalize, require
from planner import plan
from constraints import read_capacity, screen

ZERO = Decimal(0)

def reuse_pending(snapshot, basis, allow_advance=True):
    """Greedy allocation of current lot-rounded MRP proposals to pending PCs.

    Every allocated slice is deducted from the original pending balance once.
    It is a negotiation target, not a supplier commitment. No confirmed receipt
    is moved or reduced. Orders outside the horizon and overdue orders are left
    for separate review.
    """
    require(type(allow_advance) is bool,"Política de antecipação inválida")
    require(not snapshot["data"].get("conditional_receipts"),"Use o snapshot original, não um cenário")
    original=plan(snapshot,basis)
    scenario=copy.deepcopy(snapshot)
    data=scenario["data"]
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    pending=data["pending_purchases"]
    remaining={r["id"]:r["quantity"] for r in pending}
    require(len(remaining)==len(pending),"Pedidos pendentes duplicados")
    allocations=[]
    pending_by_sku=defaultdict(list)
    for r in sorted(pending,key=lambda r:(r['due'],r['id'])):
        if first<=r['due']<=last:
            pending_by_sku[r['sku']].append(r)
    for p in sorted(original["proposals"],key=lambda p:(p["need_date"],p["sku"],p["id"])):
        if p["kind"]!="purchase":
            continue
        target=p["receipt_date"]
        if not first<=target<=last:
            continue
        need=p["quantity"]
        options=(r for r in pending_by_sku[p["sku"]] if (allow_advance or r["due"]<=target) and remaining[r["id"]]>ZERO)
        for r in options:
            amount=min(need,remaining[r["id"]])
            if amount<=ZERO:
                continue
            due=min(target,r["due"])
            remaining[r["id"]]-=amount
            need-=amount
            allocations.append({"id":"scenario/"+r["id"]+"/"+p["id"],
                                "order_id":r["id"],"sku":r["sku"],"quantity":amount,
                                "original_due":r["due"],"due":due,"proposal_id":p["id"],
                                "supplier":r.get("supplier"),
                                "action":"negotiate_advance" if due<r["due"] else "negotiate_confirmation",
                                "confirmed":False})
            if need==ZERO:
                break
    data["conditional_receipts"]=allocations
    data["pending_purchases"]=[{**r,"quantity":remaining[r["id"]]} for r in pending if remaining[r["id"]]>ZERO]
    balances=[{"order_id":r["id"],"sku":r["sku"],"original":r["quantity"],
               "allocated":r["quantity"]-remaining[r["id"]],"unallocated":remaining[r["id"]],
               "original_due":r["due"]} for r in pending]
    recalculated=plan(scenario,basis)
    return {"original_plan":original,"scenario_plan":recalculated,"scenario_snapshot":scenario,
            "allocations":allocations,"pending_balances":balances}

def quantities(planning):
    result=defaultdict(lambda:ZERO)
    for p in planning["proposals"]:
        if p["kind"]=="purchase":
            result[p["sku"]]+=p["quantity"]
    return dict(result)

def evaluate_materials(snapshot,basis):
    """MRP and negotiation hypotheses without requiring resource data."""
    r=reuse_pending(snapshot,basis)
    original,recalculated=r["original_plan"],r["scenario_plan"]
    old,new=quantities(original),quantities(recalculated)
    r["new_purchase_comparison"]=[{"sku":sku,"unit":snapshot["data"]["products"][sku]["unit"],
                                  "original":old.get(sku,ZERO),"remaining":new.get(sku,ZERO),
                                  "difference":old.get(sku,ZERO)-new.get(sku,ZERO)}
                                 for sku in sorted(old.keys()|new.keys())]
    return r

def evaluate_capacity(snapshot,r,routes,calendar,shift_windows=None):
    """Return screens separately. Never fabricate capacity for missing data."""
    original,recalculated=r["original_plan"],r["scenario_plan"]
    altered=r["scenario_snapshot"]
    return {
        "confirmed_only":screen(snapshot,original,routes,calendar,False,shift_windows=shift_windows),
        "new_purchases_only":screen(snapshot,original,routes,calendar,True,shift_windows=shift_windows),
        "negotiation_only":screen(altered,recalculated,routes,calendar,False,shift_windows=shift_windows),
        "negotiation_and_residual_new":screen(altered,recalculated,routes,calendar,True,shift_windows=shift_windows),
    }

def evaluate(snapshot,basis,routes,calendar):
    r=evaluate_materials(snapshot,basis)
    r["screens"]=evaluate_capacity(snapshot,r,routes,calendar)
    return r

def show(r):
    print("FORJA | NEGOCIAÇÃO INTEGRADA — simulação, não confirmação")
    print("Compras confirmadas preservadas nas datas originais.")
    print("\nPEDIDOS EXISTENTES | Pedido | SKU | Quantidade | Data atual | Data a negociar")
    for a in r["allocations"]:
        print(" | ".join(str(a[k]) for k in ("order_id","sku","quantity","original_due","due")))
    print("\nSALDO PENDENTE | Pedido | Original | Negociado na hipótese | Sem alocação")
    for b in r["pending_balances"]:
        print(" | ".join(str(b[k]) for k in ("order_id","original","allocated","unallocated")))
    print("\nNOVAS COMPRAS | SKU | Unidade | Antes | Depois | Diferença")
    for c in r["new_purchase_comparison"]:
        print(" | ".join(str(c[k]) for k in ("sku","unit","original","remaining","difference")))
    print("\nCARTEIRA COMERCIAL NÃO ATENDIDA AO FIM DO HORIZONTE")
    for name,s in r["screens"].items():
        backlog=s["inventory"][-1]["commercial_backlog"]
        print(name,"|",", ".join(sku+": "+str(q) for sku,q in sorted(backlog.items()) if q) or "Nenhum saldo em atraso no cenário")
        print("  OPs que passaram:",sum(o["status"]=="passes_fixed_date_screen" for o in s["orders"]),
              "| OPs bloqueadas:",sum(o["status"]=="blocked" for o in s["orders"]))
    print("\nNão confundir a hipótese com suprimento confirmado. Não alterar ERP.")
    print("Saldo sem alocação exige revisão; não é ordem de cancelamento.")
    print("Divisão de entregas, capacidade do fornecedor e prazos devem ser negociados.")
    print("Triagem de datas fixas; não é sequenciamento otimizado.")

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
