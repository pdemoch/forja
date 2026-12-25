import copy
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from sx3_demo import build_demo
from orchestrator import run,route,RunLog
from normalizer import ConfigurationError

class OrchestratorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.data,cls.raw=build_demo("empresa_a",cls.root/"a.sqlite")
    def ask(self,question="estoque MP-RES",**kw):
        role=kw.pop("role","admin")
        return run(self.data,"demo","negotiation_and_residual_new",question,role,**kw)
    def test_routing_and_explicit_tasks(self):
        self.assertIn("mapping",route("B2_QATU"))
        r=self.ask("estoque e compras MP-RES",tasks=["stock","purchases"])
        self.assertEqual([x["specialist"] for x in r["agents"]],["stock","purchases"])
        self.assertTrue(all(x["facts"] for x in r["agents"]))
    def test_one_call_never_hides_warnings(self):
        calls=[]
        def fake(payload):
            calls.append(payload)
            q=json.loads(payload["messages"][1]["content"])
            return {"done":True,"message":{"content":json.dumps({"fact_ids":[q["facts"][0]["id"]]})},"prompt_eval_count":20,"eval_count":5}
        r=self.ask(tasks=["stock","financial","risk"],model="qwen-local",requester=fake)
        self.assertEqual(len(calls),1)
        self.assertEqual(len(r["highlights"]),1)
        self.assertEqual([x["status"] for x in r["agents"]],["calculated","missing_inputs","missing_inputs"])
        self.assertTrue(r["agents"][2]["warnings"])
    def test_roles_and_scope(self):
        r=self.ask(role="viewer",tasks=["stock","financial","mapping","dictionary"])
        self.assertEqual([x["status"] for x in r["agents"][1:]],["denied","denied","denied"])
        with self.assertRaises(ConfigurationError):
            self.ask(role="viewer",dictionary_raw=self.raw)
        with self.assertRaises(ConfigurationError):
            self.ask(role="viewer",finance_raw={})
    def test_dictionary_link_and_stale_rejection(self):
        r=self.ask("SX3 B1_COD",tasks=["dictionary"],dictionary_raw=self.raw)
        self.assertEqual(r["agents"][0]["status"],"calculated")
        self.assertTrue(r["agents"][0]["fingerprint"])
        bad=copy.deepcopy(self.raw);bad["version"]="old"
        r=self.ask(tasks=["stock","dictionary"],dictionary_raw=bad)
        self.assertEqual(r["agents"][1]["status"],"blocked")
        self.assertTrue(r["agents"][0]["facts"])
        self.assertFalse(r["agents"][1]["facts"])
    def test_invalid_plan(self):
        for tasks in (["sql"],["stock","stock"],["approve"]):
            with self.assertRaises(ConfigurationError):
                self.ask(tasks=tasks)
    def test_model_invalid_ids_fallback(self):
        def fake(payload):
            return {"done":True,"message":{"content":'{"fact_ids":["invented"]}'}}
        r=self.ask(tasks=["stock"],model="qwen-local",requester=fake)
        self.assertEqual(r["metrics"]["status"],"fallback_local_model")
        self.assertTrue(r["agents"][0]["facts"])
    def test_no_mutation_and_reproducible_evidence(self):
        before=copy.deepcopy(self.data)
        r=self.ask(tasks=["stock","production","quality"])
        self.assertEqual(r,self.ask(tasks=["stock","production","quality"]))
        self.assertEqual(self.data,before)
        ids=[f["id"] for a in r["agents"] for f in a["facts"]]
        self.assertEqual(len(ids),len(set(ids)))
    def test_telemetry_without_question_or_facts(self):
        r=self.ask(tasks=["stock"])
        path=self.root/"runs.sqlite"
        log=RunLog(path)
        log.record({"user":"alice","company":"empresa_a"},r)
        with closing(sqlite3.connect(path)) as db:
            row=db.execute("SELECT user,company,version,evidence_sha256 FROM runs").fetchone()
            self.assertEqual(row,("alice","empresa_a","demo",r["evidence_sha256"]))
            columns={x[1] for x in db.execute("PRAGMA table_info(runs)")}
            self.assertNotIn("question",columns)
            self.assertNotIn("facts",columns)
        with self.assertRaises(ConfigurationError):
            log.record({"user":"alice","company":"empresa_b"},r)
if __name__=="__main__":
    unittest.main()
