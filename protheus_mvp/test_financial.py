import copy
import unittest
from decimal import Decimal
from decision_center import load_company,render
from financial import demo_inputs,evaluate_financial,validate_inputs,value_amounts
from normalizer import ConfigurationError

class FinancialTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_demo_a_and_b(self):
        for company,d,old,new in (("empresa_a",self.a,15600,10600),("empresa_b",self.b,5200,200)):
            r=evaluate_financial(d,demo_inputs(company))
            self.assertEqual(r["scenarios"]["new_purchases_only"]["new_purchase"]["value"],old)
            self.assertEqual(r["scenarios"]["negotiation_and_residual_new"]["new_purchase"]["value"],new)
            self.assertEqual(r["comparison"]["new_purchase_avoidance_vs_buy_only"],5000)
            self.assertEqual(r["scenarios"]["negotiation_and_residual_new"]["margin_risk"]["value"],0)
            self.assertIsNone(r["actual_recorded"])

    def test_alpha_risk_not_loss(self):
        r=evaluate_financial(self.a,demo_inputs("empresa_a"))
        base=r["scenarios"]["confirmed_only"]
        self.assertEqual(base["revenue_risk"]["value"],16450)
        self.assertEqual(base["margin_risk"]["value"],5750)
        self.assertEqual(r["comparison"]["margin_risk_reduction_vs_confirmed"],5750)

    def test_missing_cost_never_zero_or_total(self):
        raw=demo_inputs("empresa_a")
        raw["items"]["MP-RES"]["purchase_unit_cost"]=None
        r=evaluate_financial(self.a,raw)
        self.assertIsNone(r["comparison"]["new_purchase_avoidance_vs_buy_only"])
        m=r["scenarios"]["new_purchases_only"]["new_purchase"]
        self.assertIsNone(m["value"])
        self.assertEqual(m["known_subtotal"],600)
        self.assertEqual(m["missing"][0]["sku"],"MP-RES")

    def test_units_company_and_date(self):
        for field,value in (("company_id","empresa_b"),("as_of","2027-01-05"),("currency","USD")):
            raw=demo_inputs("empresa_a")
            raw[field]=value
            with self.assertRaises(ConfigurationError):
                validate_inputs(raw,self.a["snapshot"])
        raw=demo_inputs("empresa_a")
        raw["items"]["MP-RES"]["unit"]="UN"
        with self.assertRaises(ConfigurationError):
            validate_inputs(raw,self.a["snapshot"])

    def test_recorded_losses_separate(self):
        raw=demo_inputs("empresa_a")
        raw["loss_period_start"]="2026-12-01"
        row={"id":"DOC-1","date":"2026-12-20","category":"purchase","amount":"100.50","evidence":"Documento fictício","source":"Teste"}
        raw["recorded_losses"]=[row]
        r=evaluate_financial(self.a,raw)
        self.assertEqual(r["actual_recorded"]["total"],Decimal("100.50"))
        self.assertEqual(r["comparison"]["new_purchase_avoidance_vs_buy_only"],5000)
        raw["recorded_losses"].append(row)
        with self.assertRaises(ConfigurationError):
            evaluate_financial(self.a,raw)

    def test_input_immutable(self):
        raw=demo_inputs("empresa_a")
        prior=copy.deepcopy(raw)
        data=copy.deepcopy(self.a)
        evaluate_financial(data,raw)
        self.assertEqual(data,self.a)
        self.assertEqual(raw,prior)

    def test_financial_page(self):
        page=render(self.a,"empresa_a","financial","confirmed_only","MP-RES")
        for label in ("Impacto financeiro","valores fictícios","R$ 5.000,00","Não informadas","Antes e depois"):
            self.assertIn(label,page)

if __name__=="__main__":
    unittest.main()
