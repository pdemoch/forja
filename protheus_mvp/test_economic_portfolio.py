import copy
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from normalizer import ConfigurationError
from economic_demo import build_demo
from economic_portfolio import evaluate,disposal_events,dominates
from financial import demo_inputs

class EconomicPortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        cls.args=build_demo("empresa_a",cls.db)
        p,f,pol,s,t=cls.args
        cls.r=evaluate(p,cls.db,f,pol,s,t)
    def run_case(self,fin=None,pol=None,sup=False,tr=False):
        p,f,policy,s,t=self.args
        return evaluate(p,self.db,fin if fin is not None else f,pol if pol is not None else policy,s if sup else None,t if tr else None)
    def test_joint_combinations_and_frontier(self):
        self.assertEqual(len(self.r["candidates"]),36)
        self.assertTrue(all(x["status"]=="calculated" for x in self.r["candidates"]))
        self.assertTrue(self.r["frontier"])
        for i in self.r["frontier"]:
            self.assertTrue(self.r["candidates"][i]["metrics"]["eligible"])
    def test_new_quote_never_reprices_confirmed(self):
        rows=[x for x in self.r["candidates"] if x["supplier_choices"].get("MP-RES")=="flexivel" and x["transfer"]=="no_transfer" and x["scenario"]=="new_purchases_only"]
        m=rows[0]["metrics"]
        from datetime import date
        events=m["cash"]["events"]
        self.assertTrue(any(x["kind"]=="new_purchase" and x["sku"]=="MP-RES" for x in events))
        for e in events:
            if e["sku"]=="MP-RES" and e["kind"]=="new_purchase":
                self.assertEqual(e["amount"],e["quantity"]*14)
                self.assertEqual((date.fromisoformat(e["date"])-date.fromisoformat(e["operational_date"])).days,45)
            if e["sku"]=="MP-RES" and e["kind"]=="confirmed_purchase":
                self.assertEqual(e["amount"],e["quantity"]*10)
    def test_disposal_and_transfer_are_cash_once(self):
        c=next(x for x in self.r["candidates"] if not x["supplier_choices"] and x["transfer"]=="transfer_400" and x["scenario"]=="new_purchases_only")
        m=c["metrics"]
        es=m["cash"]["events"]
        self.assertEqual(sum((x["amount"] for x in es if x["kind"]=="internal_transfer"),D(0)),220)
        self.assertEqual(sum((x["amount"] for x in es if x["kind"]=="expiry_disposal"),D(0)),m["axes"]["disposal_cost"])
        self.assertEqual(m["axes"]["disposal_cost"],m["expiry_by_sku"]["MP-RES"]*2+m["expiry_by_sku"]["PA-A"])
    def test_cash_floor_uses_firm_only(self):
        p,f,pol,s,t=self.args
        f=copy.deepcopy(f)
        f["cashflow"]["opening_cash"]=0
        r=self.run_case(fin=f,pol={**pol,"supplier_payment_days":{}})
        self.assertFalse(r["frontier"])
        self.assertEqual(r["status"],"no_candidate_meets_constraints")
        self.assertTrue(all(any(e["type"]=="cash_floor" for e in x["metrics"]["reasons"]) for x in r["candidates"]))
    def test_unknown_disposal_not_zero(self):
        p,f,pol,s,t=self.args
        pol=copy.deepcopy(pol)
        pol["supplier_payment_days"]={}
        del pol["disposal"]["MP-RES"]
        r=self.run_case(pol=pol)
        rows=[x["metrics"] for x in r["candidates"] if x["metrics"]["expiry_by_sku"]["MP-RES"]]
        self.assertTrue(rows)
        self.assertTrue(all(not x["eligible"] and x["axes"]["disposal_cost"] is None and x["min_cash"] is None for x in rows))
    def test_missing_opening_cash(self):
        p,f,pol,s,t=self.args
        f=copy.deepcopy(f)
        f["cashflow"]["opening_cash"]=None
        r=self.run_case(fin=f,pol={**pol,"supplier_payment_days":{}})
        self.assertFalse(r["frontier"])
    def test_bound_and_missing_quote_terms(self):
        p,f,pol,s,t=self.args
        with self.assertRaises(ConfigurationError):
            evaluate(p,self.db,f,{**pol,"max_candidates":35},s,t)
        with self.assertRaises(ConfigurationError):
            evaluate(p,self.db,f,{**pol,"supplier_payment_days":{}},s,t)
    def test_no_mutation_and_frontier_non_dominated(self):
        p,f,pol,s,t=self.args
        before=copy.deepcopy(self.args)
        db_bytes=self.db.read_bytes()
        r=self.run_case(pol={**pol,"supplier_payment_days":{}})
        self.assertEqual(self.args,before)
        self.assertEqual(self.db.read_bytes(),db_bytes)
        for i in r["frontier"]:
            self.assertFalse(any(dominates(x["metrics"],r["candidates"][i]["metrics"]) for x in r["candidates"] if x["id"]!=i))
if __name__=="__main__":
    unittest.main()
