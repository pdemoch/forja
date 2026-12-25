import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from fiscal_sources_demo import build_demo
from pipeline import run_pipeline,complete
from connectors import create_bundle,import_bundle,open_snapshot,digest
from economic_portfolio import evaluate
from normalizer import ConfigurationError

class FiscalSourceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.db=self.root/"a.sqlite"
        self.p,self.fin,self.pol,self.sup,self.tr=build_demo("empresa_a",self.db)
    def test_mapped_economics(self):
        data=run_pipeline(self.p,self.db)
        self.assertTrue(complete(data))
        self.assertEqual(data["fiscal_extract"]["status"],"reconciled")
        report=evaluate(self.p,self.db,self.fin,self.pol,self.sup,self.tr)
        self.assertEqual(report["fiscal_reconciliation"]["title_count"],4)
    def test_bundle_and_readonly(self):
        before=digest(self.db)
        bundle=self.root/"bundle"
        create_bundle(self.p,self.db,bundle)
        dest=import_bundle(self.p,bundle,self.root/"import")
        p,db=open_snapshot(dest)
        data=run_pipeline(p,db)
        self.assertEqual(data["fiscal_extract"]["status"],"reconciled")
        self.assertEqual(digest(self.db),before)
        self.assertEqual(data["snapshot"]["data"]["mapped_fiscal_extract"],run_pipeline(self.p,self.db)["snapshot"]["data"]["mapped_fiscal_extract"])
    def test_missing_source_preserves_operational_blocks_economic(self):
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute("DROP TABLE MVP_FISCAL_TITLE_VIEW")
        data=run_pipeline(self.p,self.db)
        self.assertTrue(data["stages"]["materials"]["status"]=="calculated")
        self.assertEqual(data["fiscal_extract"]["status"],"blocked")
        with self.assertRaises(ConfigurationError):
            evaluate(self.p,self.db,self.fin,self.pol,self.sup,self.tr)
    def test_divergence_and_no_manual_fallback(self):
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute("UPDATE MVP_FISCAL_TITLE_VIEW SET F_FACE_AMOUNT='999' WHERE F_INSTALLMENT='01'")
        data=run_pipeline(self.p,self.db)
        self.assertEqual(data["fiscal_extract"]["status"],"blocked")
        with self.assertRaises(ConfigurationError):
            evaluate(self.p,self.db,self.fin,self.pol,self.sup,self.tr)
    def test_other_branch_and_deleted_ignored(self):
        with closing(sqlite3.connect(self.db)) as db,db:
            db.execute("INSERT INTO MVP_FISCAL_TITLE_VIEW SELECT F_TITLE_ID,F_INVOICE_ID,F_INSTALLMENT,F_DIRECTION,F_FACE_AMOUNT,F_SETTLED_AMOUNT,F_REDUCTIONS_AMOUNT,F_EXPECTED_DATE,F_SOURCE,'OTHER',' ' FROM MVP_FISCAL_TITLE_VIEW")
            db.execute("INSERT INTO MVP_FISCAL_TITLE_VIEW SELECT F_TITLE_ID,F_INVOICE_ID,F_INSTALLMENT,F_DIRECTION,F_FACE_AMOUNT,F_SETTLED_AMOUNT,F_REDUCTIONS_AMOUNT,F_EXPECTED_DATE,F_SOURCE,F_BRANCH,'*' FROM MVP_FISCAL_TITLE_VIEW WHERE F_BRANCH!='OTHER'")
        self.assertEqual(run_pipeline(self.p,self.db)["fiscal_extract"]["status"],"reconciled")
    def test_beta_and_no_mix(self):
        path=self.root/"b.sqlite"
        p,f,pol,s,t=build_demo("empresa_b",path)
        data=run_pipeline(p,path)
        self.assertEqual(data["fiscal_extract"]["status"],"reconciled")
        bad=copy.deepcopy(pol)
        bad["document_finance"]["fiscal_reconciliation"]=data["snapshot"]["data"]["mapped_fiscal_extract"]
        with self.assertRaises(ConfigurationError):
            evaluate(p,path,f,bad,s,t)
if __name__=="__main__":
    unittest.main()
