import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal as D
from pathlib import Path
from lot_inventory import Pool
from lot_demo import build_lot_demo
from normalizer import normalize,ConfigurationError
from pipeline import run_pipeline,complete,requirements
from planner import plan
from decision_center import load_company
from connectors import create_bundle,import_bundle,open_snapshot
from financial import evaluate_financial,demo_inputs
from surplus import removal_cap

class LotInventoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.path=cls.root/"a.sqlite"
        cls.p=build_lot_demo("empresa_a",cls.path)
        cls.d=run_pipeline(cls.p,cls.path)
    def test_normalized_reconciled_quality(self):
        self.assertTrue(complete(self.d))
        data=self.d["snapshot"]["data"]
        self.assertEqual(data["stock"]["MP-RES"]["physical"],D(60))
        self.assertEqual(data["stock"]["MP-RES"]["excluded"],D(940))
        self.assertEqual(data["stock"]["PA-A"]["physical"],D(20))
        self.assertTrue(any(x["reason"]=="quality_blocked" and x["quantity"]==40 for x in data["lot_control"]["exclusions"]))
    def test_expiry_inclusive_and_fefo(self):
        pool=Pool(self.d["snapshot"]["data"],"MP-RES")
        pool.receive("new_purchase","LONG",D(20),"2027-01-04")
        self.assertEqual(pool.take(D(10),"2027-01-05","OP"),D(10))
        self.assertEqual(pool.events[-1]["lot"].split("/")[-1],"L001")
        pool.expire("2027-01-06")
        self.assertEqual(pool.stock(),20)
        self.assertEqual(pool.detail()["expired"],50)
        pool.assert_conservation()
    def test_customer_shelf_not_net_against_unavailable_stock(self):
        pool=Pool(self.d["snapshot"]["data"],"PA-A")
        pool.enqueue([{"quantity":D(10),"origin":"commercial","ref":"D1","original_due":"2027-01-04"}])
        pool.serve("2027-01-04")
        self.assertEqual(pool.stock(),20)
        self.assertEqual(pool.backlog(),10)
        self.assertEqual(pool.net(),-10)
        pool.receive("production","OP",D(10),"2027-01-04")
        pool.serve("2027-01-04")
        self.assertEqual(pool.backlog(),0)
        pool.assert_conservation()
    def test_mrp_expiration_changes_exposure(self):
        a=self.d["analysis"]["original_plan"]["inventory"]["MP-RES"]
        self.assertEqual(a["days"][2]["lots"]["exposure"]["expired"],60)
        self.assertTrue(any(x["type"]=="expiry" for x in a["lot_events"]["ideal"]))
        self.assertNotEqual(a["days"],load_company("empresa_a")["analysis"]["original_plan"]["inventory"]["MP-RES"]["days"])
    def test_capacity_and_lot_conservation(self):
        data=self.d["snapshot"]["data"]
        for screen in self.d["analysis"]["screens"].values():
            for sku,events in screen["lot_events"].items():
                opening=data["stock"][sku]["physical"]
                amounts={k:sum((e["quantity"] for e in events if e["type"]==k),D(0)) for k in ("receipt","consume","expiry")}
                self.assertEqual(opening+amounts["receipt"],amounts["consume"]+amounts["expiry"]+screen["inventory"][-1]["stock"][sku])
                self.assertTrue(all(e["date"]<="2027-04-03" for e in events))
        self.assertTrue(any(e["type"]=="expiry" for e in self.d["analysis"]["screens"]["confirmed_only"]["lot_events"]["MP-RES"]))
    def test_missing_expiry_blocks(self):
        p=copy.deepcopy(self.p)
        del p["lot_control"]["items"]["MP-RES"]["receipt_expiry"]["PC0001 / 01"]
        with self.assertRaises(ConfigurationError):
            normalize(p,self.path)
    def test_missing_or_mismatched_lot_blocks(self):
        path=self.root/"bad.sqlite"
        p=build_lot_demo("empresa_a",path)
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("UPDATE SB8 SET B8_SALDO=59 WHERE B8_LOTECTL='L001'")
        with self.assertRaises(ConfigurationError):
            normalize(p,path)
    def test_unknown_quality_blocks(self):
        path=self.root/"quality.sqlite"
        p=build_lot_demo("empresa_a",path)
        with closing(sqlite3.connect(path)) as db,db:
            db.execute("UPDATE SB8 SET MVP_QUALITY='UNKNOWN' WHERE B8_LOTECTL='L001'")
        with self.assertRaises(ConfigurationError):
            normalize(p,path)
    def test_connector_roundtrip(self):
        bundle=self.root/"bundle"
        work=self.root/"work"
        create_bundle(self.p,self.path,bundle)
        import_bundle(self.p,bundle,work)
        p,db=open_snapshot(work)
        d=run_pipeline(p,db)
        self.assertTrue(complete(d))
        self.assertEqual(d["snapshot"]["data"],self.d["snapshot"]["data"])
        self.assertEqual(d["analysis"]["screens"],self.d["analysis"]["screens"])
    def test_financial_and_surplus_guard(self):
        r=evaluate_financial(self.d,demo_inputs("empresa_a"))
        self.assertGreater(r["scenarios"]["confirmed_only"]["lot_expiry_reference"]["value"],0)
        self.assertEqual(removal_cap(self.d["snapshot"],self.d["analysis"],"MP-RES",D(0))[0],0)
    def test_second_company_mapping(self):
        path=self.root/"b.sqlite"
        p=build_lot_demo("empresa_b",path)
        d=run_pipeline(p,path)
        self.assertTrue(complete(d))
        self.assertEqual(d["snapshot"]["data"]["stock"]["MP-RES"]["physical"],60)
        self.assertIn("SB8",requirements(p))
    def test_immutable_replay_and_legacy(self):
        before=copy.deepcopy(self.d["snapshot"])
        self.assertEqual(plan(before,"weekdays"),self.d["analysis"]["original_plan"])
        self.assertEqual(before,self.d["snapshot"])
        self.assertNotIn("lot_control",load_company("empresa_a")["snapshot"]["data"])

if __name__=="__main__":
    unittest.main()
