import copy
import unittest
from decimal import Decimal
from decision_center import load_company,render
from financial import demo_inputs,evaluate_financial
from financial_advanced import evaluate_screen,assumptions,review_values
from normalizer import ConfigurationError

D=Decimal

class FinancialAdvancedTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=load_company("empresa_a")

    def test_daily_carrying_cost_and_excess(self):
        screen={"inventory":[{"date":"2027-01-04","stock":{"X":D(10)}},{"date":"2027-01-05","stock":{"X":D(20)}}]}
        params={"X":{"stock_unit_cost":D(100),"source":"Custo"}}
        policy={"annual_capital_rate":D(".365"),"capital_rate_source":"Taxa","items":{"X":{"max_stock":D(12),"storage_unit_day":D(".1"),"source":"Política"}}}
        r=evaluate_screen(screen,params,policy)
        self.assertEqual(r["capital_cost"]["value"],D(3))
        self.assertEqual(r["storage_cost"]["value"],D(3))
        self.assertEqual(r["average_excess"]["value"],D(400))
        self.assertEqual(r["ending_excess"]["value"],D(800))

    def test_real_fixture_cost_delta(self):
        r=evaluate_financial(self.data,demo_inputs("empresa_a"))
        a=r["advanced"]
        delta=r["comparison"]["average_stock_change_vs_buy_only"]
        expected=-delta*D(90)*D(".15")/D(365)
        self.assertAlmostEqual(a["reductions_vs_buy_only"]["capital_cost"],expected,places=10)
        self.assertGreaterEqual(a["current_excess"]["value"],D(5000))
        self.assertIsNone(r["actual_recorded"])

    def test_missing_limit_and_rate_inputs_not_zero(self):
        raw=demo_inputs("empresa_a")
        del raw["advanced"]["items"]["MP-EXC"]
        a=evaluate_financial(self.data,raw)["advanced"]
        self.assertIsNone(a["current_excess"]["value"])
        self.assertIsNone(a["scenarios"]["confirmed_only"]["storage_cost"]["value"])
        self.assertIsNotNone(a["scenarios"]["confirmed_only"]["capital_cost"]["value"])
        raw["advanced"]["annual_capital_rate"]="15"
        with self.assertRaises(ConfigurationError):
            evaluate_financial(self.data,raw)

    def test_invalid_policy_and_unit(self):
        for key,value in (("max_stock",0),("unit","UN"),("storage_unit_day",-1)):
            raw=demo_inputs("empresa_a")
            raw["advanced"]["items"]["MP-RES"][key]=value
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                evaluate_financial(self.data,raw)

    def test_optional_advanced_no_default(self):
        raw=demo_inputs("empresa_a")
        del raw["advanced"]
        self.assertIsNone(evaluate_financial(self.data,raw)["advanced"])

    def test_individual_order_valuation(self):
        row={"id":"PC1","sku":"X","kind":"purchase","remaining":D(5),"action":"review_close_surplus",
             "due":"2027-01-04","suggested_due":None,"reason":"Revisar"}
        p={"X":{"purchase_unit_cost":D(7),"source":"Cotação"}}
        self.assertEqual(review_values([row],p)[0]["valuation"]["value"],D(35))
        self.assertIsNone(review_values([row],{})[0]["valuation"]["value"])
        self.assertIsNone(review_values(None,p))

    def test_reject_non_daily_projection(self):
        screen={"inventory":[{"date":"2027-01-04","stock":{"X":D(10)}},{"date":"2027-01-06","stock":{"X":D(20)}}]}
        with self.assertRaises(ConfigurationError):
            evaluate_screen(screen,{},{"annual_capital_rate":D(".1"),"capital_rate_source":"Teste","items":{}})

    def test_ui_and_immutability(self):
        raw=demo_inputs("empresa_a")
        before=copy.deepcopy(raw)
        data=copy.deepcopy(self.data)
        evaluate_financial(data,raw)
        self.assertEqual(data,self.data)
        self.assertEqual(raw,before)
        self.assertIn("Capital imobilizado e custos no horizonte",render(data,"empresa_a","financial","confirmed_only","MP-RES"))

if __name__=="__main__":
    unittest.main()
