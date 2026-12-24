import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from complements import Store,changes_from_form
from decision_center import load_company,render
from local_routing import candidate,empty
from normalizer import ConfigurationError
from pipeline import run_pipeline
from strategy_demo import build_strategy

class LocalRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")

    def test_persistence_and_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"forja.sqlite"
            store=Store(path)
            state,change=candidate(self.a,empty(),"resource","LINHA02","Linha alternativa","save","Engenharia")
            store.save_routing("empresa_a",change)
            self.assertEqual(Store(path).read_routing("empresa_a"),state)
            self.assertEqual(store.read_routing("empresa_b"),empty())
            self.assertEqual(len(store.routing_audit("empresa_a")),1)

    def test_local_route_and_calendar_change_capacity(self):
        local,_=candidate(self.a,empty(),"resource","LINHA02","Linha alternativa","save","Engenharia")
        local,_=candidate(self.a,local,"route","PA-A","1;01;1;LINHA01;2;30\n1;01;2;LINHA02;2;30","save","Roteiro autorizado")
        d=load_company("empresa_a",local=local)
        self.assertEqual(d["route_origins"]["PA-A"],"Cadastro FORJA")
        self.assertIn("LINHA02",d["resources"])
        self.assertNotIn(("LINHA02","2027-01-08"),d["calendar"])
        entries=changes_from_form(d,"calendar","LINHA02","2027-01-08","","480","Turno","save")
        entries+=changes_from_form(d,"calendar","LINHA01","2027-01-08","","0","Parada","save")
        d=load_company("empresa_a",entries,local)
        result=d["analysis"]["screens"]["negotiation_and_residual_new"]
        op=next(r for r in result["orders"] if r["id"]=="planned/PL000101001")
        self.assertEqual(op["operations"][0]["resource"],"LINHA02")
        self.assertEqual(d["base_calendar"]["LINHA01","2027-01-08"],480)
        self.assertEqual(d["analysis"]["original_plan"],self.a["analysis"]["original_plan"])
        self.assertIn("Cadastro FORJA",render(d,"empresa_a","flow","confirmed_only","MP-RES"))

    def test_restore_original_route(self):
        state,change=candidate(self.a,empty(),"route","PA-A","1;01;1;LINHA01;3;30","save","Teste")
        with tempfile.TemporaryDirectory() as tmp:
            store=Store(Path(tmp)/"local.sqlite")
            store.save_routing("empresa_a",change)
            state,change=candidate(self.a,state,"route","PA-A","","restore","Retornar")
            store.save_routing("empresa_a",change)
            self.assertEqual(store.read_routing("empresa_a"),empty())
            self.assertEqual(len(store.routing_audit("empresa_a")),2)
        self.assertEqual(load_company("empresa_a",local=state)["routes"],self.a["routes"])

    def test_invalid_resource_and_ambiguous_route(self):
        for value in ("1;01;1;DESCONHECIDO;2;30","1;01;1;LINHA01;2;30\n1;02;2;LINHA01;2;30","1;01;1;LINHA01;0;30"):
            with self.subTest(value=value),self.assertRaises(ConfigurationError):
                candidate(self.a,empty(),"route","PA-A",value,"save","Teste")

    def test_missing_source_can_be_covered_gradually(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.sqlite"
            p=build_strategy("empresa_a",path)
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("DROP TABLE SG2")
                db.execute("DROP TABLE MVP_CALENDAR")
            before=path.read_bytes()
            d=run_pipeline(p,path)
            self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
            state=empty()
            for resource in ("LINHA01","MISTURA01"):
                state,_=candidate(d,state,"resource",resource,resource,"save","Cadastro local")
            for sku,resource,minutes,setup in (("PA-A","LINHA01",2,30),("PA-B","LINHA01",3,20),("PI-BASE","MISTURA01",1,15)):
                state,_=candidate(d,state,"route",sku,f"1;01;1;{resource};{minutes};{setup}","save","Cadastro local")
            d=run_pipeline(p,path,local=state)
            self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
            entries=[]
            for resource in ("LINHA01","MISTURA01"):
                entries+=changes_from_form(d,"calendar",resource,"2027-01-04","2027-04-03","480","Calendário teste","save")
            d=run_pipeline(p,path,entries,state)
            self.assertEqual(d["stages"]["capacity"]["status"],"calculated")
            self.assertEqual(d["stages"]["source"]["status"],"partial")
            self.assertEqual(path.read_bytes(),before)

    def test_forms(self):
        page=render(self.a,"empresa_a","complements","confirmed_only","MP-RES",token="test")
        self.assertIn("Salvar recurso",page)
        self.assertIn("Salvar roteiro completo",page)
        self.assertIn("Voltar ao roteiro de origem",page)

if __name__=="__main__":
    unittest.main()
