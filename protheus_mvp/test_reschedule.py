import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

from build_db import build
from normalizer import normalize,load_profile
from planner import plan
from constraints import read_capacity
from reschedule import recover,evaluate,passed,no_worse

class RescheduleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.inputs={}
        for name in ("empresa_a","empresa_b"):
            db=Path(cls.temp.name)/(name+".sqlite")
            build(name,db)
            p=load_profile(name)
            s=normalize(p,db)
            cls.inputs[name]=(s,"weekdays",*read_capacity(p,db,s))

    def test_recovery_after_late_resin(self):
        r=evaluate(*self.inputs["empresa_a"])["new_purchases_only"]
        self.assertEqual({m["sku"]:(m["new_start"],m["new_finish"]) for m in r["moves"]},
                         {"PI-BASE":("2027-01-11","2027-01-12"),"PA-A":("2027-01-12","2027-01-13")})
        self.assertEqual(r["before"]["PA-A"]["end_backlog"],80)
        self.assertEqual(r["after"]["PA-A"]["end_backlog"],0)
        self.assertEqual(r["after"]["PA-A"]["backlog_quantity_days"],160)
        self.assertEqual(r["after"]["PA-B"]["backlog_quantity_days"],0)
        self.assertEqual(r["unresolved"],[])

    def test_confirmed_and_negotiated_scenarios(self):
        r=evaluate(*self.inputs["empresa_a"])
        self.assertEqual(r["confirmed_only"]["moves"],[])
        self.assertEqual(r["confirmed_only"]["after"]["PA-A"]["end_backlog"],80)
        self.assertEqual(r["negotiation_and_residual_new"]["moves"],[])
        self.assertEqual(r["negotiation_and_residual_new"]["after"]["PA-A"]["backlog_quantity_days"],0)

    def test_capacity_conflict_preserves_passing_order(self):
        s,b,routes,calendar=copy.deepcopy(self.inputs["empresa_a"])
        calendar["LINHA01","2027-01-12"]=Decimal(240)
        r=recover(s,plan(s,b),routes,calendar,True)
        pa=next(m for m in r["moves"] if m["sku"]=="PA-A")
        self.assertEqual(pa["new_start"],"2027-01-13")
        self.assertEqual(pa["new_finish"],"2027-01-14")
        self.assertEqual(r["after"]["PA-A"]["backlog_quantity_days"],240)
        self.assertEqual(r["after"]["PA-B"]["backlog_quantity_days"],0)

    def test_changed_bom_blocks_move(self):
        s,b,routes,calendar=copy.deepcopy(self.inputs["empresa_a"])
        for link in s["data"]["bom"]:
            if link["parent"]=="PI-BASE":
                link["valid_to"]="2027-01-10"
                new={**link,"valid_from":"2027-01-11","valid_to":"2027-02-02","quantity":Decimal(2)}
                break
        s["data"]["bom"].append(new)
        r=recover(s,plan(s,b),routes,calendar,True)
        self.assertFalse(any(m["sku"]=="PI-BASE" and m["quantity"]==200 for m in r["moves"]))

    def test_invariants_and_input_immutability(self):
        args=self.inputs["empresa_a"]
        old=copy.deepcopy(args)
        for r in evaluate(*args).values():
            a,z=r["fixed_screen"],r["recovered_screen"]
            self.assertTrue(passed(a)<=passed(z))
            self.assertTrue(no_worse(a,z))
            self.assertEqual([x for x in a["orders"] if x["origin"]=="existing"],
                             [x for x in z["orders"] if x["origin"]=="existing"])
            self.assertTrue(all(x["allocated_minutes"]<=x["available_minutes"] for x in z["capacity"]))
            self.assertTrue(all(q>=0 for d in z["inventory"] for q in d["stock"].values()))
        self.assertEqual(args,old)

    def test_cross_company(self):
        a=evaluate(*self.inputs["empresa_a"])
        b=evaluate(*self.inputs["empresa_b"])
        for name in a:
            for key in ("moves","before","after","unresolved"):
                self.assertEqual(a[name][key],b[name][key])

if __name__=="__main__":
    unittest.main()
