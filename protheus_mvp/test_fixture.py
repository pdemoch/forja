"""Reproducible fixture checks. Not an MRP engine."""
import json
import math
import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from build_db import build, ROOT

class FixtureTests(unittest.TestCase):
    def test_both_company_profiles(self):
        expected = json.loads((ROOT / "expected.json").read_text(encoding="utf-8"))["per_company"]
        for company in ("empresa_a", "empresa_b"):
            with self.subTest(company=company), tempfile.TemporaryDirectory() as directory:
                cfg = json.loads((ROOT / "config" / (company + ".json")).read_text(encoding="utf-8"))
                path = Path(directory) / "test.sqlite"
                build(company, path)
                roles = cfg["roles"]
                w = roles["warehouses"]
                states = roles["states"]
                branch = cfg["tables"]["SB2"]["branch_values"][0]
                with closing(sqlite3.connect(path)) as db:
                    def scalar(sql, args):
                        return db.execute(sql, args).fetchone()[0]
                    def stock(code, location):
                        return scalar("SELECT SUM(B2_QATU) FROM SB2 WHERE B2_FILIAL=? AND B2_COD=? AND B2_LOCAL=? AND D_E_L_E_T_<>'*'", (branch,code,location))
                    sales = scalar("SELECT SUM(C6_QTDVEN-C6_QTDENT) FROM SC6 JOIN SC5 ON C6_FILIAL=C5_FILIAL AND C6_NUM=C5_NUM WHERE C6_FILIAL=? AND C6_PRODUTO='PA-A' AND SC6.D_E_L_E_T_<>'*' AND SC5.D_E_L_E_T_<>'*' AND SC5.MVP_STATUS=?", (branch,states["sales_open"][0]))
                    op = scalar("SELECT SUM(C2_QUANT-C2_QUJE) FROM SC2 WHERE C2_FILIAL=? AND C2_PRODUTO='PA-A' AND C2_LOCAL=? AND MVP_STATUS=? AND D_E_L_E_T_<>'*'", (branch,w["sale"][0],states["production_open"][0]))
                    receipt = scalar("SELECT SUM(C7_QUANT-C7_QUJE) FROM SC7 WHERE C7_FILIAL=? AND C7_PRODUTO='MP-RES' AND C7_LOCAL=? AND MVP_STATUS=? AND D_E_L_E_T_<>'*'",(branch,w["raw"][0],states["purchase_confirmed"][0]))
                    forecast = scalar("SELECT SUM(MVP_FORECAST_QTY) FROM SC4 WHERE C4_FILIAL=? AND C4_PRODUTO='PA-A' AND MVP_FORECAST_DATE='20270111' AND D_E_L_E_T_<>'*'", (branch,))
                    if roles["product_parameters_source"] == "SB1":
                        lot = scalar("SELECT B1_LOTE FROM SB1 WHERE B1_FILIAL=? AND B1_COD='PA-A' AND D_E_L_E_T_<>'*'", (branch,))
                    else:
                        lot = scalar("SELECT BZ_LOTE FROM SBZ WHERE BZ_FILIAL=? AND BZ_COD='PA-A' AND D_E_L_E_T_<>'*'", (branch,))
                    self.assertEqual(stock("PA-A", w["sale"][0]), expected["PA_A_sale_stock"])
                    self.assertEqual(stock("PA-A", w["excluded"][0]), expected["PA_A_blocked_stock"])
                    self.assertEqual(stock("MP-RES", w["raw"][0]), expected["MP_RES_raw_stock"])
                    self.assertEqual(stock("MP-RES", w["excluded"][0]), expected["MP_RES_blocked_stock"])
                    self.assertEqual(sales, expected["PA_A_open_sales"])
                    self.assertEqual(op, expected["PA_A_open_production"])
                    self.assertEqual(receipt, expected["MP_RES_confirmed_receipt"])
                    self.assertEqual(forecast, expected["PA_A_forecast"])
                    net = max(0, max(sales,forecast)-op-stock("PA-A",w["sale"][0]))
                    self.assertEqual(net,expected["PA_A_net_production"])
                    self.assertEqual(math.ceil(net/lot)*lot,expected["PA_A_suggested_production_lot"])
                    for code,key in (("PI-BASE","PI_BASE_dated_commitment"),("MP-EMB","MP_EMB_dated_commitment")):
                        commitment = scalar("SELECT SUM(D4_QUANT) FROM SD4 WHERE D4_FILIAL=? AND D4_COD=? AND MVP_STATUS=? AND D_E_L_E_T_<>'*'",(branch,code,states["production_open"][0]))
                        self.assertEqual(commitment,expected[key])
                    self.assertEqual(scalar("SELECT COUNT(*) FROM SG1 WHERE G1_FILIAL=? AND G1_INI<=? AND G1_FIM>=? AND D_E_L_E_T_<>'*'",(branch,"20270104","20270104")),5)
                with self.assertRaises(FileExistsError):
                    build(company,path)

if __name__ == "__main__":
    unittest.main()
