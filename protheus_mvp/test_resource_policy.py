import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from resource_demo import build_demo
from pipeline import run_pipeline,complete
from normalizer import normalize,ConfigurationError
from resource_policy import prepare,transition
from constraints import screen

class ResourcePolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.db=cls.root/"a.sqlite"
        cls.p=build_demo("empresa_a",cls.db)
        cls.d=run_pipeline(cls.p,cls.db)
    def test_integrated_both(self):
        self.assertTrue(complete(self.d))
        b=self.root/"b.sqlite"
        self.assertTrue(complete(run_pipeline(build_demo("empresa_b",b),b)))
        for s in self.d["analysis"]["screens"].values():
            row=next(x for x in s["capacity"] if x["resource"]=="LINHA01" and x["date"]=="2027-01-12")
            self.assertEqual(row["gross_minutes"]-row["available_minutes"],60)
            self.assertLessEqual(row["allocated_minutes"],row["available_minutes"])
    def test_transition_order_and_daily_reset(self):
        d=self.d
        _,_,setup=prepare(d["snapshot"]["data"],d["routes"],d["calendar"],None)
        last={}
        v,a=transition(setup,last,"LINHA01","2027-01-04","PA-A")
        self.assertEqual(v,30)
        last["LINHA01","2027-01-04"]=a["to"]
        self.assertEqual(transition(setup,last,"LINHA01","2027-01-04","PA-A")[0],0)
        self.assertEqual(transition(setup,last,"LINHA01","2027-01-04","PA-B")[0],45)
        self.assertEqual(transition(setup,last,"LINHA01","2027-01-05","PA-B")[0],30)
    def test_no_double_subtraction(self):
        d=self.d
        cal=copy.deepcopy(d["calendar"])
        s=d["snapshot"]
        args=(s,d["analysis"]["original_plan"],d["routes"],d["calendar"],True)
        self.assertEqual(screen(*args),screen(*args))
        self.assertEqual(cal,d["calendar"])
    def test_excess_outage_blocks_capacity(self):
        p=copy.deepcopy(self.p)
        p["resource_policy"]["maintenance"][0]["minutes"]=1440
        d=run_pipeline(p,self.db)
        self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
    def test_missing_transition_rejected(self):
        p=copy.deepcopy(self.p)
        p["resource_policy"]["sequence_setup"]["LINHA01"]["transitions"].pop()
        with self.assertRaises(ConfigurationError):
            normalize(p,self.db)
    def test_duplicate_maintenance_rejected(self):
        p=copy.deepcopy(self.p)
        p["resource_policy"]["maintenance"]*=2
        with self.assertRaises(ConfigurationError):
            normalize(p,self.db)
    def test_hourly_mixed_rejected(self):
        d=self.d
        with self.assertRaises(ConfigurationError):
            screen(d["snapshot"],d["analysis"]["original_plan"],d["routes"],d["calendar"],True,shift_windows=[])
    def test_actual_setup_only_on_passed(self):
        rows=[x for s in self.d["analysis"]["screens"].values() for x in s["orders"] if "sequence_setup" in x]
        self.assertTrue(rows)
        self.assertTrue(all(x["status"]=="passes_fixed_date_screen" and x["load_minutes"]>=x["sequence_setup"]["additional_minutes"] for x in rows))
if __name__=="__main__":
    unittest.main()
