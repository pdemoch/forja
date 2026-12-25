import tempfile
import unittest
from pathlib import Path
from scale_demo import benchmark,build_scale
from pipeline import run_pipeline
from normalizer import ConfigurationError
from connectors import digest

class ScaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.results={company:benchmark(company,cls.root/(company+".sqlite"),12) for company in ("empresa_a","empresa_b")}
    def test_full_sqlite_both_strategies(self):
        for d,r in self.results.values():
            self.assertEqual(r["products"],30)
            self.assertEqual(len(r["scenarios"]),4)
            self.assertTrue(all(x["days"]==90 for x in r["scenarios"].values()))
    def test_new_products_have_purchase_and_demand(self):
        for d,_ in self.results.values():
            a=d["analysis"]
            proposals=a["original_plan"]["proposals"]
            self.assertTrue(all(any(x["sku"]=="ESC-MP-"+str(i).zfill(5) and x["kind"]=="purchase" for x in proposals) for i in range(12)))
            self.assertTrue(any(x["sku"].startswith("ESC-MP-") for x in a["allocations"]))
    def test_capacity_and_stock_invariants(self):
        for d,_ in self.results.values():
            for s in d["analysis"]["screens"].values():
                self.assertTrue(all(0<=x["allocated_minutes"]<=x["available_minutes"] for x in s["capacity"]))
                self.assertTrue(all(q>=0 for x in s["inventory"] for q in x["stock"].values()))
    def test_reproducible_source_and_decisions(self):
        d,_=self.results["empresa_b"]
        path=self.root/"empresa_b.sqlite"
        before=digest(path)
        self.assertEqual(d["analysis"],run_pipeline(d["profile"],path)["analysis"])
        self.assertEqual(before,digest(path))
    def test_limit(self):
        with self.assertRaises(ConfigurationError):
            build_scale("empresa_a",self.root/"bad.sqlite",2501)
if __name__=="__main__":
    unittest.main()
