import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal

from strategy_demo import build_strategy,analyze
from normalizer import normalize,ConfigurationError
from planner import plan

class StrategyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.a=analyze("empresa_a",Path(cls.temp.name)/"a.sqlite")
        cls.b=analyze("empresa_b",Path(cls.temp.name)/"b.sqlite")

    def test_horizon_and_explicit_modes(self):
        self.assertEqual(self.a["snapshot"]["planning_strategy"],"MTS")
        self.assertEqual(self.b["snapshot"]["planning_strategy"],"MTO")
        self.assertEqual(self.a["snapshot"]["horizon_end"],"2027-04-03")
        self.assertEqual(len(self.a["original"]["inventory"]["MP-RES"]["days"]),90)

    def test_mts_master_schedule_is_not_duplicated(self):
        data=self.a["snapshot"]["data"]
        self.assertEqual(len(data["planned_production"]),6)
        self.assertEqual(len(data["production"]),1)
        self.assertEqual(sum(r["quantity"] for r in data["planned_production"]),630)
        self.assertFalse(any(p["kind"]=="manufacture" and p["sku"] in ("PA-A","PA-B") for p in self.a["original"]["proposals"]))
        self.assertEqual(sum(d["planned_receipts"] for d in self.a["original"]["inventory"]["PA-A"]["days"]),450)

    def test_virtual_bom_and_existing_commitments_once(self):
        inv=self.a["original"]["inventory"]
        pi=inv["PI-BASE"]["days"]
        self.assertEqual(sum(d["virtual_planned_demand"] for d in pi),1080)
        self.assertEqual(sum(d["existing_demand"] for d in pi),40)
        self.assertEqual(sum(d["virtual_planned_demand"] for d in inv["MP-EMB"]["days"]),630)
        self.assertEqual(sum(d["existing_demand"] for d in inv["MP-EMB"]["days"]),20)
        self.assertEqual(sum(d["virtual_planned_demand"] for d in inv["MP-RES"]["days"]),0)
        self.assertTrue(any(p["sku"]=="MP-RES" and p["receipt_date"].startswith("2027-03") for p in self.a["original"]["proposals"]))

    def test_planned_supply_not_firm(self):
        inv=self.a["original"]["inventory"]["PA-A"]["days"]
        self.assertEqual(sum(d["confirmed_receipts"] for d in inv),20)
        self.assertEqual(sum(d["planned_receipts"] for d in inv),450)
        self.assertTrue(any(d["baseline"]<d["exposure"] for d in inv))

    def test_mto_ignores_forecast_without_order(self):
        d=self.b["snapshot"]["data"]
        self.assertTrue(any(r["due"]=="2027-02-12" for r in d["forecast"]))
        self.assertFalse(any(r["due"]=="2027-02-12" for r in d["demand"]))
        self.assertTrue(any(r["due"]=="2027-02-19" and r["quantity"]==60 for r in d["demand"]))
        self.assertFalse(any(r["need_date"]=="2027-03-19" and r["sku"]=="PA-B" for r in self.b["original"]["proposals"]))

    def test_mts_planned_order_screen(self):
        r=self.a["fixed"]
        self.assertEqual(sum(x["origin"]=="planned" for x in r["orders"]),6)
        first=next(x for x in r["orders"] if x["id"]=="planned/PL000101001")
        self.assertEqual(first["status"],"blocked")
        self.assertTrue(any(e["type"]=="material_shortage" for e in first["reasons"]))

    def test_planned_with_commitment_blocks(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.sqlite"
            cfg=build_strategy("empresa_a",path)
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("UPDATE SD4 SET D4_OP='PL000101001' WHERE D4_COD='PI-BASE'")
            with self.assertRaisesRegex(ConfigurationError,"sem explosão possui empenho"):
                normalize(cfg,path)

    def test_mts_gap_is_alert_not_new_finished_order(self):
        s=copy.deepcopy(self.a["snapshot"])
        s["data"]["planned_production"]=[]
        p=plan(s,"weekdays")
        self.assertTrue(any(a["type"]=="mts_master_schedule_gap" for a in p["alerts"]))
        self.assertFalse(any(x["kind"]=="manufacture" and x["sku"]=="PA-A" for x in p["proposals"]))

if __name__=="__main__":
    unittest.main()
