import copy
import tempfile
import unittest
from pathlib import Path

from build_db import build
from normalizer import load_profile,normalize,ConfigurationError
from constraints import read_capacity
from supply_scenarios import reuse_pending,evaluate

class SupplyScenarioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.inputs={}
        for name in ("empresa_a","empresa_b"):
            path=Path(cls.temp.name)/(name+".sqlite")
            build(name,path)
            cfg=load_profile(name)
            s=normalize(cfg,path)
            cls.inputs[name]=(s,"weekdays",*read_capacity(cfg,path,s))

    def test_partial_allocations_and_conservation(self):
        s,b,*_=self.inputs["empresa_a"]
        original=copy.deepcopy(s)
        r=reuse_pending(s,b)
        self.assertEqual(s,original)
        self.assertEqual([(x["quantity"],x["due"]) for x in r["allocations"]],[(200,"2027-01-07"),(100,"2027-01-11")])
        self.assertEqual(r["pending_balances"][0]["unallocated"],200)
        self.assertTrue(all(not a["confirmed"] for a in r["allocations"]))
        self.assertEqual(r["scenario_snapshot"]["data"]["confirmed_receipts"],s["data"]["confirmed_receipts"])

    def test_new_purchase_recalculation(self):
        r=evaluate(*self.inputs["empresa_a"])
        rows={a["sku"]:(a["original"],a["remaining"]) for a in r["new_purchase_comparison"]}
        self.assertEqual(rows,{"MP-RES":(300,0),"MP-EMB":(150,150)})
        inv=r["scenario_plan"]["inventory"]["MP-RES"]["days"]
        self.assertEqual(sum(d["confirmed_receipts"] for d in inv),50)
        self.assertEqual(sum(d["conditional_receipts"] for d in inv),300)
        self.assertEqual(inv[-1]["exposure"],90)

    def test_commercial_impact(self):
        r=evaluate(*self.inputs["empresa_a"])
        screens=r["screens"]
        self.assertEqual(screens["confirmed_only"]["inventory"][-1]["commercial_backlog"]["PA-A"],80)
        self.assertEqual(screens["new_purchases_only"]["inventory"][-1]["commercial_backlog"]["PA-A"],80)
        self.assertEqual(screens["negotiation_only"]["inventory"][-1]["commercial_backlog"]["PA-A"],80)
        final=screens["negotiation_and_residual_new"]
        self.assertTrue(all(o["status"]=="passes_fixed_date_screen" for o in final["orders"]))
        self.assertTrue(all(q==0 for q in final["inventory"][-1]["commercial_backlog"].values()))
        self.assertEqual(final["scenario"],"conditional_existing_and_new")

    def test_limited_balance_never_overallocated(self):
        s,b,*_=copy.deepcopy(self.inputs["empresa_a"])
        s["data"]["pending_purchases"][0]["quantity"]=75
        r=reuse_pending(s,b)
        self.assertEqual(sum(a["quantity"] for a in r["allocations"]),75)
        self.assertEqual(r["pending_balances"][0]["unallocated"],0)
        self.assertTrue(any(p["sku"]=="MP-RES" for p in r["scenario_plan"]["proposals"]))

    def test_no_pending_or_overdue(self):
        s,b,*_=copy.deepcopy(self.inputs["empresa_a"])
        s["data"]["pending_purchases"][0]["due"]="2027-01-03"
        r=reuse_pending(s,b)
        self.assertEqual(r["allocations"],[])
        self.assertEqual(r["original_plan"],r["scenario_plan"])

    def test_cannot_reallocate_scenario(self):
        s,b,*_=self.inputs["empresa_a"]
        with self.assertRaises(ConfigurationError):
            reuse_pending(reuse_pending(s,b)["scenario_snapshot"],b)

    def test_cross_company(self):
        a=evaluate(*self.inputs["empresa_a"])
        b=evaluate(*self.inputs["empresa_b"])
        for k in ("allocations","pending_balances","new_purchase_comparison"):
            self.assertEqual(a[k],b[k])
        for name in a["screens"]:
            self.assertEqual(a["screens"][name]["inventory"],b["screens"][name]["inventory"])
            self.assertEqual(a["screens"][name]["orders"],b["screens"][name]["orders"])

if __name__=="__main__":
    unittest.main()
