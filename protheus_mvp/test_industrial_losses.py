import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from industrial_loss_demo import build_demo
from industrial_losses import evaluate
from financial import demo_inputs,evaluate_financial
from normalizer import ConfigurationError

class IndustrialLossTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.fixtures={}
        for company in ("empresa_a","empresa_b"):
            cls.fixtures[company]=build_demo(company,Path(tmp.name)/(company+".sqlite"))
        cls.data,cls.raw=cls.fixtures["empresa_a"]
    def test_both_branches_and_variance(self):
        for data,raw in self.fixtures.values():
            r=evaluate(data,raw)
            self.assertTrue(r["orders"])
            for x in r["orders"]:
                self.assertEqual(x["quantities"]["scrap"],10)
                self.assertEqual(x["axes"]["material_usage"],100*len(x["materials"]))
                self.assertEqual(x["axes"]["material_price"],(2*x["quantities"]["good"]+10)*len(x["materials"]))
                self.assertEqual(x["axes"]["ordinary_conversion"],20)
                self.assertEqual(x["variance"],sum(x["axes"].values()))
                self.assertEqual(x["variance"],x["actual_cost"]-x["standard_cost"])
            self.assertEqual(r["net_variance"],sum(r["axes"].values()))
            self.assertFalse(r["roi_eligible"])
    def test_output_and_rework_balance(self):
        for k in ("started","rework_recovered","first_pass_good"):
            raw=copy.deepcopy(self.raw)
            raw["orders"][0]["quantities"][k]=999
            with self.subTest(k=k),self.assertRaises(ConfigurationError):
                evaluate(self.data,raw)
    def test_unreconciled_order_rejected(self):
        raw=copy.deepcopy(self.raw)
        raw["orders"][0]["op_id"]="OP000201001"
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
    def test_duplicate_evidence_and_order(self):
        raw=copy.deepcopy(self.raw)
        raw["orders"][0]["conversion"]["evidence"]=raw["orders"][0]["evidence"]
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
        raw=copy.deepcopy(self.raw)
        raw["orders"].append(copy.deepcopy(raw["orders"][0]))
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
    def test_missing_material_or_overlap(self):
        for k in ("materials_complete_attested","no_overlap_attested"):
            raw=copy.deepcopy(self.raw)
            row=raw["orders"][0]
            (row if k=="materials_complete_attested" else row["conversion"])[k]=False
            with self.assertRaises(ConfigurationError):
                evaluate(self.data,raw)
    def test_standard_date_and_company(self):
        raw=copy.deepcopy(self.raw)
        raw["orders"][0]["baseline_approved_on"]="2027-01-04"
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
        raw=copy.deepcopy(self.raw)
        raw["company_id"]="empresa_b"
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
    def test_signed_favorable_variance(self):
        raw=copy.deepcopy(self.raw)
        row=raw["orders"][0]
        for material in row["materials"]:
            material["actual_cost"]=1
        r=evaluate(self.data,raw)
        self.assertLess(r["orders"][0]["variance"],0)
        self.assertLess(r["favorable_order_variances"],0)
    def test_coverage_not_full_when_missing(self):
        raw=copy.deepcopy(self.raw)
        raw["orders"]=[]
        r=evaluate(self.data,raw)
        self.assertEqual(r["coverage"],"partial_sample")
        self.assertTrue(r["uncovered_orders"])
        raw["scope_complete"]=True
        with self.assertRaises(ConfigurationError):
            evaluate(self.data,raw)
    def test_financial_report_keeps_actual_losses_separate(self):
        raw=demo_inputs("empresa_a")
        raw["industrial_losses"]=self.raw
        before=copy.deepcopy(self.data)
        r=evaluate_financial(self.data,raw)
        self.assertIsNone(r["actual_recorded"])
        self.assertIsNotNone(r["industrial_loss_audit"])
        self.assertEqual(self.data,before)
        del raw["industrial_losses"]
        self.assertIsNone(evaluate_financial(self.data,raw)["industrial_loss_audit"])
if __name__=="__main__":
    unittest.main()
