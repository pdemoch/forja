import copy
import tempfile
import unittest
from pathlib import Path
from sx3_demo import build_demo
from sx3_catalog import audit
from normalizer import ConfigurationError

class SX3Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.data,cls.raw=build_demo("empresa_a",cls.root/"a.sqlite")
    def test_partial_catalog_both_profiles(self):
        b,r=build_demo("empresa_b",self.root/"b.sqlite")
        for data,raw in ((self.data,self.raw),(b,r)):
            out=audit(data,raw,"demo")
            self.assertEqual(out["dictionary_fields"],3)
            self.assertEqual(out["counts"]["sx3_physical_declared"],2)
            self.assertEqual(out["counts"]["derived_declared"],1)
            self.assertEqual(out["counts"]["local_declared"],1)
            self.assertFalse(out["mapping_metadata_covered"])
    def test_virtual_and_missing_not_covered(self):
        raw=copy.deepcopy(self.raw)
        raw["bindings"][2].update(kind="sx3",sx3_alias="SC2",sx3_field="C2_VIRTUAL")
        r=audit(self.data,raw,"demo")
        self.assertEqual(r["counts"]["sx3_not_physical"],1)
        raw["bindings"][2]["sx3_field"]="C2_UNKNOWN"
        self.assertEqual(audit(self.data,raw,"demo")["counts"]["sx3_missing"],1)
    def test_scope_rejected(self):
        for key,value in (("company_id","empresa_b"),("version","other"),("profile_hash","wrong"),("active_scope_attested",False)):
            raw=copy.deepcopy(self.raw);raw[key]=value
            with self.subTest(key=key),self.assertRaises(ConfigurationError):
                audit(self.data,raw,"demo")
    def test_mapping_must_match_profile(self):
        raw=copy.deepcopy(self.raw);raw["bindings"][0]["physical_field"]="WRONG"
        with self.assertRaises(ConfigurationError):
            audit(self.data,raw,"demo")
    def test_duplicates_and_expression_rejected(self):
        raw=copy.deepcopy(self.raw);raw["rows"].append(raw["rows"][0])
        with self.assertRaises(ConfigurationError):
            audit(self.data,raw,"demo")
        raw=copy.deepcopy(self.raw);raw["rows"][0]["X3_VALID"]="EXEC()"
        with self.assertRaises(ConfigurationError):
            audit(self.data,raw,"demo")
    def test_repeatable_read_only(self):
        before=copy.deepcopy((self.data,self.raw))
        self.assertEqual(audit(self.data,self.raw,"demo"),audit(self.data,self.raw,"demo"))
        self.assertEqual((self.data,self.raw),before)
if __name__=="__main__":
    unittest.main()
