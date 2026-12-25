import copy
import csv
import tempfile
import unittest
from pathlib import Path
from normalizer import load_profile,ConfigurationError
from connectors import layout
from requirements_matrix import matrix,export,excel_safe

class RequirementsMatrixTests(unittest.TestCase):
    def test_exact_layout_both_profiles(self):
        for company in ("empresa_a","empresa_b"):
            p=load_profile(company)
            expected={(a,c) for a,x in layout(p).items() for c in x["columns"]}
            rows=matrix(p)
            actual={(x["alias_logico"],x["coluna_fisica_mapeada"]) for x in rows}
            self.assertEqual(expected,actual)
            self.assertEqual(len(rows),len(actual))
            self.assertTrue(all(x["status_homologacao"]=="pendente" for x in rows))

    def test_missing_mapping_rejected(self):
        p=copy.deepcopy(load_profile("empresa_a"))
        del p["tables"]["SB1"]["fields"]["B1_COD"]
        with self.assertRaises(ConfigurationError): matrix(p)

    def test_projection_never_native(self):
        rows=matrix(load_profile("empresa_a"))
        self.assertTrue(all(x["natureza"]=="projection" for x in rows if x["campo_logico"].startswith("MVP_")))

    def test_export_exclusive_and_formula_escape(self):
        self.assertEqual(excel_safe("=1+1"),"'=1+1")
        self.assertEqual(excel_safe("  +1"),"'  +1")
        self.assertEqual(excel_safe("001"),"001")
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"matrix.csv"
            n=export(load_profile("empresa_a"),path)
            with path.open(encoding="utf-8-sig",newline="") as fd:
                self.assertEqual(len(list(csv.DictReader(fd,delimiter=";"))),n)
            with self.assertRaises(FileExistsError): export(load_profile("empresa_a"),path)

if __name__=="__main__":
    unittest.main()
