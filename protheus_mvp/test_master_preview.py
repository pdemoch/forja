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
        cls.d=run_pipeline(build_strategy("empresa_a",cls.db),cls.db)
        assert complete(cls.d)

    def test_default_preserves_master_ownership(self):
        self.assertFalse(any(p.get("master_preview") for p in self.d["analysis"]["original_plan"]["proposals"]))
        self.assertFalse(any(p["sku"] in ("PA-A","PA-B") and p["kind"]=="manufacture" for p in self.d["analysis"]["original_plan"]["proposals"]))

    def test_opt_in_and_source_immutable(self):
        d=copy.deepcopy(self.d);before=copy.deepcopy(d);raw=self.db.read_bytes()
        r=preview(d,policy(d["snapshot"]))
        self.assertEqual(d,before);self.assertEqual(self.db.read_bytes(),raw)
        self.assertTrue(r["master_proposals"])
        self.assertNotEqual(r["simulation_hash"],d["snapshot"]["profile_hash"])
        self.assertEqual(r["simulation_hash"],r["analysis"]["original_plan"]["profile_hash"])
        self.assertTrue(r["snapshot"]["simulation_only"])
        self.assertTrue(all(p["kind"]=="manufacture" and p["quantity"]>0 for p in r["master_proposals"]))
        for key in ("sales","production","planned_production","confirmed_receipts","stock","bom"):
            self.assertEqual(r["snapshot"]["data"][key],d["snapshot"]["data"][key])
        self.assertEqual(len(r["analysis"]["screens"]),4)

    def test_selected_skus_only(self):
        p=policy(self.d["snapshot"]);p["skus"]=["PA-A"]
        r=preview(self.d,p)
        self.assertTrue(all(x["sku"]=="PA-A" for x in r["master_proposals"]))

    def test_scope_rejected(self):
        s=self.d["snapshot"]
        for p in ({**policy(s),"company_id":"bad"},{**policy(s),"skus":["MP-RES"]},{**policy(s),"skus":["PA-A","PA-A"]}):
            with self.subTest(p=p),self.assertRaises(ConfigurationError): scope(s,p)
        with self.assertRaises(ConfigurationError): scope({**s,"planning_strategy":"MTO"},policy(s))

    def test_forecast_optional_preserves_firm(self):
        s=self.d["snapshot"];r=preview(self.d,policy(s),history(s))
        self.assertEqual(r["snapshot"]["data"]["sales"],s["data"]["sales"])
        self.assertNotEqual(r["snapshot"]["data"]["forecast"],s["data"]["forecast"])

    def test_sequence_search_fixed_and_capacity(self):
        r=preview(self.d,policy(self.d["snapshot"]));a=r["analysis"]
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
