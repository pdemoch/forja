import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from acquisition_demo import build_demo
from economic_portfolio import evaluate
from normalizer import ConfigurationError

class AcquisitionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.db=cls.root/"a.sqlite"
        cls.args=build_demo("empresa_a",cls.db)
        p,f,pol,s,tr=cls.args
        cls.result=evaluate(p,cls.db,f,pol,s,tr)
    def test_existing_cost_not_payable(self):
        for c in self.result["candidates"]:
            m=c["metrics"]
            for x in m["manufacturing_costing"]["moves"]:
                if x["type"]=="receipt" and x["origin"] in ("confirmed_receipts","conditional_receipts"):
                    self.assertEqual(x["value"],x["quantity"]*(9 if x["origin"]=="confirmed_receipts" else 11))
            cash=sum((x["amount"] for x in m["cash"]["events"] if x["kind"]=="confirmed_purchase"),D(0))
            self.assertEqual(cash,D(600))
    def test_new_and_negotiated_bridge(self):
        for c in self.result["candidates"]:
            m=c["metrics"]
            b=m["purchase_acquisition_bridge"]
            self.assertEqual(b["new_payable"],sum((e["amount"] for e in m["cash"]["events"] if e["kind"]=="new_purchase"),D(0)))
            self.assertEqual(b["negotiated_payable"],sum((e["amount"] for e in m["cash"]["events"] if e["kind"]=="negotiated_purchase"),D(0)))
            self.assertEqual(m["axes"]["purchase_commitment"],b["new_payable"]+b["negotiated_payable"])
            self.assertEqual(b["new_difference"],b["new_payable"]-b["new_acquisition"])
            self.assertEqual(b["negotiated_difference"],b["negotiated_payable"]-b["negotiated_acquisition"])
    def test_all_quoted_rates_only_for_new(self):
        for c in self.result["candidates"]:
            choice=c["supplier_choices"].get("MP-RES")
            rate={None:12,"padrao":13,"flexivel":17}[choice]
            for e in c["metrics"]["cash"]["events"]:
                if e["kind"]=="new_purchase" and e["sku"]=="MP-RES":
                    self.assertEqual(e["amount"],e["quantity"]*rate)
    def test_quote_requires_full_coverage_and_nonnegative(self):
        p,f,pol,s,tr=self.args
        for value in ({"MP-RES":{"padrao":13}},{"MP-RES":{"padrao":-1,"flexivel":17}}):
            raw=copy.deepcopy(pol)
            raw["supplier_payable_unit_amounts"]=value
            with self.assertRaises(ConfigurationError):
                evaluate(p,self.db,f,raw,s,tr)
    def test_no_change_in_manufacturing_cost_from_cash_rates(self):
        p,f,pol,s,tr=self.args
        fin=copy.deepcopy(f);raw=copy.deepcopy(pol)
        del fin["items"]["MP-RES"]["purchase_payable_unit_amount"]
        del raw["supplier_payable_unit_amounts"]
        for x in raw["document_finance"]["purchases"].values():
            del x["payable_unit_amount"]
        ref=evaluate(p,self.db,fin,raw,s,tr)
        for a,b in zip(ref["candidates"],self.result["candidates"]):
            self.assertEqual(a["metrics"]["manufacturing_costing"],b["metrics"]["manufacturing_costing"])
            self.assertGreaterEqual(b["metrics"]["axes"]["purchase_commitment"],a["metrics"]["axes"]["purchase_commitment"])
    def test_both_profiles(self):
        path=self.root/"b.sqlite"
        p,f,pol,s,tr=build_demo("empresa_b",path)
        r=evaluate(p,path,f,pol,s,tr)
        self.assertEqual(len(r["candidates"]),36)
        self.assertTrue(any(c["metrics"]["purchase_acquisition_bridge"]["new_difference"]>0 for c in r["candidates"]))
if __name__=="__main__":
    unittest.main()
