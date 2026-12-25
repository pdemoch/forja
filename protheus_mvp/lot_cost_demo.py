"""Trace projected lot values across the 36 existing economic alternatives."""
import argparse
import tempfile
from pathlib import Path
from economic_demo import build_demo as economic_demo
from economic_portfolio import evaluate,show
from normalizer import normalize

def build_demo(company,path):
    p,fin,policy,sup,tr=economic_demo(company,path)
    s=normalize(p,path)
    control=s["data"]["lot_control"]
    costs={}
    def row(sku,x):
        # Explicit, synthetic lot-specific costs, not inferred from SKU labels
        # in the engine. These differing rates are fixtures only.
        cost=6 if x["id"].endswith("/LIB") else 8 if sku=="MP-RES" else 18
        costs.setdefault(sku,{})[x["id"]]={"unit":s["data"]["products"][sku]["unit"],"unit_cost":cost,"source":"Valoração fictícia da abertura"}
    for sku,rows in control["opening"].items():
        for x in rows:
            row(sku,x)
    for x in control["exclusions"]:
        row(x["sku"],x)
    policy["lot_costing"]={"source":"Custos fictícios por lote na data-base","opening_lots":costs,
                           "production":{"PA-A":{"unit":"UN","unit_cost":23,"source":"Custo industrial de referência fictício por saída boa"}}}
    return p,fin,policy,sup,tr

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(company+".sqlite")
            p,f,pol,s,t=build_demo(company,db)
            show(evaluate(p,db,f,pol,s,t))
if __name__=="__main__":
    main()
