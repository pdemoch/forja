import copy
import unittest
from decimal import Decimal as D
from decision_center import load_company,render
from financial import evaluate_financial,demo_inputs
from surplus import removal_cap,review_replay,options
from normalizer import ConfigurationError

class SurplusTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_joint_replay_and_quotes(self):
        for company,data in (("empresa_a",self.a),("empresa_b",self.b)):
            r=evaluate_financial(data,demo_inputs(company))["surplus"]
            self.assertEqual(r["joint_status"],"passed")
            self.assertEqual(r["checked_reference_value"],D(5000))
            row=next(x for x in r["candidates"] if x["sku"]=="MP-EXC")
            self.assertEqual(row["quantity_checked"],D(1000))
            self.assertEqual(row["checked_value"],D(5000))
            opts={x["action"]:x for x in row["alternatives"]}
            self.assertEqual(opts["sale"]["net_cash_estimate"],D(2800))
            self.assertEqual(opts["sale"]["net_vs_book"],D(-2200))
            self.assertEqual(opts["supplier_return"]["quantity"],D(500))
            self.assertEqual(opts["supplier_return"]["net_cash_estimate"],D(1950))
            self.assertEqual(opts["disposal"]["net_cash_estimate"],D(-500))

    def test_never_remove_excluded_and_protect_commitments(self):
        s=copy.deepcopy(self.a["snapshot"])
        s["data"]["stock"]["MP-EXC"]["reported_commitment"]=D(900)
        cap,bounds=removal_cap(s,self.a["analysis"],"MP-EXC",D(0))
        self.assertEqual(cap,D(100))
        self.assertEqual(bounds["uncommitted"],D(100))
        r=evaluate_financial(self.a,demo_inputs("empresa_a"))["surplus"]
        for x in r["candidates"]:
            self.assertLessEqual(x["quantity_checked"],x["physical"])

    def test_policy_missing_blocks_removal(self):
        raw=demo_inputs("empresa_a")
        del raw["advanced"]["items"]["MP-EXC"]
        r=evaluate_financial(self.a,raw)["surplus"]
        x=next(x for x in r["candidates"] if x["sku"]=="MP-EXC")
        self.assertEqual(x["status"],"policy_missing")
        self.assertIsNone(x["excess"])
        self.assertEqual(x["quantity_checked"],0)

    def test_missing_cost_is_not_zero(self):
        raw=demo_inputs("empresa_a")
        raw["items"]["MP-EXC"]["stock_unit_cost"]=None
        r=evaluate_financial(self.a,raw)["surplus"]
        self.assertIsNone(r["checked_reference_value"])
        x=next(x for x in r["candidates"] if x["sku"]=="MP-EXC")
        self.assertEqual(x["quantity_checked"],1000)
        self.assertIsNone(x["alternatives"][0]["net_vs_book"])

    def test_replay_rejects_deterioration(self):
        before=self.a["analysis"]
        after=copy.deepcopy(before)
        after["screens"]["confirmed_only"]["inventory"][0]["commercial_backlog"]["PA-A"]+=D(1)
        self.assertTrue(any("atendimento pior" in x for x in review_replay(before,after,self.a["snapshot"])))
        after=copy.deepcopy(before)
        after["original_plan"]["proposals"][0]["quantity"]+=D(1)
        self.assertTrue(any("necessidades propostas alteradas" in x for x in review_replay(before,after,self.a["snapshot"])))

    def test_quote_validation(self):
        raw=demo_inputs("empresa_a")["surplus_options"]
        for key,val in (("unit","UN"),("max_quantity",-1),("action","unknown")):
            r=copy.deepcopy(raw)
            r["MP-EXC"][0][key]=val
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                options(r,self.a["snapshot"])
        r=copy.deepcopy(raw)
        r["MP-EXC"].append(r["MP-EXC"][0])
        with self.assertRaises(ConfigurationError):
            options(r,self.a["snapshot"])

    def test_no_quotes_no_assumed_cash(self):
        raw=demo_inputs("empresa_a")
        baseline=evaluate_financial(self.a,raw)
        del raw["surplus_options"]
        r=evaluate_financial(self.a,raw)
        self.assertEqual(r["cashflow"],baseline["cashflow"])
        self.assertTrue(all(not x["alternatives"] for x in r["surplus"]["candidates"]))
        self.assertEqual(r["surplus"]["checked_reference_value"],D(5000))

    def test_ui_and_immutability(self):
        d=copy.deepcopy(self.a)
        raw=demo_inputs("empresa_a")
        before=copy.deepcopy(raw)
        evaluate_financial(d,raw)
        self.assertEqual(d,self.a)
        self.assertEqual(raw,before)
        self.assertIn("Tratamento de estoque excedente",render(d,"empresa_a","financial","confirmed_only","MP-RES"))

if __name__=="__main__":
    unittest.main()
