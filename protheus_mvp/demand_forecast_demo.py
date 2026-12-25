"""Synthetic daily demand and a non-persisted local MRP replay."""
import argparse
import tempfile
from datetime import date,timedelta
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require
from demand_forecast import evaluate,preview_entries

def history(snapshot):
    cutoff=date.fromisoformat(snapshot["snapshot_date"])
    rows=[{"date":(cutoff-timedelta(days=i)).isoformat(),"quantity":10+2*(cutoff-timedelta(days=i)).weekday()} for i in range(84,0,-1)]
    return {"company_id":snapshot["company_id"],"as_of":snapshot["snapshot_date"],"source":"Demanda irrestrita fictícia",
            "history_complete_attested":True,"demand_basis":"unconstrained_demand","horizon_days":7,"calibration_windows":4,
            "items":{"PA-A":{"unit":snapshot["data"]["products"]["PA-A"]["unit"],"history":rows,"source":"Série fictícia semanal"}}}

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(company+".sqlite")
            profile=build_strategy(company,db)
            before=run_pipeline(profile,db)
            require(complete(before),"Pipeline original bloqueado")
            snap=before["snapshot"]
            r=evaluate(snap,history(snap))
            entries=preview_entries(snap,r,"Prévia fictícia de previsão estatística")
            after=run_pipeline(profile,db,entries)
            require(complete(after),"Prévia bloqueada")
            require(snap["data"]["sales"]==after["snapshot"]["data"]["sales"],"Carteira firme alterada")
            if snap["planning_strategy"]=="MTO":
                def effective(s):
                    return sorted((r["sku"],r["due"],r["quantity"],r["orders"]) for r in s["data"]["demand"])
                require(effective(snap)==effective(after["snapshot"]),"Previsão MTO alterou demanda efetiva")
            print("FORJA | PREVISÃO ESTATÍSTICA |",company,snap["planning_strategy"])
            for sku,item in r["items"].items():
                print(sku,item["selected_method"],"holdout",item["holdout"],"FVA pp",item["fva_wmape_pp"],"proposta",item["forecast"])
            print("Prévia MRP",len(before["analysis"]["original_plan"]["proposals"]),"=>",len(after["analysis"]["original_plan"]["proposals"]),"propostas; sem persistência")
if __name__=="__main__":
    main()
