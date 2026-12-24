import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from normalizer import ConfigurationError
from pipeline import run_pipeline,complete
from transfer_demo import build_transfer_demo
from transfer_portfolio import parse,replay_snapshot,evaluate
from supply_scenarios import evaluate as supply_evaluate

class TransferTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.fixtures={}
        for company in ("empresa_a","empresa_b"):
            db=cls.root/(company+".sqlite")
            p,raw=build_transfer_demo(company,db)
            d=run_pipeline(p,db)
            cls.fixtures[company]=(p,raw,d)
        cls.p,cls.raw,cls.d=cls.fixtures["empresa_a"]
    def moves(self):
        return parse(self.p,self.d["snapshot"],self.raw)[2][-1][1]
    def test_both_branches_integrated(self):
        for p,raw,d in self.fixtures.values():
            self.assertTrue(complete(d))
            r=evaluate(p,d,raw)
            self.assertEqual(len(r["candidates"]),3)
            self.assertEqual(r["candidates"][2]["moves"][0]["quantity"],D(400))
    def test_conservation_and_no_mutation(self):
        snapshot=self.d["snapshot"]
        original=copy.deepcopy(snapshot)
        s=replay_snapshot(snapshot,self.moves())
        self.assertEqual(snapshot,original)
        self.assertEqual(s["data"]["stock"]["MP-RES"]["excluded"],snapshot["data"]["stock"]["MP-RES"]["excluded"]-400)
        self.assertEqual(s["data"]["stock"]["MP-RES"]["physical"],snapshot["data"]["stock"]["MP-RES"]["physical"])
        self.assertNotEqual(s["profile_hash"],snapshot["profile_hash"])
    def test_arrival_and_original_expiry(self):
        s=replay_snapshot(self.d["snapshot"],self.moves())
        a=supply_evaluate(s,"weekdays",self.d["routes"],self.d["calendar"])
        self.assertEqual(a["original_plan"]["inventory"]["MP-RES"]["days"][0]["transfer_receipts"],0)
        self.assertEqual(a["original_plan"]["inventory"]["MP-RES"]["days"][1]["transfer_receipts"],400)
        for screen in a["screens"].values():
            event=next(e for e in screen["lot_events"]["MP-RES"] if e["origin"]=="transfer_receipts" and e["type"]=="receipt")
            self.assertEqual(event["date"],"2027-01-05")
            self.assertEqual(event["expiry"],"2027-04-30")
            self.assertEqual(event["quantity"],400)
            self.assertFalse(any(x["id"]=="transfer/T400" for x in screen["purchase_scenario"]))
    def test_protected_source_and_joint_limit(self):
        raw=copy.deepcopy(self.raw)
        raw["source_policies"][0]["retained_quantity"]=300
        with self.assertRaises(ConfigurationError):
            parse(self.p,self.d["snapshot"],raw)
        raw=copy.deepcopy(self.raw)
        m=copy.deepcopy(raw["alternatives"][1]["moves"][0])
        m["id"]="T401"
        raw["alternatives"][1]["moves"].append(m)
        with self.assertRaises(ConfigurationError):
            parse(self.p,self.d["snapshot"],raw)
    def test_blocked_source_rejected(self):
        raw=copy.deepcopy(self.raw)
        loc=raw["source_policies"][0]["location"]
        raw["source_policies"][0]["releasable_lots"]={loc+"/L002":100}
        with self.assertRaises(ConfigurationError):
            parse(self.p,self.d["snapshot"],raw)
    def test_invalid_destination_and_late_arrival(self):
        for field,value in (("destination",self.raw["source_policies"][0]["location"]),("lead_days",120),("quantity",0),("unit_cost",-1)):
            raw=copy.deepcopy(self.raw)
            raw["alternatives"][0]["moves"][0][field]=value
            with self.subTest(field=field),self.assertRaises(ConfigurationError):
                parse(self.p,self.d["snapshot"],raw)
    def test_cost_separate_and_no_purchase_double_count(self):
        r=evaluate(self.p,self.d,self.raw)
        m=r["candidates"][2]["screens"]["new_purchases_only"]
        self.assertEqual(m["transfer_cost"],D(220))
        self.assertEqual(m["new_included_cost"],m["purchase_included_before_transfer_cost"]+220)
        self.assertTrue(m["transfer_events"])
    def test_unknown_cost_not_zero(self):
        raw=copy.deepcopy(self.raw)
        raw["reference_costs"]={}
        r=evaluate(self.p,self.d,raw)
        self.assertFalse(r["candidates"][0]["screens"]["new_purchases_only"]["eligible"])
        self.assertIsNone(r["candidates"][0]["screens"]["new_purchases_only"]["new_target_cost"])

if __name__=="__main__":
    unittest.main()
