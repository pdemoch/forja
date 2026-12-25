import argparse
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require
from stress_testing import evaluate,show

def build_demo(company,path):
    p=build_strategy(company,path)
    d=run_pipeline(p,path)
    require(complete(d),"Pipeline bloqueado")
    s=d["snapshot"]
    def case(key,**updates):
        return {"id":key,"source":"Hipótese fictícia","confirmed_delay_days":{},"pending_delay_days":{},"new_purchase_delay_days":{},"forecast_multiplier":{},"outages":[],**updates}
    receipt=s["data"]["confirmed_receipts"][0]["id"]
    pending=s["data"]["pending_purchases"][0]["id"]
    raw={"company_id":company,"as_of":s["snapshot_date"],"source":"Estresse fictício sem probabilidade",
         "shocks":[case("supplier",confirmed_delay_days={receipt:7},pending_delay_days={pending:7},new_purchase_delay_days={"MP-RES":7}),
                   case("demand",forecast_multiplier={"PA-A":"1.5"}),
                   case("machine",outages=[{"resource":"LINHA01","date":"2027-01-12","minutes":int(d["calendar"]["LINHA01","2027-01-12"])}]),
                   case("combined",confirmed_delay_days={receipt:7},pending_delay_days={pending:7},new_purchase_delay_days={"MP-RES":7},forecast_multiplier={"PA-A":"1.5"},
                        outages=[{"resource":"LINHA01","date":"2027-01-12","minutes":int(d["calendar"]["LINHA01","2027-01-12"])}])]}
    return d,raw

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            d,r=build_demo(company,Path(tmp)/(company+".sqlite"))
            show(evaluate(d,r))
if __name__=="__main__":
    main()
