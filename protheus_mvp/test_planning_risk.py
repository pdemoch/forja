import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from financial import demo_inputs
from dynamic_safety_demo import inputs
from safety_economics import evaluate
from supply_uncertainty import lead_times,weighted_risk
from planning_risk_demo import lead_inputs,stress_inputs
from normalizer import ConfigurationError

class PlanningRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        cls.d=run_pipeline(build_strategy("empresa_a",cls.db),cls.db)
        assert complete(cls.d)

    def setUp(self):
        self.s=self.d["snapshot"]
        self.h,self.p=inputs(self.s)
        self.econ={"source":"teste","minimum_cash":0,"max_candidates":8,"disposal":{},"supplier_payment_days":{}}
        self.fin=demo_inputs("empresa_a")
        self.w={"source":"teste","probabilities":{"normal":"0.8","atraso":"0.2"}}

    def test_lead_calendar_and_percentile(self):
        r=lead_times(self.s,lead_inputs(self.s))["groups"][0]
        self.assertEqual(r["mean_days"],2)
        self.assertEqual(r["p90_transit_days"],2)
        self.assertEqual(r["p90_positive_delay_days"],1)
        self.assertEqual(r["observed_late_fraction"],1)

    def test_small_sample_has_no_tail(self):
        raw=lead_inputs(self.s);raw["rows"]=raw["rows"][:3]
        self.assertIsNone(lead_times(self.s,raw)["groups"][0]["p90_transit_days"])

    def test_lead_duplicate_future_and_scope(self):
        for kind in range(3):
            raw=lead_inputs(self.s)
            if kind==0: raw["rows"].append(raw["rows"][0])
            if kind==1: raw["rows"][0]["received"]=self.s["snapshot_date"]
            if kind==2: raw["company_id"]="wrong"
            with self.subTest(kind=kind),self.assertRaises(ConfigurationError):
                lead_times(self.s,raw)

    def test_weight_contract(self):
        for p in ({"normal":1},{"normal":".5","atraso":".4"},{"normal":1,"atraso":0}):
            with self.subTest(p=p),self.assertRaises(ConfigurationError):
                weighted_risk(self.d,stress_inputs(self.s),{**self.w,"probabilities":p})

    def test_weighted_matches_independent_stress(self):
        from stress_testing import evaluate as stress
        raw=stress_inputs(self.s)
        actual=weighted_risk(self.d,raw,self.w)["scenarios"]
        ref=stress(self.d,raw)
        for name,row in actual.items():
            for sku,m in row["by_sku"].items():
                expected=sum(D(self.w["probabilities"][x["id"]])*x["screens"][name]["backlog"][sku]["end_backlog"] for x in ref["cases"])
                self.assertEqual(m["expected_end_backlog"],expected)
                self.assertTrue(0<=m["probability_end_backlog"]<=1)

    def test_joint_replay_immutable_and_bounded(self):
        before=copy.deepcopy(self.d); b=self.db.read_bytes()
        r=evaluate(self.d,self.h,[{"id":"p90","policy":self.p}],self.fin,self.econ)
        self.assertEqual(len(r["candidates"]),8)
        self.assertEqual(len({x["simulation_hash"] for x in r["candidates"]}),2)
        self.assertTrue(all(x["simulation_only"] for x in r["candidates"]))
        self.assertEqual(self.d,before)
        self.assertEqual(self.db.read_bytes(),b)
        self.assertTrue(all(x["id"] in {y["id"] for y in r["candidates"] if y["eligible"]} for x in [{"id":i} for i in r["frontier"]]))
        self.assertTrue(all("capital_cost" in x["axes"] for x in r["candidates"]))

    def test_candidate_budget_and_duplicate_id(self):
        with self.assertRaises(ConfigurationError):
            evaluate(self.d,self.h,[{"id":"p","policy":self.p}],self.fin,{**self.econ,"max_candidates":4})
        with self.assertRaises(ConfigurationError):
            evaluate(self.d,self.h,[{"id":"reference","policy":self.p}],self.fin,self.econ)

    def test_maximum_stock_gate(self):
        fin=copy.deepcopy(self.fin)
        fin["advanced"]["items"]["PA-A"]["max_stock"]=self.s["data"]["products"]["PA-A"]["safety_stock"]
        r=evaluate(self.d,self.h,[{"id":"p90","policy":self.p}],fin,self.econ)
        if r["candidates"][4]["safety"]["PA-A"]["increase"]>0:
            self.assertTrue(all(not c["eligible"] and any(x["type"]=="safety_above_maximum" for x in c["reasons"]) for c in r["candidates"][4:]))
        else:
            self.fail("Fixture deve aumentar segurança")

if __name__=="__main__":
    unittest.main()
