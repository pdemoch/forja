import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline
from master_preview import preview,sequence_search
from demand_forecast_demo import history

def policy(s):
    return {"company_id":s["company_id"],"as_of":s["snapshot_date"],"profile_hash":s["profile_hash"],
            "source":"Hipótese mestre fictícia","skus":["PA-A","PA-B"]}

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"a.sqlite"
        d=run_pipeline(build_strategy("empresa_a",db),db)
        r=preview(d,policy(d["snapshot"]),history(d["snapshot"]))
        print("FORJA | MESTRE",[(p["sku"],p["quantity"],p["receipt_date"]) for p in r["master_proposals"]])
        a=r["analysis"]
        seq=sequence_search(a["scenario_snapshot"],a["scenario_plan"],d["routes"],d["calendar"],True)
        print("SEQUÊNCIAS",seq["frontier"])

if __name__=="__main__":
    main()
