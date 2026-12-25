"""Pure financial contract regression; independent of ERP adapters and MRP."""
import copy
import unittest
from decimal import Decimal as D
from normalizer import ConfigurationError
from fiscal_reconciliation import reconcile,verify_opening
from document_finance import clean,events

class FinancialContractTests(unittest.TestCase):
    def fixture(self):
        s={"company_id":"TESTE","snapshot_date":"2027-01-04","data":{"products":{"A":{"unit":"UN"}},"confirmed_receipts":[{"id":"PC/01","sku":"A","quantity":D(3)}],"pending_purchases":[],"sales":[]}}
        raw={"company_id":"TESTE","as_of":"2027-01-04","currency":"BRL","source":"fictício","complete_scope_attested":True,
             "orders":[{"kind":"purchase","id":"PC/01","sku":"A","unit":"UN","ordered_quantity":"10","cancelled_quantity":"2","source":"fictício"}],
             "invoices":[{"id":"NF1","kind":"purchase","issued":"2027-01-02","source":"fictício","lines":[{"id":"01","sku":"A","unit":"UN","quantity":"5","order_id":"PC/01","unlinked_reason":None,"settlement_amount":"100.00","source":"fictício"}]}],
             "titles":[{"id":"T1","invoice_id":"NF1","installment":"01","direction":"out","face_amount":"100","settled_amount":"20","reductions_amount":"5","expected_date":"2027-01-20","source":"fictício"}]}
        report=reconcile(s,raw)
        cash={"opening_events":[{**x,"date":x["due"]} for x in report["opening_events"]]}
        docs={"company_id":"TESTE","as_of":"2027-01-04","currency":"BRL","source":"fictício","unbilled_balances_attested":True,
              "purchases":{"PC/01":{"sku":"A","unit":"UN","unit_cost":"9","payable_unit_amount":"12","installments":[{"days":10,"basis_points":10000}],"source":"fictício"}},
              "sales":{},"opening_titles":report["opening_titles"]}
        s["data"].update(mapped_fiscal_status="reconciled",mapped_fiscal_extract=raw)
        return s,docs,cash,report
    def test_partial_delivery_unique_installments(self):
        p={"rate":D("12.34"),"source":"fictício","installments":[(10,4000),(30,6000)]}
        row={"id":"firm/PV/01","order_id":"PV/01","sku":"A","quantity":D(2)}
        a=events("firm_sales",row,p,"2027-01-04","in")
        b=events("firm_sales",{**row,"quantity":D(3)},p,"2027-01-05","in")
        self.assertEqual(len({x["id"] for x in a+b}),4)
        self.assertEqual({x["document_id"] for x in a+b},{"PV/01"})
        self.assertEqual(sum(x["amount"] for x in a+b),D("61.70"))
    def test_mapped_document_conciliation(self):
        s,docs,cash,report=self.fixture()
        result=clean(s,docs,{"prices":{}},cash)
        self.assertEqual(result["fiscal_reconciliation"],report)
        self.assertEqual(report["orders"][0]["unbilled"],D(3))
        self.assertEqual(report["totals"]["out"]["open"],D(75))
        self.assertEqual(result["purchases"]["PC/01"]["rate"],D(9))
        self.assertEqual(result["purchases"]["PC/01"]["payable_rate"],D(12))
    def test_duplicate_opening_title_blocks(self):
        s,docs,cash,report=self.fixture()
        cash["opening_events"]*=2
        with self.assertRaises(ConfigurationError):
            verify_opening(report,cash,docs["opening_titles"])
    def test_mapped_cannot_use_manual_override(self):
        s,docs,cash,report=self.fixture()
        docs["fiscal_reconciliation"]=s["data"]["mapped_fiscal_extract"]
        with self.assertRaises(ConfigurationError):
            clean(s,docs,{"prices":{}},cash)
    def test_blocked_mapping_and_incorrect_cash(self):
        s,docs,cash,report=self.fixture()
        cash["opening_events"][0]["amount"]=D(74)
        with self.assertRaises(ConfigurationError):
            clean(s,docs,{"prices":{}},cash)
        s["data"]["mapped_fiscal_status"]="blocked"
        with self.assertRaises(ConfigurationError):
            clean(s,None,None,None)
    def test_rounding_and_payable_base(self):
        row={"id":"PC/01","sku":"A","quantity":D(1)}
        p={"rate":D(".01"),"payable_rate":D(".02"),"source":"fictício","installments":[(i,2000) for i in range(5)]}
        ev=events("confirmed_purchase",row,p,"2027-01-04","out")
        self.assertEqual(sum(x["amount"] for x in ev),D(".02"))
        self.assertTrue(all(x["amount"]>0 for x in ev))

if __name__=="__main__":
    unittest.main()
