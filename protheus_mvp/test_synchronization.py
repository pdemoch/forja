import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal

from strategy_demo import build_strategy
from connectors import create_bundle,open_snapshot,read_json
from synchronization import Registry,make_extractor,changed_tables,local_inputs
from normalizer import ConfigurationError
from complements import Store

class SynchronizationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        self.source=self.root/"source.sqlite"
        self.profile=build_strategy("empresa_a",self.source)
        self.registry=Registry(self.root/"registry","empresa_a")

    def sync(self,**kwargs):
        return self.registry.sync(self.profile,make_extractor("sqlite",self.profile,self.source),**kwargs)

    def sql(self,query):
        with closing(sqlite3.connect(self.source)) as db,db:
            db.execute(query)

    def test_publish_and_unchanged(self):
        before=self.source.read_bytes()
        first=self.sync()
        self.assertEqual(first["status"],"published")
        second=self.sync()
        self.assertEqual(second["status"],"unchanged")
        self.assertEqual(first["version_id"],second["version_id"])
        state=self.registry.status()
        self.assertEqual(state["version_count"],1)
        self.assertTrue(state["integrity_ok"])
        self.assertFalse(state["stale"])
        self.assertEqual(self.source.read_bytes(),before)
        result=read_json(self.registry.version_path(first["version_id"])/"calculation.json")
        self.assertEqual(result["scenarios"]["negotiation_and_residual_new"]["blocked_orders"],0)

    def test_stock_change_recalculates_and_preserves_prior(self):
        first=self.sync()
        self.sql("UPDATE SB2 SET B2_QATU=B2_QATU+10 WHERE B2_COD='MP-RES' AND B2_LOCAL='02'")
        second=self.sync()
        self.assertEqual(second["status"],"published")
        self.assertNotEqual(first["version_id"],second["version_id"])
        self.assertEqual(second["changed_tables"],["SB2"])
        self.assertEqual(self.registry.status()["version_count"],2)
        open_snapshot(self.registry.version_path(first["version_id"]))

    def test_missing_required_source_retains_last_good(self):
        first=self.sync()
        self.sql("DROP TABLE SB2")
        failed=self.sync()
        self.assertEqual(failed["status"],"failed")
        self.assertEqual(failed["version_id"],first["version_id"])
        state=self.registry.status()
        self.assertTrue(state["stale"])
        self.assertTrue(state["integrity_ok"])
        self.assertEqual(state["version_count"],1)
        self.assertIn("normalization",failed["detail"])

    def test_optional_module_cannot_silently_downgrade(self):
        first=self.sync()
        self.sql("DROP TABLE SD1")
        failed=self.sync()
        self.assertEqual(failed["status"],"failed")
        self.assertEqual(failed["version_id"],first["version_id"])
        self.assertIn("history",failed["detail"])

    def test_material_only_initial_publication(self):
        self.sql("DROP TABLE SG2")
        failed=self.sync()
        self.assertEqual(failed["status"],"failed")
        self.assertIsNone(failed["version_id"])
        ok=self.sync(require_capacity=False)
        self.assertEqual(ok["status"],"published")
        state=self.registry.status()
        self.assertEqual(state["active"]["metadata"]["stage_status"]["capacity"],"blocked")

    def test_local_change_recalculates_without_source_change(self):
        first=self.sync()
        store=Store(self.root/"cadastros.sqlite")
        store.save("empresa_a",[{"kind":"calendar","item":"LINHA01","day":"2027-01-08","value":Decimal(0),"reason":"Parada"}])
        entries,local=local_inputs(store.path,"empresa_a")
        self.assertEqual(local_inputs(store.path,"empresa_b")[0],[])
        second=self.sync(entries=entries,local=local)
        self.assertEqual(second["status"],"published")
        self.assertNotEqual(first["version_id"],second["version_id"])
        self.assertEqual(second["changed_tables"],[])

    def test_extraction_failure_keeps_pointer_and_company_isolation(self):
        first=self.sync()
        def broken(dest):
            raise RuntimeError("sensitive")
        failed=self.registry.sync(self.profile,broken)
        self.assertEqual(failed["version_id"],first["version_id"])
        self.assertNotIn("sensitive",failed["detail"])
        other=Registry(self.root/"registry","empresa_b")
        self.assertIsNone(other.status()["active"])
        with self.assertRaises(ConfigurationError):
            other.sync(self.profile,broken)
        with self.assertRaises(ConfigurationError):
            Registry(self.root/"registry","../outside")

    def test_old_extraction_and_tampered_calculation(self):
        old=self.root/"oldbundle"
        create_bundle(self.profile,self.source,old)
        first=self.sync()
        failure=self.registry.sync(self.profile,make_extractor("bundle",self.profile,old))
        self.assertEqual(failure["status"],"failed")
        self.assertIn("anterior",failure["detail"])
        path=self.registry.version_path(first["version_id"])/"calculation.json"
        path.write_text("{}",encoding="utf-8")
        self.assertFalse(self.registry.status()["integrity_ok"])
        self.assertEqual(self.sync()["status"],"failed")

if __name__=="__main__":
    unittest.main()
