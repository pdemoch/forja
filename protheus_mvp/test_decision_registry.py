import copy
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from decision_registry_demo import build_demo
from normalizer import ConfigurationError

PW="ficticio-demo-123"

class DecisionRegistryTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d,self.reg,self.fin,self.pol=build_demo(Path(t.name))
    def publish(self,user="planner"):
        return self.d.publish(user,PW,self.fin,self.pol)
    def test_full_workflow_and_version(self):
        p=self.publish()
        self.assertTrue(p["frontier"])
        out=self.d.review("finance",PW,p["id"],"approved","Escolha fictícia",p["frontier"][0])
        r=self.d.read("planner",PW,p["id"])
        self.assertEqual(out["status"],"approved")
        self.assertEqual(r["fingerprint"],p["fingerprint"])
        self.assertEqual(r["proposal"]["version"],p["version"])
        self.assertEqual(r["review"]["reviewer"],"finance")
        self.assertEqual(r["proposal"]["inputs"]["finance"],self.fin)
        with self.assertRaises(ConfigurationError):
            self.d.review("finance",PW,p["id"],"rejected","Tentativa duplicada")
    def test_role_and_self_approval(self):
        with self.assertRaises(ConfigurationError):
            self.publish("viewer")
        p=self.publish("admin")
        with self.assertRaises(ConfigurationError):
            self.d.review("admin",PW,p["id"],"approved","Mesmo autor",p["frontier"][0])
        with self.assertRaises(ConfigurationError):
            self.d.read("viewer",PW,p["id"])
        with self.assertRaises(ConfigurationError):
            self.d.review("planner",PW,p["id"],"approved","Sem papel",p["frontier"][0])
    def test_approval_only_eligible_and_rejection(self):
        p=self.publish()
        with self.assertRaises(ConfigurationError):
            self.d.review("finance",PW,p["id"],"approved","Inexistente",9999)
        out=self.d.review("finance",PW,p["id"],"rejected","Não aceitar premissas")
        self.assertEqual(out["status"],"rejected")
    def test_tamper_blocks_read_and_review(self):
        p=self.publish()
        with closing(self.d.connect()) as db,db:
            db.execute("UPDATE proposals SET payload='{}' WHERE id=?",(p["id"],))
        with self.assertRaises(ConfigurationError):
            self.d.read("finance",PW,p["id"])
        with self.assertRaises(ConfigurationError):
            self.d.review("finance",PW,p["id"],"approved","Adulterado",p["frontier"][0])
    def test_failed_refresh_blocks_approval(self):
        p=self.publish()
        def fail(dest):
            raise RuntimeError("refresh failed")
        from active_workspace import load
        profile=load(self.reg.root.parent,"empresa_a")["profile"]
        self.reg.sync(profile,fail)
        with self.assertRaises(ConfigurationError):
            self.d.review("finance",PW,p["id"],"approved","Versão desatualizada",p["frontier"][0])
        self.assertEqual(self.d.read("finance",PW,p["id"])["status"],"proposed")
if __name__=="__main__":
    unittest.main()
