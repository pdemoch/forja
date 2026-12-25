import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from datetime import date
from normalizer import ConfigurationError,normalize
from document_finance_demo import build_demo
from economic_portfolio import evaluate
from document_finance import events,installments,validate_allocations

class DocumentFinanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        cls.args=build_demo("empresa_a",cls.db)
        p,f,pol,s,t=cls.args
        cls.result=evaluate(p,cls.db,f,pol,s,t)
    def test_every_candidate_reconciles_revenue(self):
        self.assertEqual(len(self.result["candidates"]),36)
        for c in self.result["candidates"]:
            m=c["metrics"]
            sales=sum((x["amount"] for x in m["cash"]["events"] if x["kind"]=="firm_sales"),D(0))
            self.assertEqual(sales,m["manufacturing_costing"]["summary"]["firm_sales"]["revenue"])
            self.assertEqual(m["manufacturing_costing"]["values"]["left"],m["manufacturing_costing"]["values"]["right"])
    def test_existing_pc_price_not_quote(self):
        for c in self.result["candidates"]:
            m=c["metrics"]
            for x in m["manufacturing_costing"]["moves"]:
                if x["type"]=="receipt" and x["origin"]=="confirmed_receipts":
                    self.assertEqual(x["value"],x["quantity"]*9)
                if x["type"]=="receipt" and x["origin"]=="conditional_receipts":
                    self.assertEqual(x["value"],x["quantity"]*11)
            for e in m["cash"]["events"]:
                if e["kind"] in ("confirmed_purchase","negotiated_purchase"):
                    self.assertIn((date.fromisoformat(e["date"])-date.fromisoformat(e["operational_date"])).days,(15,45))
    def test_opening_title_once(self):
        for c in self.result["candidates"]:
            events=[e for e in c["metrics"]["cash"]["events"] if e["kind"]=="opening_title"]
            self.assertEqual(len(events),1)
            self.assertEqual(events[0]["amount"],100)
            self.assertEqual(events[0]["document_id"],"NF-ANTERIOR-001")
    def test_rounding_many_installments(self):
        row={"id":"X","sku":"A","quantity":D(1)}
        p={"rate":D(".02"),"source":"test","installments":[(i,2000) for i in range(5)]}
        ev=events("firm_sales",row,p,"2027-01-04","in")
        self.assertEqual(sum((x["amount"] for x in ev),D(0)),D(".02"))
        self.assertTrue(all(x["amount"]>0 for x in ev))
    def test_invalid_installments(self):
        for rows in ([{"days":1,"basis_points":9999}],[{"days":1,"basis_points":5000},{"days":1,"basis_points":5000}],[{"days":-1,"basis_points":10000}]):
            with self.assertRaises(ConfigurationError):
                installments(rows)
    def test_missing_document_and_attestation(self):
        p,f,pol,s,t=self.args
        for key in ("purchases","sales","opening_titles","unbilled_balances_attested"):
            raw=copy.deepcopy(pol)
            raw["document_finance"][key]=False if key=="unbilled_balances_attested" else {}
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                evaluate(p,self.db,f,raw,s,t)
    def test_oversplit_pc_rejected(self):
        terms={"purchases":{"PC":{"sku":"A","quantity":D(10)}}}
        rows=[{"id":"a","order_id":"PC","sku":"A","quantity":D(6)},{"id":"b","order_id":"PC","sku":"A","quantity":D(5)}]
        with self.assertRaises(ConfigurationError):
            validate_allocations(terms,rows)
    def test_title_cutoff_and_no_source_mutation(self):
        p,f,pol,s,t=self.args
        raw=copy.deepcopy(pol)
        raw["document_finance"]["opening_titles"]["AP-001"]["issued"]="2027-01-04"
        before=self.db.read_bytes()
        with self.assertRaises(ConfigurationError):
            evaluate(p,self.db,f,raw,s,t)
        self.assertEqual(before,self.db.read_bytes())
if __name__=="__main__":
    unittest.main()
