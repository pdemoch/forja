import copy
import unittest
from decimal import Decimal
from cashflow import historical,fulfillments,inputs,cash_scenario
from financial import demo_inputs,evaluate_financial
from decision_center import load_company,render
from normalizer import ConfigurationError

D=Decimal

class CashflowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_historical_formula_and_credit_purchases(self):
        h=historical(demo_inputs("empresa_a")["cashflow"]["historical"],"2027-01-04")
        self.assertEqual(h["days"],31)
        self.assertEqual(h["values"],{"PME":D(20),"PMP":D(20),"PMR":D(10),"CCC":D(10)})
        raw=demo_inputs("empresa_a")["cashflow"]["historical"]
        raw["credit_purchases"]=0
        h=historical(raw,"2027-01-04")
        self.assertIsNone(h["values"]["PMP"])
        self.assertIsNone(h["values"]["CCC"])

    def test_fifo_firm_then_forecast_and_no_double_count(self):
        s={"snapshot_date":"2027-01-04","horizon_end":"2027-01-06","data":{"products":{"A":{}},
           "demand":[{"sku":"A","due":"2027-01-04","orders":D(5),"quantity":D(8)},
                     {"sku":"A","due":"2027-01-05","orders":D(3),"quantity":D(3)}]}}
        screen={"inventory":[{"date":"2027-01-04","commercial_backlog":{"A":D(4)}},
                             {"date":"2027-01-05","commercial_backlog":{"A":D(4)}},
                             {"date":"2027-01-06","commercial_backlog":{"A":D(0)}}]}
        r=fulfillments(s,screen)
        self.assertEqual(sum(x["quantity"] for x in r if x["kind"]=="firm_sales"),8)
        self.assertEqual(sum(x["quantity"] for x in r if x["kind"]=="forecast_sales"),3)
        self.assertEqual(r[0]["quantity"],4)
        self.assertEqual(r[0]["kind"],"firm_sales")
        self.assertEqual(r[1]["quantity"],1)
        self.assertEqual(r[1]["date"],"2027-01-05")

    def test_fixture_negotiated_and_new_payments_not_double_counted(self):
        r=evaluate_financial(self.a,demo_inputs("empresa_a"))["cashflow"]
        a=r["scenarios"]["new_purchases_only"]
        b=r["scenarios"]["negotiation_and_residual_new"]
        self.assertTrue(a["primary_complete"])
        self.assertTrue(b["primary_complete"])
        def total(x):
            return sum((e["amount"] for e in x["events"] if e["kind"] in ("confirmed_purchase","negotiated_purchase","new_purchase")),D(0))
        self.assertEqual(total(a),16100)
        self.assertEqual(total(b),16100)
        self.assertEqual(sum(e["amount"] for e in b["events"] if e["kind"]=="negotiated_purchase"),5000)
        self.assertTrue(all(e["date"]>=e["operational_date"] for e in b["events"] if "operational_date" in e))

    def test_forecast_not_firm_cash(self):
        a=evaluate_financial(self.a,demo_inputs("empresa_a"))["cashflow"]["scenarios"]["negotiation_and_residual_new"]
        b=evaluate_financial(self.b,demo_inputs("empresa_b"))["cashflow"]["scenarios"]["negotiation_and_residual_new"]
        self.assertTrue(any(e["kind"]=="forecast_sales" for e in a["events"]))
        self.assertFalse(any(e["kind"]=="forecast_sales" for e in b["events"]))
        self.assertEqual(b["net_with_forecast"],b["net_firm"])
        self.assertEqual(a["net_with_forecast"]-a["net_firm"],a["forecast_receipts"])

    def test_cash_tails_and_opening_funding(self):
        a=evaluate_financial(self.a,demo_inputs("empresa_a"))["cashflow"]["scenarios"]["negotiation_and_residual_new"]
        self.assertEqual(len(a["daily"]),90)
        self.assertEqual(a["net_firm"],a["daily"][-1]["known_net_firm"])
        self.assertEqual(a["additional_funding_firm"],max(D(0),a["minimum_opening_funding_firm"]-2000))
        self.assertEqual(sum(e["amount"] for e in a["events"] if e["direction"]=="out"),a["payments"]+a["after_horizon"]["out"])

    def test_missing_terms_and_opening_unknown(self):
        raw=demo_inputs("empresa_a")
        del raw["cashflow"]["items"]["MP-RES"]["purchase_days"]
        raw["cashflow"]["opening_events"]=None
        r=evaluate_financial(self.a,raw)["cashflow"]["scenarios"]["negotiation_and_residual_new"]
        self.assertFalse(r["primary_complete"])
        self.assertIsNone(r["net_firm"])
        self.assertIsNone(r["daily"][-1]["firm_cash_balance"])
        self.assertTrue(any("purchase_days" in m["fields"] for m in r["missing"]))

    def test_terms_units_and_duplicate_titles(self):
        raw=demo_inputs("empresa_a")["cashflow"]
        for key,value in (("purchase_days",-1),("unit","UN")):
            copyraw=copy.deepcopy(raw)
            copyraw["items"]["MP-RES"][key]=value
            with self.assertRaises(ConfigurationError):
                inputs(copyraw,self.a["snapshot"])
        row={"id":"T1","due":"2027-01-05","direction":"out","amount":50,"source":"Teste"}
        raw["opening_events"]=[row,row]
        with self.assertRaises(ConfigurationError):
            inputs(raw,self.a["snapshot"])

    def test_no_assumptions_and_page(self):
        raw=demo_inputs("empresa_a")
        del raw["cashflow"]
        self.assertIsNone(evaluate_financial(self.a,raw)["cashflow"])
        self.assertIn("Fluxo de caixa operacional projetado",render(self.a,"empresa_a","financial","confirmed_only","MP-RES"))
        self.assertIn("Ciclo de conversão de caixa histórico",render(self.a,"empresa_a","financial","confirmed_only","MP-RES"))

if __name__=="__main__":
    unittest.main()
