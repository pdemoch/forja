import copy
import sqlite3
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from build_db import build
from normalizer import ConfigurationError, load_profile, normalize

class NormalizerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.paths = {name:Path(self.temp.name)/(name+".sqlite") for name in ("empresa_a","empresa_b")}
        for name,path in self.paths.items():
            build(name,path)
        self.profile = load_profile("empresa_a")

    def read(self, profile=None):
        return normalize(profile or self.profile,self.paths["empresa_a"])

    def change(self, sql, params=()):
        with closing(sqlite3.connect(self.paths["empresa_a"])) as db,db:
            db.execute(sql,params)

    def test_equivalent_companies_and_controls(self):
        a,b = self.read(),normalize(load_profile("empresa_b"),self.paths["empresa_b"])
        self.assertEqual(a["data"],b["data"])
        d = a["data"]
        self.assertEqual(len(d["products"]),6)
        self.assertEqual(d["stock"]["PA-A"]["physical"],20)
        self.assertEqual(d["stock"]["PA-A"]["excluded"],500)
        self.assertEqual(d["stock"]["MP-RES"]["physical"],100)
        self.assertEqual(d["stock"]["MP-RES"]["excluded"],900)
        self.assertEqual(d["stock"]["PI-BASE"]["physical"],40)
        self.assertEqual(d["stock"]["PI-BASE"]["reported_commitment"],40)
        self.assertEqual(d["products"]["MP-RES"]["safety_stock"],20)
        self.assertEqual(d["products"]["PA-A"]["lot_multiple"],50)
        self.assertEqual(d["confirmed_receipts"][0]["quantity"],50)
        self.assertEqual(len(d["pending_purchases"]),1)
        self.assertFalse(d["purchase_requests"][0]["confirmed"])
        self.assertEqual(d["production"][0]["quantity"],20)
        self.assertEqual(d["demand"][0]["quantity"],120)
        self.assertEqual(d["demand"][0]["forecast"],100)
        self.assertEqual(d["demand"][0]["due"],"2027-01-11")
        self.assertEqual(len(d["bom"]),5)
        self.assertEqual(next(r["quantity"] for r in d["bom"] if r["parent"]=="PI-BASE"),Decimal("1.5"))
        self.assertEqual(a["audit"]["SB2"]["deleted"],1)
        self.assertNotEqual(a["profile_hash"],b["profile_hash"])

    def test_physical_table_and_field_mapping(self):
        original = self.read()["data"]
        self.change('ALTER TABLE SB2 RENAME TO estoque_custom')
        self.change('ALTER TABLE estoque_custom RENAME COLUMN B2_QATU TO saldo_custom')
        p = copy.deepcopy(self.profile)
        p["tables"]["SB2"]["source"]="estoque_custom"
        p["tables"]["SB2"]["fields"]["B2_QATU"]="saldo_custom"
        self.assertEqual(self.read(p)["data"],original)

    def test_conflicting_warehouse_roles_block(self):
        p = copy.deepcopy(self.profile)
        p["roles"]["warehouses"]["excluded"] += p["roles"]["warehouses"]["sale"]
        with self.assertRaisesRegex(ConfigurationError,"conflitantes"):
            self.read(p)

    def test_unknown_warehouse_blocks(self):
        self.change("UPDATE SB2 SET B2_LOCAL=? WHERE B2_COD=? AND B2_LOCAL=?",("XX","PA-A","05"))
        with self.assertRaisesRegex(ConfigurationError,"não mapeado"):
            self.read()

    def test_missing_mapping_blocks(self):
        del self.profile["tables"]["SG1"]["fields"]["G1_QUANT"]
        with self.assertRaisesRegex(ConfigurationError,"campos lógicos ausentes"):
            self.read()

    def test_unknown_status_blocks(self):
        self.change("UPDATE SC7 SET MVP_STATUS='X' WHERE C7_NUM='PC0001'")
        with self.assertRaisesRegex(ConfigurationError,"Status não mapeado"):
            self.read()

    def test_commitment_mismatch_blocks(self):
        self.change("UPDATE SB2 SET B2_QEMP=0 WHERE B2_COD='PI-BASE'")
        with self.assertRaisesRegex(ConfigurationError,"Empenho SB2/SD4 divergente"):
            self.read()

    def test_unsupported_policy_blocks(self):
        self.profile["rules"]["stock_basis"]="other"
        with self.assertRaisesRegex(ConfigurationError,"Política não suportada"):
            self.read()

    def test_duplicate_product_blocks(self):
        self.change("INSERT INTO SB1 SELECT * FROM SB1 WHERE B1_COD='PA-A'")
        with self.assertRaisesRegex(ConfigurationError,"chave duplicada"):
            self.read()

    def test_invalid_order_quantity_blocks(self):
        self.change("UPDATE SC6 SET C6_QTDENT=999 WHERE C6_NUM='PV0001'")
        with self.assertRaisesRegex(ConfigurationError,"excede original"):
            self.read()

    def test_read_only_missing_database(self):
        path = Path(self.temp.name)/"missing.sqlite"
        with self.assertRaises(ConfigurationError):
            normalize(self.profile,path)
        self.assertFalse(path.exists())

if __name__ == "__main__":
    unittest.main()
