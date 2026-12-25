import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from lot_cost_demo import build_demo
from economic_portfolio import evaluate,dominates
from normalizer import ConfigurationError,normalize
from financial import validate_inputs
import lot_costing

class LotCostingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.db=Path(tmp.name)/"a.sqlite"
        cls.p,cls.f,cls.pol,cls.sup,cls.tr=build_demo("empresa_a",cls.db)
        cls.r=evaluate(cls.p,cls.db,cls.f,cls.pol,cls.sup,cls.tr)
    def find(self,choice,transfer="no_transfer",scenario="new_purchases_only"):
        return next(x["metrics"] for x in self.r["candidates"] if x["supplier_choices"].get("MP-RES")==choice and x["transfer"]==transfer and x["scenario"]==scenario)
    def test_all_candidates_reconcile(self):
        self.assertEqual(len(self.r["candidates"]),36)
        for c in self.r["candidates"]:
            m=c["metrics"]
            v=m["lot_costing"]
            self.assertTrue(v["complete"])
            x=v["values"]
            self.assertEqual(x["opening"]+x["receipts"],x["consumed"]+x["expired"]+x["ending"])
            self.assertEqual(m["axes"]["expiry_lot_value"],x["expired"])
    def test_quote_not_retroactive(self):
        m=self.find("flexivel")
        rows=m["lot_costing"]["movements"]
        self.assertTrue(any(x["type"]=="receipts" and x["origin"]=="new_purchase" and x["sku"]=="MP-RES" for x in rows))
        for x in rows:
            if x["sku"]=="MP-RES":
                if x["origin"]=="new_purchase":
                    self.assertEqual(x["unit_cost"],14)
                elif x["origin"] in ("confirmed_receipts","conditional_receipts"):
                    self.assertEqual(x["unit_cost"],10)
                elif x["origin"]=="opening":
                    self.assertEqual(x["unit_cost"],8)
    def test_transfer_retains_original_rate(self):
        m=self.find(None,"transfer_400")
        v=m["lot_costing"]
        rows=[x for x in v["movements"] if x["origin"]=="transfer_receipts"]
        self.assertTrue(rows)
        self.assertTrue(all(x["unit_cost"]==6 for x in rows))
        self.assertEqual(sum((x["value"] for x in rows if x["type"]=="receipts"),D(0)),2400)
        self.assertEqual(m["axes"]["transfer_cost"],220)
    def test_production_rate_explicit(self):
        rows=[x for x in self.find(None,"transfer_400")["lot_costing"]["movements"] if x["origin"]=="production"]
        self.assertTrue(rows)
        self.assertTrue(all(x["sku"]=="PA-A" and x["unit_cost"]==23 for x in rows))
    def test_missing_opening_cost_blocks_selection(self):
        pol=copy.deepcopy(self.pol)
        pol["supplier_payment_days"]={}
        pol["lot_costing"]["opening_lots"]["MP-RES"]={}
        r=evaluate(self.p,self.db,self.f,pol)
        self.assertFalse(r["frontier"])
        self.assertTrue(all(any(e["type"]=="lot_cost_incomplete" for e in x["metrics"]["reasons"]) for x in r["candidates"]))
    def test_unknown_lot_and_invalid_unit(self):
        s=normalize(self.p,self.db)
        p=copy.deepcopy(self.pol["lot_costing"])
        p["opening_lots"]["MP-RES"]["BAD"]={"unit":"KG","unit_cost":2,"source":"teste"}
        with self.assertRaises(ConfigurationError):
            lot_costing.clean(s,p)
        del p["opening_lots"]["MP-RES"]["BAD"]
        next(iter(p["opening_lots"]["MP-RES"].values()))["unit"]="UN"
        with self.assertRaises(ConfigurationError):
            lot_costing.clean(s,p)
    def test_tampered_trace_rejected(self):
        s=normalize(self.p,self.db)
        params=validate_inputs(self.f,s)["items"]
        pol=lot_costing.clean(s,self.pol["lot_costing"])
        screen=copy.deepcopy(self.find(None)["screen"])
        screen["lot_events"]["MP-RES"][0]["quantity"]+=D(10000)
        with self.assertRaises(ConfigurationError):
            lot_costing.value(s,screen,params,pol,{})
    def test_new_axis_used_in_dominance(self):
        m=copy.deepcopy(self.find(None,"transfer_400"))
        m["eligible"]=True
        a=copy.deepcopy(m)
        b=copy.deepcopy(m)
        a["axes"]["expiry_lot_value"]=D(100)
        b["axes"]["expiry_lot_value"]=D(200)
        a["axes"]["expiry_reference"]=D(500)
        b["axes"]["expiry_reference"]=D(50)
        self.assertTrue(dominates(a,b))
        self.assertFalse(dominates(b,a))

if __name__=="__main__":
    unittest.main()
