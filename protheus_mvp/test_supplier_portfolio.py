import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal as D
from industrial_integrated import build_industrial,PROFILES
from pipeline import run_pipeline,complete
from supplier_portfolio import evaluate,dominates
from normalizer import ConfigurationError

class SupplierPortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path=Path(tmp.name)
        cls.fixtures={}
        for name in PROFILES:
            db=cls.path/(name+".sqlite")
            p,terms=build_industrial(name,db)
            cls.fixtures[name]=(p,db,terms,run_pipeline(p,db))
    def test_four_integrated_databases(self):
        for name,(p,db,terms,d) in self.fixtures.items():
            with self.subTest(name=name):
                self.assertTrue(complete(d))
                self.assertEqual(len(d["snapshot"]["data"]["products"]),8)
                self.assertEqual(d["company"],"empresa_"+name)
                self.assertEqual(len(d["analysis"]["screens"]),4)
    def test_two_supplier_choices_and_immutability(self):
        p,db,t,d=self.fixtures["gama"]
        b=db.read_bytes()
        original=copy.deepcopy(p)
        r=evaluate(p,db,t)
        self.assertEqual(p,original)
        self.assertEqual(db.read_bytes(),b)
        self.assertEqual(len(r["candidates"]),2)
        self.assertTrue(all(c["status"]=="calculated" for c in r["candidates"]))
        self.assertTrue(r["frontier"]["new_purchases_only"])
        raw="MP-GAM"
        for c in r["candidates"]:
            s=c["screens"]["new_purchases_only"]
            self.assertTrue(s["eligible"])
            self.assertTrue(any(x["sku"]==raw for x in s["purchase_proposals"]))
            self.assertTrue(all(x["purchase_cycle"]["supplier"]==c["choices"][0]["supplier"] for x in s["purchase_proposals"] if x["sku"]==raw))
    def test_capacity_exclusion(self):
        p,db,t,_=self.fixtures["gama"]
        t=copy.deepcopy(t)
        t["options"]["MP-GAM"][0]["max_horizon_quantity"]=0
        r=evaluate(p,db,t)
        c=next(x for x in r["candidates"] if x["choices"][0]["option"]=="lote_padrao")
        self.assertFalse(c["screens"]["new_purchases_only"]["eligible"])
        self.assertNotIn(c["id"],r["frontier"]["new_purchases_only"])
    def test_unknown_cost_no_zero(self):
        p,db,t,_=self.fixtures["gama"]
        t=copy.deepcopy(t)
        del t["reference_costs"]["MP-RES"]
        r=evaluate(p,db,t)
        self.assertTrue(all(not c["screens"]["new_purchases_only"]["eligible"] for c in r["candidates"]))
        self.assertEqual(r["frontier"]["new_purchases_only"],[])
    def test_supplier_missing_is_blocked(self):
        p,db,t,_=self.fixtures["gama"]
        t=copy.deepcopy(t)
        t["options"]["MP-GAM"][0]["supplier_code"]="NAO-CADASTRADO"
        r=evaluate(p,db,t)
        c=next(x for x in r["candidates"] if x["choices"][0]["option"]=="lote_padrao")
        self.assertEqual(c["status"],"blocked")
    def test_limit_and_units(self):
        p,db,t,_=self.fixtures["gama"]
        x=copy.deepcopy(t)
        x["max_combinations"]=1
        with self.assertRaises(ConfigurationError):
            evaluate(p,db,x)
        x=copy.deepcopy(t)
        x["options"]["MP-GAM"][0]["unit"]="UN"
        with self.assertRaises(ConfigurationError):
            evaluate(p,db,x)
    def test_dominance_protects_service(self):
        a={"eligible":True,"daily_backlog":{"d":{"A":D(0)}},"expiry_by_sku":{"X":D(2)},"fixed_blocked":[],"new_target_cost":D(100),"new_included_cost":D(100)}
        b=copy.deepcopy(a)
        b["new_target_cost"]=200
        self.assertTrue(dominates(a,b))
        a["daily_backlog"]["d"]["A"]=1
        self.assertFalse(dominates(a,b))
        self.assertFalse(dominates(b,a))
    def test_existing_stock_and_orders_not_repriced(self):
        p,db,t,_=self.fixtures["delta"]
        r=evaluate(p,db,t)
        self.assertTrue(all(c["status"]=="calculated" for c in r["candidates"]))
        for c in r["candidates"]:
            x=c["screens"]["new_purchases_only"]
            self.assertIn("MP-DEL",x["new_target_qty"])
            self.assertIsNotNone(x["new_target_cost"])
            self.assertIn("MP-DEL",x["expiry_by_sku"])

if __name__=="__main__":
    unittest.main()
