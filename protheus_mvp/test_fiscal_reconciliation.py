import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from fiscal_demo import build_demo
from fiscal_reconciliation import reconcile
from economic_portfolio import evaluate
from normalizer import normalize,ConfigurationError

class FiscalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.db=cls.root/"a.sqlite"
        cls.args=build_demo("empresa_a",cls.db)
        cls.snap=normalize(cls.args[0],cls.db)
        cls.raw=cls.args[2]["document_finance"]["fiscal_reconciliation"]
    def test_two_profiles_and_balances(self):
        for company in ("empresa_a","empresa_b"):
            db=self.root/(company+".sqlite")
            p,fin,pol,sup,tr=build_demo(company,db)
            report=reconcile(normalize(p,db),pol["document_finance"]["fiscal_reconciliation"])
            self.assertEqual(report["invoices"],2)
            self.assertEqual(report["title_count"],4)
            for x in report["totals"].values():
                self.assertEqual(x,{"face":D(200),"paid":D(120),"reductions":D(5),"open":D(75)})
            self.assertEqual(len(report["opening_events"]),2)
            self.assertTrue(all(x["ordered"]==x["billed"]+x["cancelled"]+x["unbilled"] for x in report["orders"]))
    def test_integrated_opening_once(self):
        p,fin,pol,sup,tr=self.args
        result=evaluate(p,self.db,fin,pol,sup,tr)
        self.assertEqual(len(result["candidates"]),36)
        self.assertEqual(result["fiscal_reconciliation"]["status"],"normalized_extract_reconciled")
        for x in result["candidates"]:
            events=[e for e in x["metrics"]["cash"]["events"] if e["kind"]=="opening_title"]
            self.assertEqual(len(events),2)
            self.assertEqual({e["direction"]:e["amount"] for e in events},{"in":D(75),"out":D(75)})
    def test_order_balance_and_link(self):
        for key,value in (("quantity","11"),("order_id","UNKNOWN"),("unit","BOX")):
            raw=copy.deepcopy(self.raw)
            raw["invoices"][0]["lines"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                reconcile(self.snap,raw)
    def test_invoice_title_amount_and_direction(self):
        for key,value in (("face_amount","101"),("settled_amount","101"),("direction","in")):
            raw=copy.deepcopy(self.raw)
            raw["titles"][0][key]=value
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                reconcile(self.snap,raw)
    def test_duplicates_and_cutoff(self):
        raw=copy.deepcopy(self.raw)
        raw["titles"].append(copy.deepcopy(raw["titles"][0]))
        with self.assertRaises(ConfigurationError):
            reconcile(self.snap,raw)
        raw=copy.deepcopy(self.raw)
        raw["invoices"][0]["issued"]=self.snap["snapshot_date"]
        with self.assertRaises(ConfigurationError):
            reconcile(self.snap,raw)
    def test_missing_scope_and_open_order(self):
        for key,value in (("complete_scope_attested",False),("orders",[])):
            raw=copy.deepcopy(self.raw)
            raw[key]=value
            with self.assertRaises(ConfigurationError):
                reconcile(self.snap,raw)
    def test_cash_mismatch_blocks(self):
        p,fin,pol,sup,tr=self.args
        fin=copy.deepcopy(fin)
        fin["cashflow"]["opening_events"][0]["amount"]="76"
        with self.assertRaises(ConfigurationError):
            evaluate(p,self.db,fin,pol,sup,tr)
    def test_read_only(self):
        before=copy.deepcopy(self.raw)
        db=self.db.read_bytes()
        reconcile(self.snap,self.raw)
        self.assertEqual(self.raw,before)
        self.assertEqual(self.db.read_bytes(),db)
if __name__=="__main__":
    unittest.main()
