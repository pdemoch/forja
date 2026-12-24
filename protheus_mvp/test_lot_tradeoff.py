import copy
import unittest
from decimal import Decimal as D
from industrial_cases import cases
from lot_tradeoff import evaluate
from normalizer import ConfigurationError

class LotTradeoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw={x["id"]:x for x in cases()}
        cls.results={k:evaluate(x) for k,x in cls.raw.items()}
    def view(self,key,view="firm_only"):
        return self.results[key]["views"][view]
    def row(self,key,id,view="firm_only"):
        return next(x for x in self.view(key,view)["alternatives"] if x["id"]==id)
    def test_moq_can_destroy_value(self):
        r=self.row("alimentos_moq_perda","lote_minimo")
        self.assertEqual(r["expired_new"],D(80))
        self.assertEqual(r["expiry_book_cost"],D(800))
        self.assertEqual(r["disposal_cost"],D(160))
        self.assertEqual(r["economic_result"],D(-760))
        self.assertEqual(self.view("alimentos_moq_perda")["best_ids"],["fornecedor_fracionado"])
        self.assertEqual(self.row("alimentos_moq_perda","fornecedor_fracionado")["economic_result"],D(120))
    def test_no_buy_can_be_best(self):
        self.assertEqual(self.view("alimentos_sem_alternativa")["best_ids"],["no_action"])
    def test_customer_shelf_requirement(self):
        self.assertEqual(self.row("alimentos_shelf_cliente","curta_validade")["served_firm"],0)
        self.assertEqual(self.view("alimentos_shelf_cliente")["best_ids"],["validade_maior"])
    def test_mandatory_service_overrides_negative_result(self):
        v=self.view("farmacia_compromisso")
        self.assertEqual(v["best_ids"],["lote_minimo"])
        self.assertFalse(self.row("farmacia_compromisso","no_action")["eligible"])
        self.assertLess(self.row("farmacia_compromisso","lote_minimo")["economic_result"],0)
    def test_quarantine_and_late_receipt(self):
        q=self.row("farmacia_quarentena","no_action")
        self.assertEqual(q["blocked_qty"],100)
        self.assertEqual(q["served_firm"],0)
        self.assertEqual(self.view("farmacia_atraso")["status"],"no_option_meets_mandatory_service")
        self.assertEqual(self.view("farmacia_atraso")["best_ids"],[])
    def test_fefo_and_expiry_inclusive(self):
        r=self.row("quimica_fefo","no_action")
        self.assertEqual(r["consumption"][0]["lot"],"CURTO")
        self.assertEqual(r["consumption"][0]["quantity"],20)
        self.assertEqual(r["served_firm"],40)
        self.assertEqual(r["expired_opening"],0)
        self.assertEqual(r["ending_qty"],0)
    def test_forecast_changes_decision(self):
        self.assertEqual(self.view("quimica_previsao_incerta")["best_ids"],["no_action"])
        self.assertEqual(self.view("quimica_previsao_incerta","with_forecast")["best_ids"],["lote_minimo"])
    def test_opening_expiry_separated(self):
        r=self.row("quimica_vencido_abertura","novo")
        self.assertEqual(r["expired_opening"],40)
        self.assertEqual(r["expired_new"],0)
        self.assertEqual(r["expiry_book_cost"],400)
    def test_production_and_penalty(self):
        self.assertEqual(self.view("componentes_lote_producao")["best_ids"],["comprar_terceiro"])
        self.assertEqual(self.view("componentes_multa")["best_ids"],["lote_minimo"])
        self.assertEqual(self.row("componentes_multa","no_action")["penalty"],1200)
    def test_end_stock_not_automatically_waste(self):
        r=self.row("componentes_saldo_horizonte","lote_minimo")
        self.assertEqual(r["ending_qty"],80)
        self.assertEqual(r["ending_book_value"],800)
        self.assertEqual(r["expiry_book_cost"],0)
        self.assertEqual(r["new_commitment_reference"],1000)
        self.assertEqual(r["economic_result"],120)
    def test_invalid_contract_or_physical_constraint(self):
        raw=self.raw["alimentos_moq_perda"]
        for field,val in (("quantity",99),("arrival","2027-01-04"),("expiry","2027-01-04"),("unit_cost",None)):
            x=copy.deepcopy(raw)
            x["options"][0]["deliveries"][0][field]=val
            with self.subTest(field=field),self.assertRaises(ConfigurationError):
                evaluate(x)
        x=copy.deepcopy(raw)
        x["options"][0]["max_quantity"]=50
        with self.assertRaises(ConfigurationError):
            evaluate(x)
    def test_all_cases_deterministic_immutable_and_conserve(self):
        for key,x in self.raw.items():
            before=copy.deepcopy(x)
            self.assertEqual(evaluate(x),self.results[key])
            self.assertEqual(x,before)
            opening=sum(D(str(l["quantity"])) for l in x["opening_lots"] if l["quality"]=="released")
            for view in self.results[key]["views"].values():
                for row in view["alternatives"]:
                    self.assertEqual(opening+row["received"],row["served_firm"]+row["served_forecast"]+row["expired_opening"]+row["expired_new"]+row["ending_qty"])

if __name__=="__main__":
    unittest.main()
