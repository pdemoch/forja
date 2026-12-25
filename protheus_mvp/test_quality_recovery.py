import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from quality_recovery_demo import build_demo
from quality_recovery import evaluate,clean,alter
from normalizer import ConfigurationError
from financial import scenario_metrics

class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.d,cls.raw=build_demo("empresa_a",cls.root/"a.sqlite")
        cls.r=evaluate(cls.d,cls.raw)
    def test_both_and_balance(self):
        b,raw=build_demo("empresa_b",self.root/"b.sqlite")
        for r in (self.r,evaluate(b,raw)):
            x=r["candidates"][1]["actions"][0]
            self.assertEqual(x["input_quantity"],x["quantity"]+x["scrap"])
            self.assertEqual(x["quantity"],30)
            self.assertEqual(x["scrap"],10)
    def test_release_date_expiry_and_capacity(self):
        sc=self.r["candidates"][1]["screens"]["new_purchases_only"]["screen"]
        e=next(x for x in sc["lot_events"]["MP-RES"] if x["origin"]=="recovery_receipts" and x["type"]=="receipt")
        self.assertEqual((e["date"],e["expiry"],e["quantity"]),("2027-01-05","2027-02-01",D(30)))
        cap=next(x for x in sc["capacity"] if x["resource"]=="MISTURA01" and x["date"]=="2027-01-04")
        self.assertEqual(cap["available_minutes"],self.d["calendar"]["MISTURA01","2027-01-04"]-30)
    def test_zero_recovery_never_receives(self):
        sc=self.r["candidates"][2]["screens"]["new_purchases_only"]["screen"]
        self.assertFalse(sc["recovery_receipts"])
        self.assertTrue(sc["recovery_actions"])
    def test_cost_proxy_and_finance_guard(self):
        m=self.r["candidates"][1]["screens"]["new_purchases_only"]
        self.assertEqual(m["recovery_cost"],100)
        self.assertEqual(m["new_purchase_plus_recovery"],m["new_included_cost"]+100)
        with self.assertRaises(ConfigurationError):
            scenario_metrics(m["screen"],[],{})
    def test_invalid_recovery_and_capacity(self):
        for k,v in (("recovered_quantity",41),("input_quantity",41),("minutes",1441),("release_days",90),("no_additional_materials_attested",False)):
            raw=copy.deepcopy(self.raw)
            raw["alternatives"][0]["actions"][0][k]=v
            with self.subTest(k=k),self.assertRaises(ConfigurationError):
                clean(self.d,raw)
    def test_no_mutation_and_quarantine_removed_once(self):
        old=copy.deepcopy(self.d)
        _,_,cases=clean(self.d,self.raw)
        s,cal=alter(self.d["snapshot"],self.d["calendar"],cases[1][1])
        self.assertEqual(s["data"]["stock"]["MP-RES"]["excluded"],old["snapshot"]["data"]["stock"]["MP-RES"]["excluded"]-40)
        self.assertEqual(self.d,old)
if __name__=="__main__":
    unittest.main()
