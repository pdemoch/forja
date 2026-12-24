import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

from build_db import build
from normalizer import load_profile,normalize
from planner import plan
from constraints import read_capacity,screen

class ConstraintTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.inputs = {}
        for name in ("empresa_a","empresa_b"):
            db = Path(cls.temp.name)/(name+".sqlite")
            build(name,db)
            profile = load_profile(name)
            snapshot = normalize(profile,db)
            planning = plan(snapshot,profile["planning_schedule"]["day_basis"])
            routes,calendar = read_capacity(profile,db,snapshot)
            cls.inputs[name] = (snapshot,planning,routes,calendar)

    def result(self,conditional=False):
        return screen(*self.inputs["empresa_a"],conditional)

    def order(self,result,sku,start):
        return next(r for r in result["orders"] if r["sku"]==sku and r["start"]==start and r["origin"]=="proposed")

    def test_cross_company_equivalence(self):
        for conditional in (False,True):
            a = self.result(conditional)
            b = screen(*self.inputs["empresa_b"],conditional)
            for key in ("orders","capacity","inventory","purchase_scenario"):
                self.assertEqual(a[key],b[key])

    def test_material_cascade_even_with_conditional_purchases(self):
        r = self.result(True)
        pi = self.order(r,"PI-BASE","2027-01-07")
        self.assertEqual(pi["status"],"blocked")
        self.assertEqual(pi["reasons"],[{"type":"material_shortage","sku":"MP-RES","required":Decimal(300),"available":Decimal(150),"shortage":Decimal(150)}])
        pa = self.order(r,"PA-A","2027-01-08")
        self.assertEqual(pa["status"],"blocked")
        self.assertTrue(any(x["type"]=="material_shortage" and x["sku"]=="PI-BASE" and x["shortage"]==200 for x in pa["reasons"]))
        self.assertEqual(r["inventory"][-1]["commercial_backlog"]["PA-A"],80)
        self.assertEqual(r["inventory"][-1]["commercial_backlog"]["PA-B"],0)

    def test_confirmed_only_vs_conditional(self):
        confirmed,conditional = self.result(),self.result(True)
        self.assertEqual(self.order(confirmed,"PA-B","2027-01-12")["status"],"blocked")
        self.assertEqual(self.order(conditional,"PA-B","2027-01-12")["status"],"passes_fixed_date_screen")
        self.assertEqual(confirmed["inventory"][-1]["commercial_backlog"]["PA-B"],30)
        self.assertEqual(conditional["inventory"][-1]["commercial_backlog"]["PA-B"],0)
        self.assertFalse(any(p["included"] for p in confirmed["purchase_scenario"]))
        self.assertTrue(all(p["included"] for p in conditional["purchase_scenario"]))
        p = next(p for p in conditional["purchase_scenario"] if p["sku"]=="MP-RES" and p["target"]=="2027-01-07")
        self.assertEqual(p["conditional_arrival"],"2027-01-11")

    def test_calendar_overload(self):
        snapshot,planning,routes,calendar = copy.deepcopy(self.inputs["empresa_a"])
        calendar["LINHA01","2027-01-12"] = Decimal(100)
        r = screen(snapshot,planning,routes,calendar,True)
        pa = self.order(r,"PA-B","2027-01-12")
        self.assertEqual(pa["status"],"blocked")
        self.assertIn("capacity_shortage",[x["type"] for x in pa["reasons"]])
        load = next(x for x in r["capacity"] if x["resource"]=="LINHA01" and x["date"]=="2027-01-12")
        self.assertEqual(load["target_minutes"],140)
        self.assertEqual(load["overload_minutes"],40)
        self.assertEqual(load["allocated_minutes"],0)

    def test_missing_calendar_is_not_unlimited(self):
        snapshot,planning,routes,calendar = copy.deepcopy(self.inputs["empresa_a"])
        del calendar["LINHA01","2027-01-12"]
        r = screen(snapshot,planning,routes,calendar,True)
        self.assertIn("missing_calendar",[x["type"] for x in self.order(r,"PA-B","2027-01-12")["reasons"]])

    def test_existing_order_and_commitments_once(self):
        r = self.result(True)
        existing = next(x for x in r["orders"] if x["origin"]=="existing")
        self.assertEqual(existing["status"],"passes_fixed_date_screen")
        self.assertEqual(existing["load_minutes"],70)
        d = next(x for x in r["inventory"] if x["date"]=="2027-01-07")
        self.assertEqual(d["stock"]["PI-BASE"],0)
        self.assertEqual(d["stock"]["MP-EMB"],30)
        self.assertEqual(d["stock"]["MP-RES"],150)
        d = next(x for x in r["inventory"] if x["date"]=="2027-01-08")
        self.assertEqual(d["stock"]["PA-A"],40)

    def test_capacity_and_stock_never_negative(self):
        for conditional in (False,True):
            r = self.result(conditional)
            self.assertTrue(all(x["allocated_minutes"]<=x["available_minutes"] for x in r["capacity"]))
            self.assertTrue(all(q>=0 for day in r["inventory"] for q in day["stock"].values()))

if __name__=="__main__":
    unittest.main()
