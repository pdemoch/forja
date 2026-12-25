import copy
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from normalizer import ConfigurationError
from pipeline import run_pipeline, complete
from strategy_demo import build_strategy
from dynamic_safety import empirical_buffer, propose, preview
from dynamic_safety_demo import inputs

class DynamicSafetyTests(unittest.TestCase):
    def setUp(self):
        self.s = {"company_id": "X", "snapshot_date": "2027-01-04",
                  "horizon_end": "2027-04-03", "profile_hash": "fixture",
                  "planning_strategy": "MTS", "data": {"products": {
                      "PA-A": {"kind": "finished", "planning_enabled": True,
                               "unit": "UN", "safety_stock": D(5)}}}}
        self.history, self.policy = inputs(self.s)

    def test_nonoverlap_positive_errors(self):
        r = empirical_buffer([D(i) for i in range(100)], 3, 12, 90, "naive")
        self.assertEqual(r["errors"], [D(6)]*12)
        self.assertEqual(r["buffer"], D(6))
        self.assertEqual(r["rank"], 11)

    def test_nearest_rank(self):
        # Triangular numbers: successive one-day naive errors 1..10.
        v = [D(0)]*28 + [D(i*(i+1)//2) for i in range(1,11)]
        r = empirical_buffer(v, 1, 10, 90, "naive")
        self.assertEqual(r["errors"], [D(i) for i in range(1,11)])
        self.assertEqual(r["buffer"], D(9))
        self.assertEqual(r["rank"],9)

    def test_no_reduction_and_no_negative_buffer(self):
        self.s["data"]["products"]["PA-A"]["safety_stock"] = D(1000)
        r = propose(self.s, self.history, self.policy)["items"]["PA-A"]
        self.assertEqual(r["empirical_buffer"], D(60))
        self.assertEqual(r["proposed"], D(1000))
        self.assertEqual(empirical_buffer([D(100-i) for i in range(80)], 2, 10, 99, "naive")["buffer"], 0)

    def test_scope_and_mto_rejected(self):
        for key, value in (("company_id", "other"), ("profile_hash", "other"), ("as_of", "2027-01-05")):
            with self.subTest(key=key), self.assertRaises(ConfigurationError):
                propose(self.s, self.history, {**self.policy, key: value})
        with self.assertRaises(ConfigurationError):
            propose({**self.s, "planning_strategy": "MTO"}, self.history, self.policy)

    def test_insufficient_or_censored_history_rejected(self):
        raw = copy.deepcopy(self.history)
        raw["demand_basis"] = "invoiced_sales"
        with self.assertRaises(ConfigurationError):
            propose(self.s, raw, self.policy)
        self.policy["items"]["PA-A"]["protection_days"] = 90
        with self.assertRaises(ConfigurationError):
            propose(self.s, self.history, self.policy)

    def test_invalid_policy(self):
        for key, val in (("percentile", 100), ("sample_windows", 9), ("method", "unknown"), ("protection_days", True)):
            p = copy.deepcopy(self.policy)
            p["items"]["PA-A"][key] = val
            with self.subTest(key=key), self.assertRaises(ConfigurationError):
                propose(self.s, self.history, p)

    def test_repeatable_and_immutable(self):
        before = copy.deepcopy((self.s, self.history, self.policy))
        a = propose(self.s, self.history, self.policy)
        self.assertEqual(a, propose(self.s, self.history, self.policy))
        self.assertEqual(a["items"]["PA-A"]["proposed"], D(60))
        self.assertEqual(before, (self.s, self.history, self.policy))

    def test_pipeline_preview_preserves_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp)/"a.sqlite"
            profile = build_strategy("empresa_a", db)
            data = run_pipeline(profile, db)
            self.assertTrue(complete(data))
            self.assertEqual(data["snapshot"]["planning_strategy"], "MTS")
            before = copy.deepcopy(data)
            original = db.read_bytes()
            h, p = inputs(data["snapshot"])
            result = preview(data, h, p)
            self.assertEqual(result["status"], "simulation_only")
            self.assertNotEqual(result["simulation_hash"],data["snapshot"]["profile_hash"])
            self.assertEqual(result["simulation_hash"],result["analysis"]["original_plan"]["profile_hash"])
            self.assertEqual(len(result["analysis"]["screens"]), 4)
            target = result["policy"]["items"]["PA-A"]["proposed"]
            self.assertEqual(result["analysis"]["original_plan"]["inventory"]["PA-A"]["safety_stock"], target)
            changed = result["analysis"]["scenario_snapshot"]["data"]
            for key in ("sales", "forecast", "demand", "production", "confirmed_receipts"):
                self.assertEqual(changed[key], data["snapshot"]["data"][key])
            self.assertEqual(before, data)
            self.assertEqual(original, db.read_bytes())

if __name__ == "__main__":
    unittest.main()
