import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from normalizer import normalize,ConfigurationError
from strategy_demo import build_strategy
from constraints import read_capacity
from pipeline import run_pipeline
from route_sources import from_rows,resources
from routing import allocate
from decision_center import render
from oracle import answer

def row(op,resource,seq,priority):
    return {"G2_PRODUTO":"PA-A","G2_OPERAC":op,"G2_RECURSO":resource,"MVP_MIN_PER_UNIT":2,"MVP_SETUP_MIN":30,
            "MVP_SEQUENCE":seq,"MVP_PRIORITY":priority}

class RouteSourceTests(unittest.TestCase):
    def test_order_and_preference_not_database_order(self):
        r=from_rows([row("B","C",2,1),row("A","B",1,2),row("A","A",1,1)],{"PA-A":{}},"ordered_operations")
        self.assertEqual(resources(r),["A","B","C"])
        self.assertEqual([o["id"] for o in r["PA-A"]["operations"]],["A","B"])
        slots,errors=allocate(r["PA-A"],20,"2027-01-04","2027-01-06",
                             {("A","2027-01-04"):0,("B","2027-01-04"):100,("C","2027-01-05"):100},{})
        self.assertFalse(errors)
        self.assertEqual([x["resource"] for x in slots],["B","C"])

    def test_ambiguity_blocks(self):
        cases=[[row("A","A",1,1),row("A","B",1,1)],
               [row("A","A",1,1),row("B","B",1,2)],
               [row("A","A",1,1),row("A","B",2,1)],
               [row("A","A",1,1),row("A","A",1,2)],
               [row("A","A",0,1)],[row("A","A",1,1.5)]]
        for rows in cases:
            with self.subTest(rows=rows),self.assertRaises(ConfigurationError):
                from_rows(rows,{"PA-A":{}},"ordered_operations")

    def test_no_silent_conversion_in_simple_mode(self):
        with self.assertRaises(ConfigurationError):
            from_rows([row("A","A",1,1),row("A","B",1,2)],{"PA-A":{}},"single_operation")

    def test_mapped_source_and_pipeline(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.sqlite"
            profile=build_strategy("empresa_a",path)
            profile["routing_policy"]={"mode":"ordered_operations"}
            profile["tables"]["SG2"]["fields"].update(MVP_SEQUENCE="SEQ_LOCAL",MVP_PRIORITY="PRIOR_LOCAL")
            with closing(sqlite3.connect(path)) as db,db:
                db.execute("ALTER TABLE SG2 ADD COLUMN SEQ_LOCAL INTEGER DEFAULT 1")
                db.execute("ALTER TABLE SG2 ADD COLUMN PRIOR_LOCAL INTEGER DEFAULT 1")
                db.execute("INSERT INTO SG2 SELECT G2_FILIAL,G2_PRODUTO,G2_OPERAC,'LINHA02',MVP_MIN_PER_UNIT,MVP_SETUP_MIN,D_E_L_E_T_,999,1,2 FROM SG2 WHERE G2_PRODUTO='PA-A'")
                db.execute("INSERT INTO MVP_CALENDAR SELECT BRANCH,DAY,'LINHA02',AVAILABLE_MIN,D_E_L_E_T_,R_E_C_N_O_+10000 FROM MVP_CALENDAR WHERE RESOURCE='LINHA01'")
                db.execute("UPDATE MVP_CALENDAR SET AVAILABLE_MIN=0 WHERE RESOURCE='LINHA01' AND DAY='20270108'")
            before=path.read_bytes()
            snap=normalize(profile,path)
            routes,_=read_capacity(profile,path,snap)
            self.assertEqual(resources(routes),["LINHA01","LINHA02","MISTURA01"])
            data=run_pipeline(profile,path)
            self.assertEqual(data["stages"]["capacity"]["status"],"calculated")
            self.assertEqual(data["stages"]["source"]["status"],"calculated")
            screen=data["analysis"]["screens"]["negotiation_and_residual_new"]
            op=next(r for r in screen["orders"] if r["id"]=="planned/PL000101001")
            self.assertEqual(op["operations"][0]["resource"],"LINHA02")
            self.assertIn("LINHA02",render(data,"empresa_a","flow","negotiation_and_residual_new","MP-RES"))
            self.assertIn("LINHA02"," ".join(answer(data,"confirmed_only","PA-A","Qual o roteiro de PA-A?")[1]))
            self.assertEqual(path.read_bytes(),before)

    def test_missing_order_field_blocks_only_capacity(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.sqlite"
            profile=build_strategy("empresa_b",path)
            profile["routing_policy"]={"mode":"ordered_operations"}
            d=run_pipeline(profile,path)
            self.assertEqual(d["stages"]["materials"]["status"],"calculated")
            self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
            self.assertTrue(any(r["alias"]=="SG2" and r["status"]=="blocked" for r in d["sources"]))

if __name__=="__main__":
    unittest.main()
