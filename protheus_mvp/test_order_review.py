import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal

from build_db import build
from normalizer import load_profile,normalize
from planner import plan
from order_review import lifecycle,review

class OrderReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile=load_profile("empresa_a")
        self.path=Path(self.temp.name)/"a.sqlite"
        build("empresa_a",self.path)

    def change(self,sql,args=()):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute(sql,args)

    def calculate(self):
        snap=normalize(self.profile,self.path)
        return review(snap,plan(snap,"weekdays"),lifecycle(self.profile,self.path))

    def item(self,rows,ref):
        return next(r for r in rows if r["id"]==ref)

    def test_existing_pending_anticipation(self):
        rows=self.calculate()
        r=self.item(rows,"PC0002 / 01")
        self.assertEqual(r["action"],"review_advance_purchase")
        self.assertEqual(r["suggested_due"],"2027-01-07")
        self.assertEqual(r["impact"]["max_negative_before"],210)
        self.assertEqual(r["impact"]["max_negative_after"],0)
        self.assertEqual(r["remaining"],500)

    def test_closed_not_reopened(self):
        rows=self.calculate()
        for ref in ("PC0003 / 01","OP000201001"):
            self.assertEqual(self.item(rows,ref)["action"],"historical_only")

    def test_overdue_purchase_and_fulfilled(self):
        self.change("UPDATE SC7 SET C7_DATPRF='20270103' WHERE C7_NUM='PC0001'")
        self.assertEqual(self.item(self.calculate(),"PC0001 / 01")["action"],"chase_overdue_purchase")
        self.change("UPDATE SC7 SET C7_QUJE=C7_QUANT WHERE C7_NUM='PC0001'")
        self.assertEqual(self.item(self.calculate(),"PC0001 / 01")["action"],"review_close_fulfilled")

    def test_surplus_purchase_review(self):
        self.change("UPDATE SC7 SET C7_PRODUTO='MP-EXC' WHERE C7_NUM='PC0001'")
        r=self.item(self.calculate(),"PC0001 / 01")
        self.assertEqual(r["action"],"review_close_surplus")
        self.assertTrue(r["impact"]["safe"])

    def test_purchase_postpone(self):
        self.change("UPDATE SB2 SET B2_QATU=280 WHERE B2_COD='MP-RES' AND B2_LOCAL='02'")
        r=self.item(self.calculate(),"PC0001 / 01")
        self.assertEqual(r["action"],"review_postpone_purchase")
        self.assertEqual(r["suggested_due"],"2027-01-07")

    def test_equivalent_profiles(self):
        a=self.calculate()
        p=Path(self.temp.name)/"b.sqlite"
        build("empresa_b",p)
        cfg=load_profile("empresa_b")
        s=normalize(cfg,p)
        self.assertEqual(a,review(s,plan(s,"weekdays"),lifecycle(cfg,p)))

    def test_overdue_op_not_auto_closed(self):
        self.change("UPDATE SC2 SET C2_DATPRI='20261229',C2_DATPRF='20270103' WHERE C2_NUM='OP0001'")
        self.assertEqual(self.item(self.calculate(),"OP000101001")["action"],"review_overdue_production")

    def test_future_outside_horizon(self):
        self.change("UPDATE SC7 SET C7_DATPRF='20270301' WHERE C7_NUM='PC0001'")
        self.assertEqual(self.item(self.calculate(),"PC0001 / 01")["action"],"review_beyond_horizon")

if __name__=="__main__":
    unittest.main()
