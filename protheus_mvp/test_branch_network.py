import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from branch_demo import build_demo
from branch_network import clean,alter,evaluate,nonincrease
from normalizer import ConfigurationError

class BranchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.a,cls.b,cls.raw=build_demo(Path(t.name))
        cls.r=evaluate(cls.a,cls.b,cls.raw)
    def test_independent_branches_and_conservation(self):
        _,_,_,cases=clean(self.a,self.b,self.raw)
        a,b=alter(self.a["snapshot"],self.b["snapshot"],cases[1][1])
        self.assertEqual(a["data"]["stock"]["MP-RES"]["physical"],self.a["snapshot"]["data"]["stock"]["MP-RES"]["physical"]-100)
        self.assertEqual(b["data"]["stock"],self.b["snapshot"]["data"]["stock"])
        self.assertEqual(b["data"]["transfer_receipts"][0]["quantity"],100)
    def test_arrival_after_dispatch(self):
        c=self.r["candidates"][1]
        for name in ("new_purchases_only","negotiation_and_residual_new"):
            s=c["analyses"][1]["screens"][name]
            e=next(x for x in s["lot_events"]["MP-RES"] if x["origin"]=="transfer_receipts" and x["type"]=="receipt")
            self.assertEqual(e["date"],"2027-01-05")
            self.assertEqual(e["expiry"],"2027-04-30")
    def test_eligibility_preserves_origin(self):
        for c in self.r["candidates"]:
            for name,m in c["screens"].items():
                if m["eligible"]:
                    self.assertFalse(m["reasons"])
                    baseline=self.r["candidates"][0]["screens"][name]["branches"]["filial_origem"]
                    self.assertTrue(nonincrease(baseline["new_target_qty"],m["branches"]["filial_origem"]["new_target_qty"]))
    def test_owner_and_release_guard(self):
        for field,value in (("same_owner_attested",False),("origin","other")):
            r=copy.deepcopy(self.raw);r[field]=value
            with self.assertRaises(ConfigurationError):
                clean(self.a,self.b,r)
        r=copy.deepcopy(self.raw);r["alternatives"][0]["moves"][0]["quantity"]=2001
        with self.assertRaises(ConfigurationError):
            clean(self.a,self.b,r)
    def test_no_source_mutation(self):
        before=copy.deepcopy((self.a,self.b))
        self.assertEqual(evaluate(self.a,self.b,self.raw),self.r)
        self.assertEqual((self.a,self.b),before)
if __name__=="__main__":
    unittest.main()
