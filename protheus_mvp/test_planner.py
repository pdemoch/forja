import copy
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal
from datetime import date

from build_db import build
from normalizer import ConfigurationError,load_profile,normalize
from planner import plan,move_workdays,previous_workday

class PlannerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.temp.cleanup)
        cls.snapshots = {}
        for name in ("empresa_a","empresa_b"):
            path = Path(cls.temp.name)/(name+".sqlite")
            build(name,path)
            cls.snapshots[name] = normalize(load_profile(name),path)

    def calculate(self):
        return plan(self.snapshots["empresa_a"],"weekdays")

    def test_equivalence(self):
        a,b = self.calculate(),plan(self.snapshots["empresa_b"],"weekdays")
        self.assertEqual(a["proposals"],b["proposals"])
        self.assertEqual(a["inventory"],b["inventory"])
        self.assertEqual(a["alerts"],b["alerts"])

    def test_production_quantities_dates(self):
        result = self.calculate()
        rows = {(p["sku"],p["need_date"]):(p["quantity"],p["release_date"]) for p in result["proposals"] if p["kind"]=="manufacture"}
        self.assertEqual(rows,{
            ("PA-A","2027-01-11"):(100,"2027-01-08"),
            ("PA-B","2027-01-13"):(40,"2027-01-12"),
            ("PI-BASE","2027-01-08"):(200,"2027-01-07"),
            ("PI-BASE","2027-01-12"):(40,"2027-01-11"),
        })

    def test_purchase_quantities_dates_and_past_due(self):
        rows = {(p["sku"],p["need_date"]):p for p in self.calculate()["proposals"] if p["kind"]=="purchase"}
        expected = {
            ("MP-RES","2027-01-07"):(200,"2026-12-31"),
            ("MP-RES","2027-01-11"):(100,"2027-01-04"),
            ("MP-EMB","2027-01-08"):(100,"2027-01-05"),
            ("MP-EMB","2027-01-12"):(50,"2027-01-07"),
        }
        self.assertEqual({k:(p["quantity"],p["release_date"]) for k,p in rows.items()},expected)
        self.assertEqual(rows["MP-RES","2027-01-07"]["timing"],"past_due")
        self.assertEqual(rows["MP-RES","2027-01-07"]["earliest_receipt_if_started_now"],"2027-01-11")

    def test_scenarios_and_no_double_count(self):
        inv = self.calculate()["inventory"]
        self.assertEqual(inv["MP-RES"]["baseline_first_shortage"],None)
        self.assertEqual(inv["MP-RES"]["exposure_first_shortage"],"2027-01-07")
        self.assertEqual(inv["MP-RES"]["max_exposure_deficit"],210)
        self.assertEqual(inv["MP-EMB"]["exposure_first_shortage"],"2027-01-08")
        self.assertEqual(inv["MP-EMB"]["max_exposure_deficit"],110)
        self.assertEqual(inv["PI-BASE"]["days"][3]["existing_demand"],40)
        self.assertEqual(inv["PI-BASE"]["days"][3]["baseline"],0)
        self.assertEqual(inv["MP-EMB"]["days"][3]["existing_demand"],20)
        self.assertEqual(inv["MP-RES"]["days"][2]["confirmed_receipts"],50)
        self.assertTrue(all(r["ideal_first_shortage"] is None for r in inv.values()))
        self.assertEqual(inv["MP-EXC"]["days"][-1]["exposure"],1000)

    def test_overdue_supply_not_assumed(self):
        snapshot = copy.deepcopy(self.snapshots["empresa_a"])
        snapshot["data"]["confirmed_receipts"][0]["due"]="2027-01-03"
        result = plan(snapshot,"weekdays")
        self.assertTrue(any(a["type"]=="overdue_supply_excluded" for a in result["alerts"]))
        self.assertEqual(sum(r["confirmed_receipts"] for r in result["inventory"]["MP-RES"]["days"]),0)

    def test_bom_cycle_blocks(self):
        snapshot = copy.deepcopy(self.snapshots["empresa_a"])
        snapshot["data"]["bom"].append({"parent":"PI-BASE","component":"PA-A","quantity":Decimal(1),"valid_from":"2027-01-04","valid_to":"2027-02-02"})
        with self.assertRaisesRegex(ConfigurationError,"Ciclo"):
            plan(snapshot,"weekdays")

    def test_bom_overlap_blocks(self):
        snapshot = copy.deepcopy(self.snapshots["empresa_a"])
        snapshot["data"]["bom"].append(copy.deepcopy(snapshot["data"]["bom"][0]))
        with self.assertRaisesRegex(ConfigurationError,"sobrepostas"):
            plan(snapshot,"weekdays")

    def test_missing_bom_blocks(self):
        snapshot = copy.deepcopy(self.snapshots["empresa_a"])
        snapshot["data"]["bom"]=[r for r in snapshot["data"]["bom"] if r["parent"]!="PA-A"]
        with self.assertRaisesRegex(ConfigurationError,"Sem estrutura"):
            plan(snapshot,"weekdays")

    def test_date_policy(self):
        self.assertEqual(move_workdays(date(2027,1,11),-1,"weekdays"),date(2027,1,8))
        self.assertEqual(move_workdays(date(2027,1,11),-1,"calendar_days"),date(2027,1,10))
        self.assertEqual(previous_workday(date(2027,1,10),"weekdays"),date(2027,1,8))
        with self.assertRaises(ConfigurationError):
            plan(self.snapshots["empresa_a"],"unknown")

if __name__=="__main__":
    unittest.main()
