import unittest
from decision_center import load_company,render
from process_flow import STEPS,readiness,trace
from oracle import answer

class FlowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_readiness_not_real_homologation(self):
        a=readiness(self.a)
        self.assertEqual(set(a),{x[0] for x in STEPS})
        self.assertEqual(a["recursos"][0],"limitado")
        self.assertEqual(a["ordens"][0],"limitado")

    def test_mts_virtual_and_firm_commitment(self):
        rows=trace(self.a,"confirmed_only")
        planned=next(r for r in rows if r["id"]=="planned/PL000101001")
        self.assertEqual(planned["resource"],"LINHA01")
        self.assertEqual({r["sku"]:r["quantity"] for r in planned["materials"]},{"PI-BASE":200,"MP-EMB":100})
        existing=next(r for r in rows if r["id"]=="existing/OP000101001")
        self.assertEqual({r["sku"]:r["quantity"] for r in existing["materials"]},{"PI-BASE":40,"MP-EMB":20})
        self.assertTrue(all("SD4" in r["source"] for r in existing["materials"]))

    def test_mto_no_master_orders(self):
        self.assertFalse(any(r["origin"]=="planned" for r in trace(self.b,"confirmed_only")))

    def test_page_and_oracle(self):
        page=render(self.a,"empresa_a","flow","confirmed_only","MP-RES")
        for label in ("Antes de rodar o planejamento","Onde cada produto é fabricado","G2_LINHAPR","Acompanhe cada OP","PL000101001"):
            self.assertIn(label,page)
        self.assertEqual(answer(self.a,"confirmed_only","PA-A","Qual o roteiro de PA-A?")[2],"linhas")
        self.assertEqual(answer(self.a,"confirmed_only","MP-RES","Qual o fluxo de OPs?")[2],"fluxo")

if __name__=="__main__":
    unittest.main()
