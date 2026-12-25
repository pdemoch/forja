import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from strategy_demo import build_strategy
from synchronization import Registry,make_extractor,summary
from active_workspace import load
from normalizer import ConfigurationError

class ActiveWorkspaceTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root=Path(t.name)
        self.db=self.root/"source.sqlite"
        self.p=build_strategy("empresa_a",self.db)
        self.reg=Registry(self.root/"registry","empresa_a")
        self.entries=[{"kind":"calendar","item":"LINHA01","day":"2027-01-08","value":D(0),"reason":"Parada","updated_at":"2026-12-25T00:00:00+00:00"}]
    def publish(self):
        r=self.reg.sync(self.p,make_extractor("sqlite",self.p,self.db),entries=self.entries)
        self.assertEqual(r["status"],"published",r)
        return r["version_id"]
    def read(self,**kwargs):
        return load(self.root/"registry","empresa_a",**kwargs)
    def test_archived_complements_replayed(self):
        ref=self.publish()
        w=self.read()
        self.assertEqual(w["version"],ref)
        self.assertEqual(w["data"]["calendar"]["LINHA01","2027-01-08"],0)
        self.assertFalse(w["stale"])
        self.assertEqual(self.read()["data"],w["data"])
    def test_no_active_no_demo_fallback(self):
        with self.assertRaises(ConfigurationError):
            self.read()
    def test_tampered_archive_blocks_even_if_stale_allowed(self):
        ref=self.publish()
        (self.reg.version_path(ref)/"local_inputs.json").write_text("{}",encoding="utf-8")
        self.assertFalse(self.reg.status()["integrity_ok"])
        with self.assertRaises(ConfigurationError):
            self.read(allow_stale=True)
    def test_failed_refresh_blocks_unless_explicit(self):
        ref=self.publish()
        def broken(dest):
            raise RuntimeError("failure")
        self.reg.sync(self.p,broken)
        with self.assertRaises(ConfigurationError):
            self.read()
        w=self.read(allow_stale=True)
        self.assertEqual(w["version"],ref)
        self.assertTrue(w["stale"])
    def test_company_isolation(self):
        self.publish()
        with self.assertRaises(ConfigurationError):
            load(self.root/"registry","empresa_b")
if __name__=="__main__":
    unittest.main()
