import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from master_preview import preview,sequence_search,scope
from master_preview_demo import policy
from demand_forecast_demo import history
from normalizer import ConfigurationError
from planner import plan
from reschedule import passed,no_worse

class MasterPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory();cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        profile=build_strategy("empresa_a",cls.db)
        cls.d=run_pipeline(profile,cls.db)
        assert complete(cls.d)
        # The ordinary fixture is fully covered by its master schedule.
        # Add explicit, independent future requirements WITHOUT removing
        # existing OPs or changing the SQLite source.
        cls.gap_day="2027-03-23"
        entries=[{"kind":"forecast","item":sku,"day":cls.gap_day,
                  "value":Decimal(1000),"reason":"Teste: aumento explícito de demanda"}
                 for sku in ("PA-A","PA-B")]
        cls.gap=run_pipeline(profile,cls.db,entries)
        assert complete(cls.gap)

    def test_default_preserves_master_ownership(self):
        self.assertFalse(any(p.get("master_preview") for p in self.d["analysis"]["original_plan"]["proposals"]))
        self.assertFalse(any(p["sku"] in ("PA-A","PA-B") and p["kind"]=="manufacture" for p in self.d["analysis"]["original_plan"]["proposals"]))

    def test_no_gap_never_creates_unnecessary_finished_op(self):
        r=preview(self.d,policy(self.d["snapshot"]))
        self.assertEqual(r["master_proposals"],[])
        self.assertEqual(r["analysis"]["original_plan"]["proposals"],
                         self.d["analysis"]["original_plan"]["proposals"])

    def test_opt_in_and_source_immutable(self):
        d=copy.deepcopy(self.gap);before=copy.deepcopy(d);raw=self.db.read_bytes()
        base=d["analysis"]["original_plan"]
        self.assertFalse(any(p["kind"]=="manufacture" and p["sku"] in ("PA-A","PA-B") for p in base["proposals"]))
        for sku in ("PA-A","PA-B"):
            self.assertTrue(any(x["type"]=="mts_master_schedule_gap" and x["sku"]==sku for x in base["alerts"]))
        r=preview(d,policy(d["snapshot"]))
        self.assertEqual(d,before);self.assertEqual(self.db.read_bytes(),raw)
        self.assertEqual({x["sku"] for x in r["master_proposals"]},{"PA-A","PA-B"})
        for sku in ("PA-A","PA-B"):
            # Reconcile the independent net requirement with the original
            # no-new-MPS exposure, after the existing schedule is counted.
            inv=base["inventory"][sku]
            day=next(x for x in inv["days"] if x["date"]==self.gap_day)
            expected=inv["safety_stock"]-day["exposure"]
            self.assertGreater(expected,0)
            rows=[x for x in r["master_proposals"] if x["sku"]==sku]
            first=min(rows,key=lambda x:x["need_date"])
            self.assertEqual(first["need_date"],self.gap_day)
            self.assertEqual(first["net_requirement"],expected)
            self.assertGreaterEqual(first["quantity"],expected)
        self.assertNotEqual(r["simulation_hash"],d["snapshot"]["profile_hash"])
        self.assertEqual(r["simulation_hash"],r["analysis"]["original_plan"]["profile_hash"])
        self.assertTrue(r["snapshot"]["simulation_only"])
        self.assertTrue(all(p["kind"]=="manufacture" and p["quantity"]>0 for p in r["master_proposals"]))
        for key in ("sales","production","planned_production","confirmed_receipts","stock","bom"):
            self.assertEqual(r["snapshot"]["data"][key],d["snapshot"]["data"][key])
        self.assertEqual(len(r["analysis"]["screens"]),4)

    def test_selected_skus_only(self):
        p=policy(self.gap["snapshot"]);p["skus"]=["PA-A"]
        r=preview(self.gap,p)
        self.assertTrue(r["master_proposals"])
        self.assertTrue(all(x["sku"]=="PA-A" for x in r["master_proposals"]))
        self.assertTrue(any(x["type"]=="mts_master_schedule_gap" and x["sku"]=="PA-B"
                            for x in r["analysis"]["original_plan"]["alerts"]))

    def test_scope_rejected(self):
        s=self.d["snapshot"]
        for p in ({**policy(s),"company_id":"bad"},{**policy(s),"skus":["MP-RES"]},{**policy(s),"skus":["PA-A","PA-A"]}):
            with self.subTest(p=p),self.assertRaises(ConfigurationError): scope(s,p)
        with self.assertRaises(ConfigurationError): scope({**s,"planning_strategy":"MTO"},policy(s))

    def test_forecast_optional_preserves_firm(self):
        s=self.d["snapshot"];r=preview(self.d,policy(s),history(s))
        self.assertEqual(r["snapshot"]["data"]["sales"],s["data"]["sales"])
        self.assertNotEqual(r["snapshot"]["data"]["forecast"],s["data"]["forecast"])
        self.assertTrue(r["master_proposals"])

    def test_sequence_search_fixed_and_capacity(self):
        r=preview(self.gap,policy(self.gap["snapshot"]));a=r["analysis"]
        self.assertTrue(r["master_proposals"])
        s=a["scenario_snapshot"];p=a["scenario_plan"];before=copy.deepcopy((s,p))
        seq=sequence_search(s,p,self.d["routes"],self.d["calendar"],True)
        self.assertEqual(seq["cases"][0]["screen"],a["screens"]["negotiation_and_residual_new"])
        self.assertEqual(len(seq["cases"]),3)
        base=seq["cases"][0]["screen"]
        for c in seq["cases"]:
            self.assertTrue(all(x["allocated_minutes"]<=x["available_minutes"] for x in c["screen"]["capacity"]))
            self.assertEqual([(x["id"],x["start"],x["finish"],x["quantity"]) for x in c["screen"]["orders"]],
                             [(x["id"],x["start"],x["finish"],x["quantity"]) for x in base["orders"]])
            if c["eligible"]:
                self.assertTrue(no_worse(base,c["screen"]))
                self.assertTrue({x["id"] for x in base["orders"] if x["origin"]!="proposed" and x["id"] in passed(base)}<=passed(c["screen"]))
        self.assertEqual(before,(s,p))

if __name__=="__main__":
    unittest.main()
