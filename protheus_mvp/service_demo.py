"""Synthetic commercial priority and mandatory service demonstration."""
import argparse
import tempfile
from pathlib import Path
from industrial_integrated import build_industrial,PROFILES
from pipeline import run_pipeline,complete
from supplier_portfolio import evaluate,show
from normalizer import require

def build_service_demo(name,path):
    p,terms=build_industrial(name,path)
    p["commercial_service"]={"source":"Contratos fictícios: prioridade por item e prazo máximo em dias corridos",
        "default":{"priority":100,"mandatory":False,"max_late_days":0,"min_remaining_days":0},
        "orders":{"PV0501/01":{"priority":0,"mandatory":True,"max_late_days":0,"min_remaining_days":10}}}
    return p,terms

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=tuple(PROFILES)+("all",))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for name in PROFILES if args.company=="all" else (args.company,):
            db=Path(tmp)/(name+".sqlite")
            p,terms=build_service_demo(name,db)
            d=run_pipeline(p,db)
            require(complete(d),"Pipeline bloqueado: "+str(d["stages"]))
            print("\nFORJA | COMPROMISSOS COMERCIAIS |",p["company_name"])
            for key,screen in d["analysis"]["screens"].items():
                s=screen["commercial_service"]
                print(key,"| elegível comercial:",s["eligible"],"| violações:",s["mandatory_violations"])
                for x in s["orders"]:
                    if x["mandatory"]:
                        print(" ",x["order_id"],x["sku"],"| prazo:",x["deadline"],"| solicitado:",x["quantity"],"| servido até prazo:",x["on_time"],"| saldo:",x["remaining"],"| validade residual:",x["min_remaining_days"])
            show(evaluate(p,db,terms))
if __name__=="__main__":
    main()
