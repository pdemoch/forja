"""Projected manufacturing cost with explicit synthetic order prices."""
import argparse
import tempfile
from pathlib import Path
from lot_cost_demo import build_demo as lot_demo
from normalizer import normalize
from economic_portfolio import evaluate,show

def build_demo(company,path):
    p,fin,pol,sup,tr=lot_demo(company,path)
    p["commercial_service"]={"source":"Política fictícia por item","default":{"priority":100,"mandatory":False,"max_late_days":0,"min_remaining_days":0},"orders":{}}
    s=normalize(p,path)
    pol["manufacturing_costing"]={"source":"Custeio industrial fictício, BRL/UM base",
        "conversion":{sku:{"unit":x["unit"],"per_started_unit":2,"fixed_per_op":15,"source":"Conversão restante fictícia"} for sku,x in s["data"]["products"].items() if x["kind"] in ("finished","intermediate")},
        "opening_wip":{"existing/"+x["id"]:{"amount":50,"source":"WIP de abertura fictício"} for x in s["data"]["production"]},
        "order_prices":{x["id"]:{"unit":s["data"]["products"][x["sku"]]["unit"],"net_price":fin["items"][x["sku"]]["sale_net_price"],"source":"Preço líquido fictício por item"} for x in s["data"]["sales"]}}
    return p,fin,pol,sup,tr

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(company+".sqlite")
            p,f,pol,s,t=build_demo(company,db)
            r=evaluate(p,db,f,pol,s,t)
            show(r)
            for candidate in r["candidates"]:
                if candidate["status"]=="calculated" and candidate["id"] in r["frontier"]:
                    print("MARGEM POR ITEM",candidate["id"])
                    for x in candidate["metrics"]["manufacturing_costing"]["sales"]:
                        if x["kind"]=="firm_sales":
                            print(x["order_id"],x["date"],x["quantity"],"receita",x["revenue"],"custo",x["cost"],"margem",x["gross_margin"])
if __name__=="__main__":
    main()
