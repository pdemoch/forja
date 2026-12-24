import tempfile
import unittest
from pathlib import Path
from complements import Store, changes_from_form, merge
from decision_center import load_company, render
from normalizer import ConfigurationError

class ComplementTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_persistence_isolation_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"local.sqlite"
            store=Store(path)
            changes=changes_from_form(self.a,"calendar","LINHA01","2027-01-12","","0","Manutenção","save")
            store.save("empresa_a",changes)
            self.assertEqual(Store(path).read("empresa_a")[0]["value"],0)
            self.assertEqual(store.read("empresa_b"),[])
            restore=changes_from_form(self.a,"calendar","LINHA01","2027-01-12","","","Fim da manutenção","restore")
            store.save("empresa_a",restore)
            self.assertEqual(store.read("empresa_a"),[])
            self.assertEqual(len(store.audit("empresa_a")),2)

    def test_calendar_recalculates_and_preserves_base(self):
        changes=changes_from_form(self.a,"calendar","LINHA01","2027-01-12","","0","Parada","save")
        data=load_company("empresa_a",merge([],changes))
        self.assertEqual(data["calendar"]["LINHA01","2027-01-12"],0)
        self.assertEqual(data["base_calendar"]["LINHA01","2027-01-12"],480)
        self.assertEqual(self.a["calendar"]["LINHA01","2027-01-12"],480)
        screen=data["analysis"]["screens"]["negotiation_and_residual_new"]
        self.assertTrue(any(o["status"]=="blocked" and any(r["type"]=="capacity_shortage" for r in o["reasons"]) for o in screen["orders"]))

    def test_forecast_mts_and_mto(self):
        for company,base in (("empresa_a",self.a),("empresa_b",self.b)):
            changes=changes_from_form(base,"forecast","PA-A","2027-02-12","","999","Revisão","save")
            data=load_company(company,changes)
            self.assertEqual(data["forecast"]["PA-A","2027-02-12"],999)
            demand=data["snapshot"]["data"]["demand"]
            self.assertEqual(any(r["sku"]=="PA-A" and r["due"]=="2027-02-12" and r["quantity"]==999 for r in demand),company=="empresa_a")
            self.assertEqual(data["base_forecast"]["PA-A","2027-02-12"],190)

    def test_invalid_values(self):
        for value in ("-1","1441","1.5"):
            with self.assertRaises(ConfigurationError):
                changes_from_form(self.a,"calendar","LINHA01","2027-01-12","",value,"Teste","save")
        with self.assertRaises(ConfigurationError):
            changes_from_form(self.a,"forecast","MP-RES","2027-01-12","","1","Teste","save")

    def test_page_and_manual(self):
        page=render(self.a,"empresa_a","complements","confirmed_only","MP-RES",token="test")
        self.assertIn("Salvar valor da FORJA",page)
        self.assertIn("Voltar à origem",page)
        self.assertIn("Minutos utilizados",page)
        self.assertIn("MATA780",render(self.a,"empresa_a","manual","confirmed_only","MP-RES"))

if __name__=="__main__":
    unittest.main()
