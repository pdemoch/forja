import unittest
from decision_center import load_company,render
from manual import catalog,CHAPTERS
from oracle import answer

class ManualOracleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.a=load_company("empresa_a")
        cls.b=load_company("empresa_b")

    def test_required_fields_and_synthetic_origin(self):
        a=catalog(self.a["profile"])
        b=catalog(self.b["profile"])
        self.assertTrue(any(r[3]=="SC2.C2_QUANT" for r in a))
        self.assertTrue(any(r[3]=="SC2.MVP_STATUS" and "Fictício" in r[5] for r in a))
        self.assertTrue(any(r[3]=="SB1.B1_PE" for r in a))
        self.assertTrue(any(r[3]=="SBZ.BZ_PE" for r in b))

    def test_manual_warning(self):
        page=render(self.a,"empresa_a","manual","confirmed_only","MP-RES")
        self.assertIn("B2_QEMPPRE",page)
        self.assertIn("C2_TPOP",page)

    def test_oracle_uses_calculated_purchases(self):
        title,facts,key=answer(self.a,"confirmed_only","MP-RES","O que comprar MP-RES?")
        self.assertEqual(key,"compras")
        self.assertTrue(any("PC0002" in f for f in facts))
        self.assertIn(key,CHAPTERS)

    def test_oracle_refuses_unknown(self):
        title,facts,key=answer(self.a,"confirmed_only","MP-RES","Qual é a capital da França?")
        self.assertIn("não consigo",title)
        self.assertEqual(key,"inicio")

    def test_oracle_escapes_question(self):
        page=render(self.a,"empresa_a","oracle","confirmed_only","MP-RES","<script>alert(1)</script>")
        self.assertNotIn("<script>alert(1)</script>",page)
        self.assertIn("&lt;script&gt;",page)

    def test_visual_and_sources(self):
        page=render(self.a,"empresa_a","overview","confirmed_only","MP-RES")
        self.assertIn('class="track"',page)
        self.assertIn("De onde veio esta informação?",page)

if __name__=="__main__":
    unittest.main()
