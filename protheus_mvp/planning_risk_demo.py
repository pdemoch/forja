"""Synthetic decision comparison, lead-time cohort and weighted risk."""
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline
from dynamic_safety_demo import inputs
from financial import demo_inputs
from safety_economics import evaluate
from supply_uncertainty import lead_times, weighted_risk
from datetime import date,timedelta

def lead_inputs(s):
    end=date.fromisoformat(s["snapshot_date"])-timedelta(days=1)
    return {"company_id":s["company_id"],"as_of":s["snapshot_date"],"profile_hash":s["profile_hash"],
            "source":"Coorte fictícia encerrada","cohort_complete_attested":True,
            "rows":[{"id":str(i),"sku":"MP-RES","supplier":"F001/01",
                     "dispatched":(end-timedelta(days=i+2)).isoformat(),
                     "received":(end-timedelta(days=i)).isoformat(),"promised_days":1} for i in range(10)]}

def stress_inputs(s):
    base={"source":"Hipótese fictícia","confirmed_delay_days":{},"pending_delay_days":{},
          "new_purchase_delay_days":{},"forecast_multiplier":{},"outages":[]}
    return {"company_id":s["company_id"],"as_of":s["snapshot_date"],"source":"Estudo fictício",
            "shocks":[{**base,"id":"normal"},{**base,"id":"atraso","new_purchase_delay_days":{"MP-RES":5}}]}

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"a.sqlite"
        d=run_pipeline(build_strategy("empresa_a",db),db)
        s=d["snapshot"]
        h,p=inputs(s)
        e=evaluate(d,h,[{"id":"p90","policy":p}],demo_inputs("empresa_a"),
                   {"source":"Fictícia","minimum_cash":0,"max_candidates":8,"disposal":{},"supplier_payment_days":{}})
        print("FORJA | POLÍTICAS ECONÔMICAS",e["status"],e["frontier"])
        print("FORJA | PRAZOS",lead_times(s,lead_inputs(s)))
        print("FORJA | RISCO CONDICIONAL",weighted_risk(d,stress_inputs(s),
              {"source":"Pesos fictícios","probabilities":{"normal":"0.8","atraso":"0.2"}})["scenarios"])

if __name__=="__main__":
    main()
