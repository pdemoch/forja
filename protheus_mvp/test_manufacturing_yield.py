import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from normalizer import normalize,ConfigurationError
from planner import plan
from manufacturing_yield import details
from pipeline import run_pipeline,complete
from constraints import screen
from reschedule import recover,passed,no_worse
from yield_demo import build_yield_demo

class ManufacturingYieldTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.path=cls.root/"b.sqlite"
        cls.p=build_yield_demo("empresa_b",cls.path)
        cls.d=run_pipeline(cls.p,cls.path)
    def test_formula_and_no_credit_for_rounding(self):
        p={"yield_policy":{"rate":D(".8"),"process_multiple":D(5),"source":"teste","unit":"UN"}}
        r=details(p,D(11))
        self.assertEqual(r["process_quantity"],15)
        self.assertEqual(r["expected_scrap_quantity"],3)
        self.assertEqual(r["uncredited_good_quantity"],1)
        self.assertEqual(details({},D(11)),{})
    def test_mrp_uses_gross_bom(self):
        self.assertTrue(complete(self.d))
        a=self.d["analysis"]["original_plan"]
        x=next(x for x in a["proposals"] if x["sku"]=="PA-A" and x["kind"]=="manufacture")
        q=sum((ev["quantity"] for d in a["inventory"]["PI-BASE"]["days"] for ev in d["demand_sources"] if ev["origin"]=="proposed_parent" and ev["ref"]==x["id"]),D(0))
        self.assertEqual(q,2*x["process_quantity"])
        self.assertGreater(x["process_quantity"],x["quantity"])
    def test_capacity_uses_gross_output_is_good(self):
        a=self.d["analysis"]["original_plan"]
        for s in self.d["analysis"]["screens"].values():
            for x in s["orders"]:
                if "process_quantity" in x:
                    self.assertGreaterEqual(x["process_quantity"],x["quantity"])
                    if x["status"]=="passes_fixed_date_screen":
                        self.assertGreater(x["load_minutes"],0)
                        route=self.d["routes"][x["sku"]]
                        if "operations" not in route:
                            self.assertEqual(x["load_minutes"],route["setup_minutes"]+route["minutes_per_unit"]*x["process_quantity"])
        self.assertTrue(any("process_quantity" in x for x in a["proposals"]))
    def test_existing_commitments_preserved(self):
        p=copy.deepcopy(self.p)
        del p["production_yield"]
        old=normalize(p,self.path)
        new=self.d["snapshot"]
        for key in ("production","commitments","planned_production"):
            self.assertEqual(old["data"].get(key),new["data"].get(key))
    def test_invalid_rate_or_basis(self):
        for field,val in (("yield_rate",0),("yield_rate","1.1"),("unit","KG"),("bom_basis","net_good"),("existing_capacity_basis","unknown")):
            p=copy.deepcopy(self.p)
            p["production_yield"]["items"]["PI-BASE"][field]=val
            with self.subTest(field=field),self.assertRaises(ConfigurationError):
                normalize(p,self.path)
    def test_recovery_replays_and_does_not_worsen(self):
        d=self.d
        r=recover(d["snapshot"],d["analysis"]["original_plan"],d["routes"],d["calendar"],True,max_trials=30)
        self.assertTrue(passed(r["fixed_screen"])<=passed(r["recovered_screen"]))
        self.assertTrue(no_worse(r["fixed_screen"],r["recovered_screen"]))
    def test_mts_master_explosion_gross(self):
        path=self.root/"a.sqlite"
        p=build_yield_demo("empresa_a",path)
        d=run_pipeline(p,path)
        self.assertTrue(complete(d))
        a=d["analysis"]["original_plan"]
        op=next(x for x in d["snapshot"]["data"]["planned_production"] if x["sku"]=="PA-A")
        q=sum((ev["quantity"] for day in a["inventory"]["PI-BASE"]["days"] for ev in day["demand_sources"] if ev["origin"]=="planned_parent" and ev["ref"]==op["id"]),D(0))
        expected=details(d["snapshot"]["data"]["products"]["PA-A"],op["quantity"])["process_quantity"]
        self.assertEqual(q,2*expected)
    def test_legacy_and_reproducibility(self):
        p=copy.deepcopy(self.p)
        del p["production_yield"]
        old=normalize(p,self.path)
        self.assertTrue(all("process_quantity" not in x for x in plan(old,"weekdays")["proposals"]))
        s=copy.deepcopy(self.d["snapshot"])
        self.assertEqual(plan(s,"weekdays"),self.d["analysis"]["original_plan"])
        self.assertEqual(s,self.d["snapshot"])

if __name__=="__main__":
    unittest.main()
