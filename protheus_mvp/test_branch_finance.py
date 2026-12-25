import copy
import tempfile
import unittest
from decimal import Decimal as D
from branch_finance_demo import build_demo
from branch_finance import evaluate
from normalizer import ConfigurationError

class BranchFinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.args=build_demo(t.name)
        cls.result=evaluate(*cls.args)
    def test_origin_value_and_conservation(self):
        self.assertEqual(len(self.result["candidates"]),6)
        for c in self.result["candidates"]:
            m=c["combined"]
            self.assertEqual(m["book"]["left"],m["book"]["right"])
            self.assertEqual(m["internal_inventory_value"],sum((x["quantity"]*6 for x in c["moves"]),D(0)))
            base=next(x for x in self.result["candidates"] if x["alternative"]=="no_transfer" and x["scenario"]==c["scenario"])
            self.assertEqual(m["book"]["opening"],base["combined"]["book"]["opening"])
    def test_transport_only_once(self):
        for c in self.result["candidates"]:
            m=c["branches"]
            self.assertFalse([e for e in m["filial_origem"]["cash"]["events"] if e["kind"]=="internal_transfer"])
            events=[e for e in m["filial_destino"]["cash"]["events"] if e["kind"]=="internal_transfer"]
            self.assertEqual(sum((x["amount"] for x in events),D(0)),c["combined"]["transport"])
    def test_scope_and_missing_cost(self):
        a,b,r,f,p,s=self.args
        with self.assertRaises(ConfigurationError):
            evaluate(a,b,r,f,p,{**s,"no_cash_pooling":False})
        p=copy.deepcopy(p)
        lot=r["alternatives"][0]["moves"][0]["source_lot"]
        del p["filial_origem"]["lot_costing"]["opening_lots"]["MP-RES"][lot]
        with self.assertRaises(ConfigurationError):
            evaluate(a,b,r,f,p,s)
    def test_no_pooling(self):
        a,b,r,f,p,s=self.args
        fin=copy.deepcopy(f)
        fin["filial_origem"]["cashflow"]["opening_cash"]=0
        policy=copy.deepcopy(p)
        policy["filial_origem"]["minimum_cash"]=1
        result=evaluate(a,b,r,fin,policy,s)
        self.assertFalse(result["frontier"])
        self.assertTrue(all(not c["eligible"] for c in result["candidates"]))
    def test_repeatable_and_immutable(self):
        before=copy.deepcopy(self.args)
        self.assertEqual(evaluate(*self.args),self.result)
        self.assertEqual(self.args,before)
if __name__=="__main__":
    unittest.main()
