import copy
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from connectors import create_bundle,import_bundle,open_snapshot,layout
from strategy_demo import build_strategy
from normalizer import normalize,ConfigurationError
from pipeline import run_pipeline,complete

class ConnectorTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.source=self.root/"source.sqlite"
        self.profile=build_strategy("empresa_a",self.source)

    def roundtrip(self):
        bundle=self.root/"bundle"
        work=self.root/"work"
        create_bundle(self.profile,self.source,bundle)
        import_bundle(self.profile,bundle,work)
        return open_snapshot(work)

    def test_roundtrip_preserves_calculation_and_source(self):
        before=self.source.read_bytes()
        original=run_pipeline(self.profile,self.source)
        p,db=self.roundtrip()
        result=run_pipeline(p,db)
        self.assertTrue(complete(result))
        self.assertEqual(original["snapshot"]["data"],result["snapshot"]["data"])
        self.assertEqual(original["analysis"]["new_purchase_comparison"],result["analysis"]["new_purchase_comparison"])
        self.assertEqual(original["analysis"]["screens"],result["analysis"]["screens"])
        self.assertEqual(before,self.source.read_bytes())
        self.assertEqual(p["source"]["kind"],"mapped_snapshot")

    def test_missing_source_is_not_empty_table(self):
        with closing(sqlite3.connect(self.source)) as db,db:
            db.execute("DROP TABLE SG2")
        p,db=self.roundtrip()
        r=run_pipeline(p,db)
        self.assertEqual(r["stages"]["materials"]["status"],"calculated")
        self.assertEqual(r["stages"]["capacity"]["status"],"blocked")

    def test_mapped_physical_names(self):
        with closing(sqlite3.connect(self.source)) as db,db:
            db.execute("ALTER TABLE SB2 RENAME TO ESTOQUE_CUSTOM")
            db.execute("ALTER TABLE ESTOQUE_CUSTOM RENAME COLUMN B2_QATU TO SALDO_FISICO")
        self.profile["tables"]["SB2"]["source"]="ESTOQUE_CUSTOM"
        self.profile["tables"]["SB2"]["fields"]["B2_QATU"]="SALDO_FISICO"
        p,db=self.roundtrip()
        self.assertEqual(normalize(p,db)["data"],normalize(self.profile,self.source)["data"])

    def test_modified_csv_rejected(self):
        bundle=self.root/"bundle"
        create_bundle(self.profile,self.source,bundle)
        with (bundle/"SB2.csv").open("a",encoding="utf-8") as f:
            f.write("alterado\n")
        with self.assertRaises(ConfigurationError):
            import_bundle(self.profile,bundle,self.root/"work")
        self.assertFalse((self.root/"work").exists())

    def test_company_isolation_and_no_overwrite(self):
        bundle=self.root/"bundle"
        create_bundle(self.profile,self.source,bundle)
        p=copy.deepcopy(self.profile)
        p["company_id"]="outra"
        with self.assertRaises(ConfigurationError):
            import_bundle(p,bundle,self.root/"work")
        with self.assertRaises(FileExistsError):
            create_bundle(self.profile,self.source,bundle)
        import_bundle(self.profile,bundle,self.root/"work")
        with self.assertRaises(FileExistsError):
            import_bundle(self.profile,bundle,self.root/"work")

    def test_modified_work_copy_rejected(self):
        p,db=self.roundtrip()
        with closing(sqlite3.connect(db)) as connection,connection:
            connection.execute("DELETE FROM SB2")
        with self.assertRaises(ConfigurationError):
            open_snapshot(self.root/"work")

    def test_zero_rows_distinct_from_missing(self):
        with closing(sqlite3.connect(self.source)) as db,db:
            db.execute("DELETE FROM SD1")
        manifest=create_bundle(self.profile,self.source,self.root/"bundle")
        self.assertEqual(manifest["tables"]["SD1"]["status"],"available")
        self.assertEqual(manifest["tables"]["SD1"]["rows"],0)

if __name__=="__main__":
    unittest.main()
