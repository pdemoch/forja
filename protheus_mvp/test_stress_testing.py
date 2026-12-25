import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from stress_demo import build_demo
from stress_testing import evaluate,clean,alter
from normalizer import ConfigurationError

class StressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t=tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.root=Path(t.name)
        cls.d,cls.raw=build_demo("empresa_a",cls.root/"a.sqlite")
        cls.result=evaluate(cls.d,cls.raw)
    def test_four_shocks_four_screens_both_profiles(self):
        b,r=build_demo("empresa_b",self.root/"b.sqlite")
        for result in (self.result,evaluate(b,r)):
            self.assertEqual(len(result["cases"]),4)
            self.assertTrue(all(len(x["screens"])==4 for x in result["cases"]))
    def test_frozen_quantities_dates(self):
        d=self.d
        _,shocks=clean(d,self.raw)
        p=d["analysis"]["original_plan"]
        s,new,changed=alter(d["snapshot"],p,shocks[0])
        self.assertEqual(s["data"]["sales"],d["snapshot"]["data"]["sales"])
        self.assertEqual(s["data"]["production"],d["snapshot"]["data"]["production"])
        self.assertEqual(s["data"]["bom"],d["snapshot"]["data"]["bom"])
        self.assertEqual([(x["id"],x["quantity"],x["receipt_date"]) for x in p["proposals"]],[(x["id"],x["quantity"],x["receipt_date"]) for x in new["proposals"]])
        self.assertTrue(changed)
    def test_shutdown_blocks_or_reduces_load(self):
        s=self.result["cases"][2]["screens"]["new_purchases_only"]["screen"]
        row=next(x for x in s["capacity"] if x["resource"]=="LINHA01" and x["date"]=="2027-01-12")
        self.assertEqual(row["available_minutes"],0)
        self.assertEqual(row["allocated_minutes"],0)
    def test_mto_demand_shock_does_not_invent_firm(self):
        b,r=build_demo("empresa_b",self.root/"b2.sqlite")
        s,p,_=alter(b["snapshot"],b["analysis"]["original_plan"],clean(b,r)[1][1])
        def effective(rows):
            # Compare the complete multiset of effective demand rows. Normalization
            # sorts JSON records, whereas stress replay sorts by SKU/date.
            # Sorting preserves duplicates, quantities and dates (no set/dict loss).
            return sorted((x["sku"],x["due"],x["orders"],x["quantity"]) for x in rows)
        self.assertEqual(effective(s["data"]["demand"]),effective(b["snapshot"]["data"]["demand"]))
        self.assertEqual(s["data"]["sales"],b["snapshot"]["data"]["sales"])
        self.assertNotEqual(s["data"]["forecast"],b["snapshot"]["data"]["forecast"])
        self.assertTrue(all(x["quantity"]==x["orders"] for x in s["data"]["demand"]))
    def test_unknown_order_and_negative_shock(self):
        r=copy.deepcopy(self.raw)
        r["shocks"][0]["confirmed_delay_days"]={"BAD":7}
        with self.assertRaises(ConfigurationError):
            evaluate(self.d,r)
        r=copy.deepcopy(self.raw)
        r["shocks"][1]["forecast_multiplier"]={"PA-A":-1}
        with self.assertRaises(ConfigurationError):
            evaluate(self.d,r)
    def test_source_immutable_and_repeatable(self):
        before=copy.deepcopy(self.d)
        self.assertEqual(evaluate(self.d,self.raw),self.result)
        self.assertEqual(self.d,before)
    def test_worst_is_max_per_sku(self):
        for name,row in self.result["worst"].items():
            for sku,q in row["worst_end_backlog"].items():
                self.assertEqual(q,max(x["screens"][name]["backlog"][sku]["end_backlog"] for x in self.result["cases"]))
    def test_no_shock_matches_reference(self):
        r=copy.deepcopy(self.raw)
        row=r["shocks"][0]
        for k in ("confirmed_delay_days","pending_delay_days","new_purchase_delay_days"):
            row[k]={}
        r["shocks"]=[row]
        result=evaluate(self.d,r)
        self.assertTrue(all(x["no_worse_than_reference"] for x in result["cases"][0]["screens"].values()))
if __name__=="__main__":
    unittest.main()
