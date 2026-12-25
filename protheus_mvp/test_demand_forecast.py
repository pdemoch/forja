import copy
import tempfile
import unittest
from datetime import date,timedelta
from decimal import Decimal as D
from pathlib import Path
from normalizer import ConfigurationError
from demand_forecast import evaluate,preview_entries,metrics
from demand_forecast_demo import history
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete

class DemandForecastTests(unittest.TestCase):
    def setUp(self):
        self.s={"company_id":"X","snapshot_date":"2027-01-04","horizon_end":"2027-04-03","profile_hash":"fixture","planning_strategy":"MTS",
                "data":{"products":{"PA-A":{"unit":"UN","kind":"finished","planning_enabled":True}}}}
        self.raw=history(self.s)
    def test_seasonal_holdout_and_positive_fva(self):
        x=evaluate(self.s,self.raw)["items"]["PA-A"]
        self.assertEqual(x["selected_method"],"seasonal_7")
        self.assertEqual(x["holdout"]["wmape"],0)
        self.assertGreater(x["fva_wmape_pp"],0)
        self.assertEqual([r["quantity"] for r in x["forecast"]],[D(10+2*i) for i in range(7)])
    def test_holdout_not_used_in_model_selection(self):
        before=evaluate(self.s,self.raw)["items"]["PA-A"]
        raw=copy.deepcopy(self.raw)
        for x in raw["items"]["PA-A"]["history"][-7:]:
            x["quantity"]=1000
        after=evaluate(self.s,raw)["items"]["PA-A"]
        self.assertEqual(before["calibration"],after["calibration"])
        self.assertEqual(before["selected_method"],after["selected_method"])
        self.assertNotEqual(before["holdout"],after["holdout"])
    def test_zero_denominator_and_bias(self):
        x=metrics([D(0),D(0)],[D(0),D(1)])
        self.assertIsNone(x["wmape"]);self.assertIsNone(x["bias"])
        self.assertEqual(x["mae"],D(".5"))
        self.assertEqual(metrics([D(10)],[D(8)])["bias"],D("-.2"))
    def test_missing_day_and_future_rejected(self):
        raw=copy.deepcopy(self.raw);del raw["items"]["PA-A"]["history"][10]
        with self.assertRaises(ConfigurationError):
            evaluate(self.s,raw)
        raw=copy.deepcopy(self.raw);raw["items"]["PA-A"]["history"][-1]["date"]=self.s["snapshot_date"]
        with self.assertRaises(ConfigurationError):
            evaluate(self.s,raw)
    def test_wrong_scope_and_basis(self):
        for k,v in (("company_id","OTHER"),("history_complete_attested",False),("demand_basis","invoiced_sales")):
            with self.subTest(k=k),self.assertRaises(ConfigurationError):
                evaluate(self.s,{**self.raw,k:v})
    def test_units_and_preview_scope(self):
        bad=copy.deepcopy(self.raw);bad["items"]["PA-A"]["unit"]="KG"
        with self.assertRaises(ConfigurationError):
            evaluate(self.s,bad)
        report=evaluate(self.s,self.raw)
        with self.assertRaises(ConfigurationError):
            preview_entries({**self.s,"profile_hash":"other"},report,"teste")
        rows=preview_entries(self.s,report,"teste")
        self.assertEqual(len(rows),7)
        self.assertTrue(all(x["kind"]=="forecast" for x in rows))
    def test_immutable_repeatable(self):
        before=copy.deepcopy((self.s,self.raw))
        self.assertEqual(evaluate(self.s,self.raw),evaluate(self.s,self.raw))
        self.assertEqual(before,(self.s,self.raw))
    def test_pipeline_mts_and_mto_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            for company in ("empresa_a","empresa_b"):
                db=Path(tmp)/(company+".sqlite")
                p=build_strategy(company,db)
                a=run_pipeline(p,db)
                self.assertTrue(complete(a))
                s=a["snapshot"]
                before=db.read_bytes()
                rows=preview_entries(s,evaluate(s,history(s)),"teste")
                b=run_pipeline(p,db,rows)
                self.assertTrue(complete(b))
                self.assertEqual(s["data"]["sales"],b["snapshot"]["data"]["sales"])
                self.assertEqual(before,db.read_bytes())
                if s["planning_strategy"]=="MTO":
                    def effective(x):
                        return sorted((r["sku"],r["due"],r["quantity"],r["orders"]) for r in x["data"]["demand"])
                    self.assertEqual(effective(s),effective(b["snapshot"]))
                else:
                    self.assertNotEqual(s["data"]["forecast"],b["snapshot"]["data"]["forecast"])
if __name__=="__main__":
    unittest.main()
