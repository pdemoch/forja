import copy
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from decision_registry_demo import build_demo
from premises_registry import Premises
from normalizer import ConfigurationError

PW="ficticio-demo-123"

class PremisesTests(unittest.TestCase):
    def setUp(self):
        t=tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d,self.reg,self.fin,self.pol=build_demo(Path(t.name))
        self.p=Premises(self.d.root,"empresa_a")
        self.version=self.reg.status()["active"]["id"]
        self.inputs={"finance":self.fin,"policy":self.pol}
    def publish(self,previous=None,inputs=None,user="admin"):
        return self.p.publish(self.d.access.path,user,PW,self.version,previous,self.inputs if inputs is None else inputs,"Premissa fictícia")
    def test_publish_read_and_compare_and_swap(self):
        a=self.publish()
        c=self.p.current(self.version)
        self.assertEqual(c["premises_ref"],{"id":a["id"],"fingerprint":a["fingerprint"]})
        with self.assertRaises(ConfigurationError):
            self.publish()
        b=self.publish(a["id"])
        self.assertNotEqual(a["id"],b["id"])
        with self.assertRaises(ConfigurationError):
            self.p.current(self.version,c["premises_ref"])
        self.assertEqual(self.p.historical(self.d.access.path,"admin",PW,a["id"])["fingerprint"],a["fingerprint"])
    def test_validation_failure_preserves_active(self):
        a=self.publish()
        invalid=copy.deepcopy(self.inputs);invalid["policy"]["minimum_cash"]=-1
        with self.assertRaises(ConfigurationError):
            self.publish(a["id"],invalid)
        self.assertEqual(self.p.status()["active"]["id"],a["id"])
    def test_role_scope_and_version(self):
        with self.assertRaises(ConfigurationError):
            self.publish(user="planner")
        with self.assertRaises(ConfigurationError):
            self.p.publish(self.d.access.path,"admin",PW,"0"*32,None,self.inputs,"Teste")
        a=self.publish()
        with self.assertRaises(ConfigurationError):
            self.p.current("0"*32)
        with self.assertRaises(ConfigurationError):
            Premises(self.d.root,"empresa_b").historical(self.d.access.path,"admin",PW,a["id"])
    def test_tamper_rejected(self):
        a=self.publish()
        with closing(self.p.connect()) as db,db:
            db.execute("UPDATE revisions SET payload='{}' WHERE id=?",(a["id"],))
        with self.assertRaises(ConfigurationError):
            self.p.current(self.version)
    def test_proposal_revision_and_supersession(self):
        a=self.publish()
        ref={"id":a["id"],"fingerprint":a["fingerprint"]}
        proposal=self.d.publish("planner",PW,self.fin,self.pol,expected_version=self.version,premises_ref=ref)
        self.assertTrue(proposal["frontier"])
        self.assertEqual(self.d.read("finance",PW,proposal["id"])["proposal"]["premises_ref"],ref)
        self.publish(a["id"])
        with self.assertRaises(ConfigurationError):
            self.d.review("finance",PW,proposal["id"],"approved","Revisão antiga",proposal["frontier"][0])
    def test_proposal_mismatched_input_rejected(self):
        a=self.publish()
        fin=copy.deepcopy(self.fin);fin["cashflow"]["opening_cash"]+=1
        with self.assertRaises(ConfigurationError):
            self.d.publish("planner",PW,fin,self.pol,expected_version=self.version,premises_ref={"id":a["id"],"fingerprint":a["fingerprint"]})
if __name__=="__main__":
    unittest.main()
