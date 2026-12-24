import copy
import json
import unittest
from decimal import Decimal
from decision_center import load_company
from normalizer import ROOT,ConfigurationError
from optimization import optimize,dominates,frontier
from supply_scenarios import reuse_pending
from reschedule import no_worse,passed

class OptimizationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def run_opt(self,d,shifts=None,limit=20):
        return optimize(d["snapshot"],d["profile"]["planning_schedule"]["day_basis"],d["routes"],d["calendar"],shifts,limit)

    def test_confirmation_never_anticipates(self):
        n=reuse_pending(self.a["snapshot"],"weekdays",allow_advance=False)
        self.assertTrue(n["allocations"])
        self.assertTrue(all(r["due"]==r["original_due"] for r in n["allocations"]))
        self.assertTrue(all(r["action"]=="negotiate_confirmation" for r in n["allocations"]))

    def test_daily_integrated_candidates_and_immutable_snapshot(self):
        before=copy.deepcopy(self.a)
        result=self.run_opt(self.a)
        self.assertEqual(len(result["candidates"]),12)
        self.assertEqual(len({r["id"] for r in result["candidates"]}),12)
        self.assertTrue(result["pareto_ids"])
        self.assertEqual(self.a,before)
        base=next(r for r in result["candidates"] if r["id"]==result["baseline_id"])
        self.assertEqual(base["screen"],self.a["analysis"]["screens"]["confirmed_only"])
        self.assertFalse(base["conditional"])
        self.assertFalse(base["new_purchase_actions"])
        self.assertTrue(all(not a["confirmed"] for r in result["candidates"] for a in r["negotiation_actions"]))
        for r in result["candidates"]:
            self.assertTrue(all(x["allocated_minutes"]<=x["available_minutes"] for x in r["screen"]["capacity"]))
            self.assertTrue(all(not x["id"].startswith(("existing/","planned/")) for x in r["moves"]))

    def test_recovery_never_worsens_parent_scenario(self):
        result=self.run_opt(self.b)
        by_id={r["id"]:r for r in result["candidates"]}
        for r in result["candidates"]:
            if r["mode"]=="recovered":
                prior=by_id[r["id"].rsplit("/",1)[0]+"/fixed"]
                self.assertTrue(no_worse(prior["screen"],r["screen"]))
                self.assertTrue(passed(prior["screen"])<=passed(r["screen"]))
                self.assertEqual(prior["metrics"]["new_assumed"],r["metrics"]["new_assumed"])

    def test_pareto_never_uses_mixed_quantity_sum(self):
        def c(id,backlog,purchase):
            return {"id":id,"metrics":{"fixed_blocked":[],"new_assumed":purchase,"negotiated":{},"advance_quantity_days":{}},
                    "screen":{"inventory":[{"date":"2027-01-04","commercial_backlog":backlog}]}}
        a=c("a",{"PA-A":0,"PA-B":2},{"MP-RES":10})
        b=c("b",{"PA-A":2,"PA-B":0},{"MP-RES":0})
        worse=c("c",{"PA-A":1,"PA-B":2},{"MP-RES":10})
        self.assertFalse(dominates(a,b))
        self.assertFalse(dominates(b,a))
        self.assertTrue(dominates(a,worse))
        self.assertEqual(frontier([a,b,worse]),["a","b"])

    def test_zero_budget_preserves_fixed_alternatives(self):
        r=self.run_opt(self.a,limit=0)
        self.assertEqual(r["total_trials"],0)
        self.assertTrue(all(not c["moves"] for c in r["candidates"]))
        with self.assertRaises(ConfigurationError):
            self.run_opt(self.a,limit=-1)

    def test_hourly_integrated_search(self):
        rows=json.loads((ROOT/"turnos_demo.json").read_text(encoding="utf-8"))
        result=self.run_opt(self.b,rows,limit=5)
        self.assertEqual(result["timing_mode"],"hourly")
        self.assertEqual(len(result["candidates"]),12)
        for r in result["candidates"]:
            self.assertEqual(r["screen"]["timing_mode"],"hourly")
            self.assertLessEqual(r["trials"],5)
            self.assertTrue(all(op.get("start_time") is not None for job in r["screen"]["orders"] for op in job.get("operations",[])))

if __name__=="__main__":
    unittest.main()
