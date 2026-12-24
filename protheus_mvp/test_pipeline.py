import tempfile
import sqlite3
import unittest
from pathlib import Path
from contextlib import closing

from strategy_demo import build_strategy
from pipeline import run_pipeline, inspect_sources, complete
from decision_center import render
from normalizer import ConfigurationError

class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"fixture.sqlite"
        self.profile=build_strategy("empresa_a",self.path)

    def sql(self,statement):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute(statement)

    def run_data(self):
        return run_pipeline(self.profile,self.path)

    def test_full_pipeline(self):
        d=self.run_data()
        self.assertTrue(complete(d))
        self.assertEqual(len(d["analysis"]["screens"]),4)
        self.assertEqual(d["analysis"]["new_purchase_comparison"][1]["sku"],"MP-RES")
        self.assertIn("Diagnóstico dos dados",render(d,"empresa_a","diagnostic","confirmed_only","MP-RES"))

    def test_missing_route_table_does_not_block_materials(self):
        self.sql("DROP TABLE SG2")
        d=self.run_data()
        self.assertEqual(d["stages"]["materials"]["status"],"calculated")
        self.assertEqual(d["stages"]["capacity"]["status"],"blocked")
        self.assertEqual(d["stages"]["history"]["status"],"calculated")
        self.assertNotIn("screens",d["analysis"])
        self.assertEqual(d["stages"]["orders"]["status"],"partial")
        page=render(d,"empresa_a","overview","confirmed_only","MP-RES")
        self.assertIn("Materiais — cálculo disponível",page)
        self.assertIn("Bloqueado",page)

    def test_missing_calendar_does_not_block_mrp(self):
        self.sql("DROP TABLE MVP_CALENDAR")
        d=self.run_data()
        self.assertEqual(d["stages"]["materials"]["status"],"calculated")
        self.assertEqual(d["stages"]["capacity"]["status"],"blocked")

    def test_missing_history_does_not_block_capacity(self):
        self.sql("DROP TABLE SD1")
        d=self.run_data()
        self.assertEqual(d["stages"]["capacity"]["status"],"calculated")
        self.assertEqual(d["stages"]["history"]["status"],"blocked")
        self.assertIsNone(d["history"])

    def test_missing_stock_blocks_dependent_calculations(self):
        self.sql("DROP TABLE SB2")
        d=self.run_data()
        self.assertIsNone(d["analysis"])
        self.assertEqual(d["stages"]["normalization"]["status"],"blocked")
        self.assertEqual(d["stages"]["materials"]["status"],"not_run")
        self.assertIn("Diagnóstico dos dados",render(d,"empresa_a","overview","confirmed_only","MP-RES"))

    def test_diagnosis_checks_multiple_sources(self):
        self.sql("DROP TABLE SB2")
        self.sql("DROP TABLE SD1")
        rows=inspect_sources(self.profile,self.path)
        self.assertEqual({r["alias"] for r in rows if r["status"]=="blocked"},{"SB2","SD1"})

    def test_missing_database_not_created(self):
        path=Path(self.temp.name)/"missing.sqlite"
        d=run_pipeline(self.profile,path)
        self.assertEqual(d["stages"]["source"]["status"],"blocked")
        self.assertFalse(path.exists())

if __name__=="__main__":
    unittest.main()
