import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from offline_backup import backup,verify,restore,MANIFEST
from normalizer import ConfigurationError

class OfflineBackupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name);self.src=self.root/"state";self.src.mkdir()
        (self.src/"registry").mkdir()
        (self.src/"empty").mkdir()
        with closing(sqlite3.connect(self.src/"registry"/"data.sqlite")) as db,db:
            db.execute("CREATE TABLE t(x)")
            db.execute("INSERT INTO t VALUES (42)")
        (self.src/"settings.json").write_text("{}",encoding="utf-8")
        self.b=self.root/"backup";self.out=self.root/"restore"

    def test_roundtrip(self):
        doc=backup(self.src,self.b,True)
        self.assertEqual(doc,verify(self.b))
        self.assertEqual(restore(self.b,self.out)["files"],2)
        self.assertTrue((self.out/"empty").is_dir())
        self.assertFalse((self.out/MANIFEST).exists())
        with closing(sqlite3.connect(self.out/"registry"/"data.sqlite")) as db:
            self.assertEqual(db.execute("SELECT x FROM t").fetchone(),(42,))

    def test_offline_required(self):
        with self.assertRaises(ConfigurationError): backup(self.src,self.b)
        self.assertFalse(self.b.exists())

    def test_no_overwrite_or_nested_destination(self):
        with self.assertRaises(ConfigurationError): backup(self.src,self.src/"nested",True)
        backup(self.src,self.b,True)
        with self.assertRaises(ConfigurationError): backup(self.src,self.b,True)
        with self.assertRaises(ConfigurationError): restore(self.b,self.src)
        self.assertEqual(verify(self.b)["format"],1)

    def test_tamper_and_extra_files(self):
        backup(self.src,self.b,True)
        (self.b/"extra").write_text("unexpected")
        with self.assertRaises(ConfigurationError): verify(self.b)
        (self.b/"extra").unlink()
        (self.b/"settings.json").write_text("changed")
        with self.assertRaises(ConfigurationError): restore(self.b,self.out)
        self.assertFalse(self.out.exists())

    def test_manifest_traversal_rejected(self):
        backup(self.src,self.b,True)
        p=self.b/MANIFEST
        doc=json.loads(p.read_text(encoding="utf-8"))
        doc["files"]["../outside"]=doc["files"]["settings.json"]
        p.write_text(json.dumps(doc),encoding="utf-8")
        with self.assertRaises(ConfigurationError): restore(self.b,self.out)
        self.assertFalse(self.out.exists())

    def test_sqlite_sidecar_rejected(self):
        (self.src/"registry"/"data.sqlite-wal").touch()
        with self.assertRaises(ConfigurationError): backup(self.src,self.b,True)
        self.assertFalse(self.b.exists())

if __name__=="__main__":
    unittest.main()
