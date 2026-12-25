"""Synthetic maintenance + incremental changeover on both original profiles."""
import argparse
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require

def build_demo(company,path):
    p=build_strategy(company,path)
    p["resource_policy"]={"source":"Premissas fictícias; calendário bruto antes de paradas",
        "maintenance":[{"id":"M01","resource":"LINHA01","date":"2027-01-12","minutes":60,"kind":"preventive","source":"Plano fictício"}],
        "sequence_setup":{"LINHA01":{"opening_group":"CLEAN","groups_by_sku":{"PA-A":"A","PA-B":"B"},
            "transitions":[{"from":a,"to":b,"minutes":0 if a==b else 30 if a=="CLEAN" else 45} for a in ("CLEAN","A","B") for b in ("A","B")],"source":"Matriz fictícia adicional ao setup base"}}}
    return p

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for name in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(name+".sqlite")
            p=build_demo(name,db)
            d=run_pipeline(p,db)
            require(complete(d),"Pipeline bloqueado: "+str(d["stages"]))
            print("FORJA | MANUTENÇÃO E SETUP |",name)
            for key,s in d["analysis"]["screens"].items():
                print(key,"bloqueadas",sum(x["status"]=="blocked" for x in s["orders"]))
                for x in s["capacity"]:
                    if x["maintenance_minutes"]:
                        print(" PARADA",x)
                for x in s["orders"]:
                    if "sequence_setup" in x:
                        print(" SETUP",x["id"],x["sku"],x["start"],x["sequence_setup"])
if __name__=="__main__":
    main()
