import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from decimal import Decimal as D
from procurement import lot_quantity
from procurement_demo import build_extended
from normalizer import normalize,ConfigurationError
from pipeline import run_pipeline,complete,requirements
from connectors import create_bundle,import_bundle,open_snapshot
from planner import plan
from decision_center import render

class ProcurementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.path=cls.root/"a.sqlite"
        cls.p=build_extended("empresa_a",cls.path)
        cls.data=run_pipeline(cls.p,cls.path)

    def test_minimum_independent_of_multiple(self):
        self.assertEqual(lot_quantity(D(80),{"minimum_lot":D(250),"lot_multiple":D(100)}),D(300))
        self.assertEqual(lot_quantity(D(340),{"minimum_lot":D(250),"lot_multiple":D(100)}),D(400))
        self.assertEqual(lot_quantity(D(7),{"lot_multiple":D(5)}),D(10))

    def test_extended_policy_in_mrp_and_bom(self):
        self.assertTrue(complete(self.data))
        products=self.data["snapshot"]["data"]["products"]
        self.assertEqual(products["MP-RES"]["lead_days"],9)
        self.assertEqual(products["MP-RES"]["purchase_cycle"]["supplier_lead_days"],5)
        proposals=self.data["analysis"]["original_plan"]["proposals"]
        for r in proposals:
            self.assertGreaterEqual(r["quantity"],r["net_requirement"])
            if r["minimum_lot"] is not None:
                self.assertGreaterEqual(r["quantity"],r["minimum_lot"])
            self.assertEqual(r["quantity"]%r["lot_multiple"],0)
        self.assertTrue(any(r["kind"]=="manufacture" and r["minimum_lot"]==100 for r in proposals))

    def test_backward_and_earliest_dates(self):
        r=next(x for x in self.data["analysis"]["original_plan"]["proposals"] if x["sku"]=="MP-RES")
        c=r["purchase_cycle"]
        self.assertEqual(c["request_date"],r["release_date"])
        self.assertLess(c["request_date"],c["order_issue_date"])
        self.assertLess(c["order_issue_date"],c["approval_date"])
        self.assertLess(c["approval_date"],c["dispatch_date"])
        self.assertLess(c["dispatch_date"],r["receipt_date"])
        self.assertEqual(c["earliest_receipt"],"2027-01-15")
        self.assertEqual(r["earliest_receipt_if_started_now"],c["earliest_receipt"])

    def test_missing_supplier_and_invalid_units_fail_closed(self):
        for key,val in (("supplier_code","MISSING"),("unit","UN"),("order_approval_days",-1),("minimum_lot",-1)):
            p=copy.deepcopy(self.p)
            p["supply_parameters"]["items"]["MP-RES"][key]=val
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                normalize(p,self.path)

    def test_history_linked_request_dates(self):
        h=self.data["history"]["purchase_cycle"]
        row=next(x for x in h["indicators"] if x["sku"]=="MP-RES")
        self.assertEqual(row["samples"],3)
        self.assertEqual(row["median_first_pc_days"],2)
        self.assertEqual(row["review_status"],"insufficient_evidence")
        self.assertTrue(any(x["reason"]=="sem_vinculo_sc" for x in h["issues"]))

    def test_legacy_and_existing_orders_unchanged(self):
        p=copy.deepcopy(self.p)
        del p["supply_parameters"]
        before=normalize(p,self.path)
        after=self.data["snapshot"]
        for key in ("production","planned_production","confirmed_receipts","pending_purchases","purchase_requests"):
            self.assertEqual(before["data"][key],after["data"][key])
        self.assertTrue(all(r["minimum_lot"] is None for r in plan(before,"weekdays")["proposals"]))

    def test_mapped_connector_preserves_policy(self):
        bundle=self.root/"bundle"
        work=self.root/"work"
        create_bundle(self.p,self.path,bundle)
        import_bundle(self.p,bundle,work)
        p,db=open_snapshot(work)
        result=run_pipeline(p,db)
        self.assertTrue(complete(result))
        self.assertEqual(result["analysis"]["new_purchase_comparison"],self.data["analysis"]["new_purchase_comparison"])
        self.assertEqual(result["history"]["purchase_cycle"],self.data["history"]["purchase_cycle"])

    def test_ui_and_requirements(self):
        self.assertIn("C1_EMISSAO",requirements(self.p)["SC1"])
        self.assertIn("C7_NUMSC",requirements(self.p)["SC7"])
        for view,label in (("purchases","Solicitar / iniciar até"),("production","Lotes de fabricação propostos"),("history","Tempo entre solicitação e pedido")):
            self.assertIn(label,render(self.data,"empresa_a",view,"confirmed_only","MP-RES"))

if __name__=="__main__":
    unittest.main()
