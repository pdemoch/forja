import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from manufacturing_cost_demo import build_demo
from manufacturing_costing import LayerBook,clean
from economic_portfolio import evaluate
from normalizer import normalize,ConfigurationError
import lot_costing

class ManufacturingCostTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        cls.p,cls.f,cls.pol,cls.sup,cls.tr=build_demo("empresa_a",cls.db)
        cls.r=evaluate(cls.p,cls.db,cls.f,cls.pol,cls.sup,cls.tr)
    def test_all_candidates_conserve(self):
        self.assertEqual(len(self.r["candidates"]),36)
        for c in self.r["candidates"]:
            v=c["metrics"]["manufacturing_costing"]
            self.assertTrue(v["complete"])
            self.assertEqual(v["values"]["left"],v["values"]["right"])
    def test_multilevel_material_rollup(self):
        c=next(x for x in self.r["candidates"] if x["transfer"]=="transfer_400" and x["scenario"]=="new_purchases_only" and not x["supplier_choices"])
        v=c["metrics"]["manufacturing_costing"]
        self.assertTrue(any(x["sku"]=="PI-BASE" for x in v["orders"]))
        self.assertTrue(any(x["sku"]=="PA-A" and any(y["sku"]=="PI-BASE" for y in x["components"]) for x in v["orders"]))
        for x in v["orders"]:
            self.assertEqual(x["total"],x["material"]+x["conversion"]+x["opening_wip"])
    def test_item_margin_and_negative_allowed(self):
        self.assertTrue(any(x["metrics"]["manufacturing_costing"]["sales"] for x in self.r["candidates"]))
        for c in self.r["candidates"]:
            for x in c["metrics"]["manufacturing_costing"]["sales"]:
                self.assertEqual(x["gross_margin"],x["revenue"]-x["cost"])
                if x["kind"]=="firm_sales":
                    self.assertIsNotNone(x["order_id"])
    def test_rounding_remainder(self):
        b=LayerBook()
        b.add("A","l",D(3),D(1),"opening","2027-01-04","test")
        values=[b.fifo("A",D(1),"2027-01-04","x") for _ in range(3)]
        self.assertEqual(sum(values),D(1))
        self.assertEqual(b.layers["A"]["l"]["value"],0)
    def test_missing_price_is_not_zero(self):
        p=copy.deepcopy(self.pol)
        p["supplier_payment_days"]={}
        p["manufacturing_costing"]["order_prices"]={}
        r=evaluate(self.p,self.db,self.f,p)
        self.assertFalse(r["frontier"])
        self.assertTrue(all(not x["metrics"]["manufacturing_costing"]["complete"] for x in r["candidates"]))
    def test_missing_conversion_blocks_affected_candidates(self):
        p=copy.deepcopy(self.pol)
        p["supplier_payment_days"]={}
        p["manufacturing_costing"]["conversion"]={}
        r=evaluate(self.p,self.db,self.f,p)
        affected=[x["metrics"] for x in r["candidates"] if x["metrics"]["manufacturing_costing"]["orders"]]
        self.assertTrue(affected)
        self.assertTrue(all(not x["eligible"] for x in affected))
    def test_unknown_order_price_fails_closed(self):
        s=normalize(self.p,self.db)
        lots=lot_costing.clean(s,self.pol["lot_costing"])
        p=copy.deepcopy(self.pol["manufacturing_costing"])
        p["order_prices"]["BAD"]={"unit":"UN","net_price":1,"source":"test"}
        with self.assertRaises(ConfigurationError):
            clean(s,p,lots)
    def test_snapshot_and_input_immutable(self):
        before=copy.deepcopy(self.pol)
        db=self.db.read_bytes()
        p=copy.deepcopy(self.pol)
        p["supplier_payment_days"]={}
        evaluate(self.p,self.db,self.f,p)
        self.assertEqual(self.pol,before)
        self.assertEqual(self.db.read_bytes(),db)

if __name__=="__main__":
    unittest.main()
