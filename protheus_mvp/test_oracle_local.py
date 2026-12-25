import json
import tempfile
import unittest
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline
from oracle_local import answer,retrieve,Memory
from local_access import Access
from normalizer import ConfigurationError

class OracleLocalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        path=cls.root/"a.sqlite"
        cls.data=run_pipeline(build_strategy("empresa_a",path),path)
    def ask(self,q,**kwargs):
        return answer(self.data,"negotiation_and_residual_new",q,**kwargs)
    def test_retrieval_official_sources(self):
        rows=retrieve("SB8 validade lote B8_DTVALID")
        self.assertTrue(any(x["id"]=="totvs-validade" for x in rows))
        self.assertTrue(all(x["source"] for x in rows))
    def test_grounded_stock_and_purchase(self):
        r=self.ask("estoque e compras MP-RES")
        self.assertEqual(r["sku"],"MP-RES")
        self.assertTrue(r["facts"])
        self.assertTrue(all(x["source"] for x in r["facts"]))
        self.assertEqual(r["metrics"]["calls"],0)
    def test_model_can_only_select_fact_ids(self):
        def fake(payload):
            q=json.loads(payload["messages"][1]["content"])
            return {"done":True,"message":{"content":json.dumps({"fact_ids":[q["facts"][0]["id"]]})},"prompt_eval_count":10,"eval_count":3}
        r=self.ask("estoque MP-RES",model="qwen-local",requester=fake)
        self.assertEqual(len(r["facts"]),1)
        self.assertEqual(r["metrics"]["output_tokens"],3)
    def test_invalid_model_output_falls_back(self):
        def fake(payload):
            return {"done":True,"message":{"content":'{"fact_ids":["invented"]}'}}
        r=self.ask("estoque MP-RES",model="qwen-local",requester=fake)
        self.assertEqual(r["metrics"]["status"],"fallback_local_model")
        self.assertTrue(r["facts"])
    def test_model_failure_no_invented_data(self):
        def fake(payload):
            raise OSError("server offline")
        r=self.ask("financeiro margem",model="qwen-local",requester=fake)
        self.assertTrue(any("não foram fornecidos" in x["text"] for x in r["facts"]))
    def test_unknown_sku_rejected(self):
        with self.assertRaises(ConfigurationError):
            self.ask("estoque",sku="BAD")
    def test_memory_scoped_by_user_company_version(self):
        m=Memory(self.root/"mem.sqlite")
        r=self.ask("estoque MP-RES")
        m.record("alice","empresa_a","v1",r)
        self.assertEqual(m.previous("alice","empresa_a","v1"),"MP-RES")
        self.assertIsNone(m.previous("bob","empresa_a","v1"))
        self.assertIsNone(m.previous("alice","empresa_b","v1"))
        self.assertIsNone(m.previous("alice","empresa_a","v2"))
    def test_access_scope_and_disable(self):
        a=Access(self.root/"access.sqlite",create=True)
        a.add_user("alice","senha-teste-123")
        a.grant("alice","empresa_a","viewer")
        self.assertEqual(a.authenticate("alice","senha-teste-123","empresa_a")["role"],"viewer")
        for company,password,roles in (("empresa_b","senha-teste-123",{"viewer"}),("empresa_a","errada",{"viewer"}),("empresa_a","senha-teste-123",{"finance"})):
            with self.assertRaises(ConfigurationError):
                a.authenticate("alice",password,company,roles)
        a.disable("alice")
        with self.assertRaises(ConfigurationError):
            a.authenticate("alice","senha-teste-123","empresa_a")
if __name__=="__main__":
    unittest.main()
