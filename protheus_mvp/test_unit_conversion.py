import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from decimal import Decimal as D
from normalizer import normalize,ConfigurationError,Reader
from pipeline import run_pipeline,complete,requirements
from lot_demo import build_lot_demo
from unit_demo import build_unit_demo,compare
from connectors import create_bundle,import_bundle,open_snapshot
from order_review import lifecycle

class UnitConversionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root=Path(tmp.name)
        cls.fixtures={}
        for company in ("empresa_a","empresa_b"):
            a=cls.root/(company+"_base.sqlite")
            b=cls.root/(company+"_alt.sqlite")
            p=build_lot_demo(company,a)
            q=build_unit_demo(company,b)
            cls.fixtures[company]=(p,a,q,b,run_pipeline(p,a),run_pipeline(q,b))
    def test_full_equivalence_both_branches(self):
        for company,(_,_,_,_,a,b) in self.fixtures.items():
            with self.subTest(company=company):
                compare(a,b)
    def test_original_source_untouched_and_lifecycle(self):
        p,a,q,b,_,_=self.fixtures["empresa_a"]
        before=b.read_bytes()
        self.assertEqual(lifecycle(p,a),lifecycle(q,b))
        normalize(q,b)
        self.assertEqual(before,b.read_bytes())
    def test_dynamic_unit_and_audit(self):
        _,_,q,b,_,d=self.fixtures["empresa_a"]
        self.assertIn("MVP_SOURCE_UM",requirements(q)["SC7"])
        self.assertGreater(d["snapshot"]["audit"]["SC7"]["converted_rows"],0)
        with closing(sqlite3.connect(b)) as db:
            r=Reader(db,q).rows("SC7",("C7_QUANT",))
            self.assertTrue(all(set(x)=={"C7_QUANT"} for x in r))
    def test_mapping_roundtrip(self):
        _,_,q,b,_,d=self.fixtures["empresa_a"]
        bundle=self.root/"bundle"
        work=self.root/"work"
        create_bundle(q,b,bundle)
        import_bundle(q,bundle,work)
        p,db=open_snapshot(work)
        compare(d,run_pipeline(p,db))
    def test_unknown_unit_blocks(self):
        b=self.root/"unknown.sqlite"
        q=build_unit_demo("empresa_a",b)
        with closing(sqlite3.connect(b)) as db,db:
            db.execute("UPDATE SC7 SET SOURCE_UM='PALLET' WHERE C7_PRODUTO='MP-RES'")
        with self.assertRaises(ConfigurationError):
            normalize(q,b)
    def test_null_unit_blocks(self):
        b=self.root/"null.sqlite"
        q=build_unit_demo("empresa_a",b)
        with closing(sqlite3.connect(b)) as db,db:
            db.execute("UPDATE SC7 SET SOURCE_UM=NULL WHERE C7_PRODUTO='MP-RES'")
        with self.assertRaises(ConfigurationError):
            normalize(q,b)
    def test_invalid_factors_and_base(self):
        _,_,q,b,_,_=self.fixtures["empresa_a"]
        for factor in (0,-1,"NaN","Infinity",True):
            p=copy.deepcopy(q)
            p["unit_conversion"]["items"]["MP-RES"]["factors"]["SAC10"]=factor
            with self.subTest(factor=factor),self.assertRaises(ConfigurationError):
                normalize(p,b)
        p=copy.deepcopy(q)
        p["unit_conversion"]["items"]["MP-RES"]["base_unit"]="UN"
        with self.assertRaises(ConfigurationError):
            normalize(p,b)
    def test_unknown_static_sku_blocks(self):
        _,_,q,b,_,_=self.fixtures["empresa_a"]
        p=copy.deepcopy(q)
        p["unit_conversion"]["tables"]["SB2"]["units_by_sku"]["BAD"]="SAC10"
        with self.assertRaises(ConfigurationError):
            normalize(p,b)
    def test_missing_unit_mapping_blocks(self):
        _,_,q,b,_,_=self.fixtures["empresa_a"]
        p=copy.deepcopy(q)
        del p["tables"]["SC7"]["fields"]["MVP_SOURCE_UM"]
        with self.assertRaises(ConfigurationError):
            normalize(p,b)
    def test_canonical_physical_and_bom(self):
        _,_,_,_,_,d=self.fixtures["empresa_a"]
        data=d["snapshot"]["data"]
        self.assertEqual(data["stock"]["MP-RES"]["physical"],D(60))
        self.assertEqual(next(x["quantity"] for x in data["bom"] if x["component"]=="MP-RES"),D("1.5"))
        self.assertEqual(next(x["quantity"] for x in data["confirmed_receipts"] if x["sku"]=="MP-RES"),D(50))

if __name__=="__main__":
    unittest.main()
