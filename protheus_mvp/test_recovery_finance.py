import copy
import tempfile
import unittest
from decimal import Decimal as D
from recovery_finance_demo import build_demo
from recovery_finance import evaluate
from normalizer import ConfigurationError

class RecoveryFinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.args=build_demo("empresa_a",t.name)
        cls.result=evaluate(*cls.args)
    def test_conservation_all_candidates(self):
        self.assertEqual(len(self.result["candidates"]),6)
        for c in self.result["candidates"]:
            m=c["metrics"]
            v=m["recovery_finance"]
            self.assertEqual(v["input_value"]+v["conversion"],v["recovered_value"]+v["scrap_value"])
            book=m["manufacturing_costing"]["values"]
            self.assertEqual(book["left"],book["right"])
    def test_recovered_and_scrap_cost(self):
        for c in self.result["candidates"]:
            m=c["metrics"];v=m["recovery_finance"]
            receipts=[x for x in m["manufacturing_costing"]["moves"] if x["type"]=="receipt" and x["origin"]=="recovery_receipts"]
            if c["recovery"]=="recover_30":
                self.assertEqual((v["input_value"],v["recovered_value"],v["scrap_value"]),(D(320),D(320),D(80)))
                self.assertEqual(sum((x["value"] for x in receipts),D(0)),D(320))
            elif c["recovery"]=="recover_zero":
                self.assertFalse(receipts)
                self.assertEqual(v["scrap_value"],D(400))
    def test_cash_only_incremental(self):
        for c in self.result["candidates"]:
            m=c["metrics"]
            ev=[x for x in m["cash"]["events"] if x["kind"] in ("recovery_conversion","recovery_disposal")]
            self.assertEqual(sum((x["amount"] for x in ev),D(0)),{"no_recovery":0,"recover_30":100,"recover_zero":160}[c["recovery"]])
            if ev:
                self.assertEqual({x["date"] for x in ev},{"2027-01-14","2027-01-10"})
    def test_missing_lot_cost_or_terms_block(self):
        d,r,f,p,t=self.args
        raw=copy.deepcopy(p)
        lot=r["alternatives"][0]["actions"][0]["lot"]
        del raw["lot_costing"]["opening_lots"]["MP-RES"][lot]
        with self.assertRaises(ConfigurationError):
            evaluate(d,r,f,raw,t)
        with self.assertRaises(ConfigurationError):
            evaluate(d,r,f,p,{**t,"items":{}})
    def test_beta_and_repeatable(self):
        before=copy.deepcopy(self.args)
        self.assertEqual(evaluate(*self.args),self.result)
        self.assertEqual(before,self.args)
        with tempfile.TemporaryDirectory() as tmp:
            r=evaluate(*build_demo("empresa_b",tmp))
            self.assertEqual(len(r["candidates"]),6)
if __name__=="__main__":
    unittest.main()
