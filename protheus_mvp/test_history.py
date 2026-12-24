import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from strategy_demo import build_strategy
from normalizer import normalize
from history import reconcile

class HistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"a.sqlite"
        self.cfg=build_strategy("empresa_a",self.path)
        self.snapshot=normalize(self.cfg,self.path)

    def run_history(self):
        return reconcile(self.cfg,self.path,self.snapshot)

    def change(self,sql):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute(sql)

    def row(self,r,ref):
        return next(x for x in r["orders"] if x["id"]==ref)

    def test_partial_and_full_receipts(self):
        r=self.run_history()
        pc=self.row(r,"PC0101 / 01")
        self.assertEqual(pc["first_posting"],"2026-11-06")
        self.assertEqual(pc["full_posting_date"],"2026-11-09")
        self.assertEqual(pc["actual_lead_days"],5)
        self.assertTrue(pc["on_time_full_vs_current_due"])
        pc=self.row(r,"PC0102 / 01")
        self.assertEqual(pc["actual_lead_days"],7)
        self.assertFalse(pc["on_time_full_vs_current_due"])
        pc=self.row(r,"PC0103 / 01")
        self.assertEqual(pc["movement_total"],60)
        self.assertIsNone(pc["full_posting_date"])
        self.assertFalse(pc["on_time_full_vs_current_due"])

    def test_supplier_cohort_and_minimum(self):
        r=self.run_history()
        i=next(x for x in r["indicators"] if x["kind"]=="purchase")
        self.assertEqual((i["eligible_closed"],i["full"],i["on_time_full"]),(3,2,1))
        self.assertEqual(i["observed_lead_median"],6)
        self.assertEqual(i["configured_supplier_lead"],5)
        self.assertEqual(i["parameter_review"],"insufficient_evidence")
        self.cfg["history_policy"]["min_complete_purchase_samples"]=2
        i=next(x for x in self.run_history()["indicators"] if x["kind"]=="purchase")
        self.assertEqual(i["parameter_review"],"review")

    def test_open_partial_not_closed_performance(self):
        row=self.row(self.run_history(),"PC0001 / 01")
        self.assertTrue(row["reconciled"])
        self.assertEqual(row["movement_total"],30)
        self.assertFalse(row["eligible_closed_cohort"])

    def test_production_dates_and_missing_evidence(self):
        r=self.run_history()
        self.assertEqual(self.row(r,"OP010101001")["completion_deviation_calendar_days"],0)
        self.assertEqual(self.row(r,"OP010201001")["completion_deviation_calendar_days"],2)
        self.assertIn("movement_total_differs_from_order",self.row(r,"OP000201001")["issues"])
        self.assertIn("output_before_current_planned_start",self.row(r,"OP000101001")["issues"])
        self.assertIsNone(self.row(r,"OP010101001")["actual_lead_days"])

    def test_unknown_movement_type_excluded(self):
        self.change("UPDATE SD3 SET D3_TM='UNKNOWN' WHERE D3_DOC='MOV101'")
        row=self.row(self.run_history(),"OP010101001")
        self.assertIn("unmapped_movement_type",row["issues"])
        self.assertFalse(row["eligible_closed_cohort"])

    def test_future_posting_and_unlinked(self):
        self.change("UPDATE SD1 SET D1_DTDIGIT='20270104' WHERE D1_DOC='NF102'")
        self.change("UPDATE SD1 SET D1_PEDIDO='UNKNOWN' WHERE D1_DOC='NF103'")
        r=self.run_history()
        self.assertFalse(self.row(r,"PC0101 / 01")["eligible_closed_cohort"])
        self.assertEqual({x["type"] for x in r["unlinked_or_future_movements"]},{"posting_at_or_after_snapshot","unlinked_movement"})

    def test_read_only_stock_and_cross_company_indicators(self):
        before=copy.deepcopy(self.snapshot)
        a=self.run_history()
        self.assertEqual(before,self.snapshot)
        self.assertEqual(normalize(self.cfg,self.path),before)
        bpath=Path(self.tmp.name)/"b.sqlite"
        cfg=build_strategy("empresa_b",bpath)
        b=reconcile(cfg,bpath,normalize(cfg,bpath))
        self.assertEqual(a["indicators"],b["indicators"])

if __name__=="__main__":
    unittest.main()
