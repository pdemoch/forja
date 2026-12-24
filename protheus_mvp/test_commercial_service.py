import copy
import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from normalizer import ConfigurationError,normalize
from commercial_service import Queue,parse_policy,no_worse
from cashflow import fulfillments
from supplier_portfolio import evaluate
from pipeline import run_pipeline,complete
from service_demo import build_service_demo
from lot_inventory import Pool

class CommercialTests(unittest.TestCase):
    def fixture(self):
        s={"snapshot_date":"2027-01-04","horizon_end":"2027-01-06","data":{
          "products":{"A":{}},"sales":[{"id":"LOW","sku":"A","due":"2027-01-04","quantity":D(5)},{"id":"HIGH","sku":"A","due":"2027-01-04","quantity":D(5)}],
          "demand":[{"sku":"A","due":"2027-01-04","orders":D(10),"forecast":D(12),"quantity":D(12)}]}}
        p={"commercial_service":{"source":"teste","default":{"priority":100,"mandatory":False,"max_late_days":0,"min_remaining_days":0},
            "orders":{"HIGH":{"priority":0,"mandatory":True,"max_late_days":0,"min_remaining_days":0}}}}
        parse_policy(p,s["data"])
        return s
    def run_queue(self,s,stocks):
        q=Queue(s)
        stock={"A":D(0)}
        for i,v in enumerate(stocks,4):
            stock["A"]+=D(v)
            q.day("2027-01-0"+str(i),stock,{})
        return q.report()
    def test_mandatory_and_firm_before_forecast(self):
        r=self.run_queue(self.fixture(),[5,5,2])
        self.assertEqual([x["id"] for x in r["events"]],["firm/HIGH","firm/LOW","forecast/A/2027-01-04"])
        self.assertTrue(r["eligible"])
        self.assertEqual(next(x for x in r["orders"] if x["id"]=="firm/LOW")["missed_deadline"],D(5))
    def test_late_recovery_does_not_erase_violation(self):
        r=self.run_queue(self.fixture(),[0,5,7])
        self.assertFalse(r["eligible"])
        self.assertEqual(r["mandatory_violations"][0]["quantity"],5)
        self.assertEqual(next(x for x in r["orders"] if x["id"]=="firm/HIGH")["remaining"],0)
    def test_overdue_at_cutoff(self):
        s=self.fixture()
        s["snapshot_date"]="2027-01-05"
        q=Queue(s)
        q.day("2027-01-05",{"A":D(12)},{})
        q.day("2027-01-06",{"A":D(0)},{})
        self.assertFalse(q.report()["eligible"])
    def test_deadline_outside_horizon_is_not_pass(self):
        s=self.fixture()
        s["data"]["commercial_service"]["orders"]["HIGH"]["max_late_days"]=5
        r=self.run_queue(s,[0,0,0])
        self.assertFalse(r["eligible"])
        self.assertEqual(r["mandatory_pending_beyond_horizon"],["firm/HIGH"])
    def test_policy_validation(self):
        s=self.fixture()
        for patch in ({"min_remaining_days":5},{"priority":-1},{"mandatory":"yes"}):
            p=copy.deepcopy(s["data"]["commercial_service"])
            p["orders"]["HIGH"].update(patch)
            with self.assertRaises(ConfigurationError):
                parse_policy({"commercial_service":p},s["data"])
    def test_shelf_by_order(self):
        s=self.fixture()
        d=s["data"]
        d["stock"]={"A":{"physical":D(10)}}
        d["lot_control"]={"policy":{"A":{"commercial_min_days":0,"new_shelf_days":10,"receipt_expiry":{}}},
            "opening":{"A":[{"id":"SHORT","quantity":D(5),"expiry":"2027-01-05"},{"id":"LONG","quantity":D(5),"expiry":"2027-01-10"}]}}
        d["commercial_service"]["orders"]["HIGH"]["min_remaining_days"]=3
        q=Queue(s);pool=Pool(d,"A")
        q.day("2027-01-04",{"A":D(10)},{"A":pool})
        q.day("2027-01-05",{"A":D(0)},{"A":pool})
        q.day("2027-01-06",{"A":D(0)},{"A":pool})
        self.assertEqual(pool.events[0]["lot"],"LONG")
        self.assertEqual(pool.events[1]["lot"],"SHORT")
        self.assertTrue(q.report()["eligible"])
    def test_cashflow_uses_actual_item_trace(self):
        s=self.fixture()
        r=self.run_queue(s,[5,5,2])
        screen={"commercial_service":r,"inventory":[{"date":d,"commercial_backlog":{"A":D(q)}} for d,q in (("2027-01-04",7),("2027-01-05",2),("2027-01-06",0))]}
        events=fulfillments(s,screen)
        self.assertEqual(events[0]["order_id"],"HIGH")
        self.assertEqual(events[-1]["kind"],"forecast_sales")
    def test_cash_trace_must_reconcile_daily_backlog(self):
        s=self.fixture()
        r=self.run_queue(s,[5,5,2])
        screen={"commercial_service":r,"inventory":[{"date":d,"commercial_backlog":{"A":D(q)}} for d,q in (("2027-01-04",7),("2027-01-05",2),("2027-01-06",0))]}
        self.assertEqual(len(fulfillments(s,screen)),3)
        r["events"][0]["quantity"]=D(4)
        with self.assertRaises(ConfigurationError):
            fulfillments(s,screen)
    def test_no_worse_protects_item_not_only_sku(self):
        a=self.run_queue(self.fixture(),[5,5,2])
        b=copy.deepcopy(a)
        b["daily"][0]["firm_remaining"]["firm/HIGH"]=D(1)
        self.assertFalse(no_worse({"commercial_service":a},{"commercial_service":b}))
    def test_integrated_and_supplier_gate(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"g.sqlite"
            p,t=build_service_demo("gama",db)
            d=run_pipeline(p,db)
            self.assertTrue(complete(d))
            for sc in d["analysis"]["screens"].values():
                x=sc["commercial_service"]
                self.assertEqual(len(x["daily"]),90)
                self.assertTrue(any(r["id"]=="firm/PV0501/01" for r in x["orders"]))
            result=evaluate(p,db,t)
            for key,ids in result["frontier"].items():
                self.assertTrue(all(result["candidates"][i]["screens"][key]["commercial_service"]["eligible"] for i in ids))
    def test_invalid_order_reference_fails_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"g.sqlite"
            p,_=build_service_demo("gama",db)
            p["commercial_service"]["orders"]["BAD/01"]=p["commercial_service"]["default"]
            with self.assertRaises(ConfigurationError):
                normalize(p,db)

if __name__=="__main__":
    unittest.main()
