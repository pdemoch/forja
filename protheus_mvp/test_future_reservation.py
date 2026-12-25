import copy
import unittest
from decimal import Decimal as D
from commercial_service import Queue,parse_policy
from lot_inventory import Pool
from normalizer import ConfigurationError

class FutureReservationTests(unittest.TestCase):
    def fixture(self,enabled=True,tracked=False):
        d={"products":{"A":{}},"sales":[{"id":"NOW","sku":"A","due":"2027-01-04","quantity":D(5)},{"id":"FUT","sku":"A","due":"2027-01-06","quantity":D(5)}],
           "demand":[{"sku":"A","due":"2027-01-04","orders":D(5),"quantity":D(7)},{"sku":"A","due":"2027-01-06","orders":D(5),"quantity":D(5)}]}
        if tracked:
            d["stock"]={"A":{"physical":D(10)}}
            d["lot_control"]={"policy":{"A":{"commercial_min_days":0,"new_shelf_days":10,"receipt_expiry":{}}},"opening":{"A":[{"id":"SHORT","quantity":D(5),"expiry":"2027-01-05"},{"id":"LONG","quantity":D(5),"expiry":"2027-01-10"}]}}
        rule={"priority":100,"mandatory":False,"max_late_days":0,"min_remaining_days":0}
        parse_policy({"commercial_service":{"source":"Teste","default":rule,"orders":{"FUT":{**rule,"mandatory":True,"min_remaining_days":2 if tracked else 0}},"reserve_future_mandatory":enabled}},d)
        return {"snapshot_date":"2027-01-04","horizon_end":"2027-01-06","data":d}
    def test_protect_future_without_early_shipping(self):
        q=Queue(self.fixture())
        stock={"A":D(5)}
        q.day("2027-01-04",stock,{})
        self.assertEqual(stock["A"],5)
        self.assertFalse(q.events)
        self.assertEqual(q.available_for_production("A",stock),0)
        q.day("2027-01-05",stock,{})
        q.day("2027-01-06",stock,{})
        self.assertTrue(q.report()["eligible"])
        self.assertEqual([(x["id"],x["date"],x["quantity"]) for x in q.events],[("firm/FUT","2027-01-06",D(5))])
    def test_legacy_opt_out(self):
        q=Queue(self.fixture(False))
        stock={"A":D(5)}
        for day in ("04","05","06"):
            q.day("2027-01-"+day,stock,{})
        self.assertFalse(q.report()["eligible"])
        self.assertNotIn("future_reservations",q.report())
    def test_lot_eligibility_and_fefo(self):
        s=self.fixture(tracked=True);q=Queue(s);pool=Pool(s["data"],"A")
        stock={"A":D(10)}
        q.day("2027-01-04",stock,{"A":pool})
        self.assertEqual(q.reserved_lots,{"A":{"LONG":D(5)}})
        self.assertEqual(pool.events[0]["lot"],"SHORT")
        self.assertEqual(pool.stock(),5)
        self.assertEqual(pool.take(D(1),"2027-01-04","OP",reserved=q.reserved_lots["A"]),0)
        for day in ("05","06"):
            when="2027-01-"+day;pool.expire(when);stock["A"]=pool.stock()
            q.day(when,stock,{"A":pool})
        self.assertTrue(q.report()["eligible"])
        self.assertEqual(pool.events[-1]["lot"],"LONG")
        pool.assert_conservation()
    def test_no_double_reservation(self):
        s=self.fixture()
        s["data"]["sales"].append({"id":"FUT2","sku":"A","due":"2027-01-06","quantity":D(5)})
        s["data"]["demand"][1]["orders"]=D(10);s["data"]["demand"][1]["quantity"]=D(10)
        s["data"]["commercial_service"]["orders"]["FUT2"]=dict(s["data"]["commercial_service"]["orders"]["FUT"])
        q=Queue(s);stock={"A":D(7)};q.day("2027-01-04",stock,{})
        self.assertEqual(q.reserved["A"],7)
        self.assertEqual(sum(x["uncovered_current_stock"] for x in q.reservation_trace[0]["items"]),3)
    def test_active_mandatory_precedes_future(self):
        s=self.fixture()
        s["data"]["commercial_service"]["orders"]["NOW"]=dict(s["data"]["commercial_service"]["orders"]["FUT"])
        q=Queue(s);stock={"A":D(5)};q.day("2027-01-04",stock,{})
        self.assertEqual(q.events[0]["id"],"firm/NOW")
        self.assertEqual(q.reserved["A"],0)
    def test_reservation_recalculated_after_receipt(self):
        q=Queue(self.fixture());stock={"A":D(2)}
        q.day("2027-01-04",stock,{})
        stock["A"]+=D(8);q.day("2027-01-05",stock,{})
        self.assertEqual(q.reserved["A"],5)
        self.assertEqual(stock["A"],5)
        self.assertEqual(q.events[0]["id"],"firm/NOW")
        self.assertEqual(q.events[0]["quantity"],5)
        q.day("2027-01-06",stock,{})
        self.assertTrue(q.report()["eligible"])
    def test_policy_must_be_boolean(self):
        s=self.fixture();raw=copy.deepcopy(s["data"]["commercial_service"])
        raw["reserve_future_mandatory"]="yes"
        with self.assertRaises(ConfigurationError):
            parse_policy({"commercial_service":raw},s["data"])

if __name__=="__main__":
    unittest.main()
