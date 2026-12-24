import copy
import json
import unittest
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
from decision_center import load_company
from hourly import allocate,prepare,reserve
from normalizer import ConfigurationError,ROOT
from supply_scenarios import evaluate_capacity

def alt(resource,minutes=1,setup=0):
    return {"resource":resource,"minutes_per_unit":Decimal(str(minutes)),"setup_minutes":Decimal(str(setup))}
def op(code,*alts):
    return {"id":code,"alternatives":list(alts)}
def route(*ops):
    return {"operations":list(ops)}
def window(resource,intervals,day="2027-01-04"):
    return {"resource":resource,"date":day,"intervals":[{"start":a,"end":b} for a,b in intervals]}

class HourlyTests(unittest.TestCase):
    def test_two_operations_same_day_and_precedence(self):
        r=route(op("01",alt("A",1,10)),op("02",alt("B",2)))
        w,_=prepare([window("A",[("08:00","12:00")]),window("B",[("08:00","12:00")])],{},{"P":r},"2027-01-04","2027-01-04")
        a,e=allocate(r,50,"2027-01-04","2027-01-05",w,{})
        self.assertFalse(e)
        self.assertEqual([(x["resource"],x["start_time"],x["end_time"]) for x in a],[("A","08:00","09:00"),("B","09:00","10:40")])

    def test_break_and_occupied_interval(self):
        r=route(op("01",alt("A")))
        w,_=prepare([window("A",[("08:00","10:00"),("11:00","14:00")])],{},{"P":r},"2027-01-04","2027-01-04")
        a,e=allocate(r,90,"2027-01-04","2027-01-05",w,{("A","2027-01-04"):[(480,540)]})
        self.assertFalse(e)
        self.assertEqual(a[0]["start_time"],"11:00")

    def test_preference_alternative_and_rounding(self):
        r=route(op("01",alt("A",".33",1),alt("B",".33",1)))
        w,_=prepare([window("A",[("08:00","12:00")]),window("B",[("08:00","12:00")])],{},{"P":r},"2027-01-04","2027-01-04")
        a,e=allocate(r,10,"2027-01-04","2027-01-05",w,{})
        self.assertEqual((a[0]["resource"],a[0]["minutes"]),("A",5))
        b,e=allocate(r,10,"2027-01-04","2027-01-05",w,{("A","2027-01-04"):[(480,720)]})
        self.assertEqual(b[0]["resource"],"B")

    def test_failure_atomic_and_missing_shift(self):
        r=route(op("01",alt("A")),op("02",alt("B")))
        w,_=prepare([window("A",[("08:00","12:00")])],{},{"P":r},"2027-01-04","2027-01-04")
        booked={("A","2027-01-04"):[(480,500)]}
        before=copy.deepcopy(booked)
        a,e=allocate(r,30,"2027-01-04","2027-01-05",w,booked)
        self.assertEqual(a,[])
        self.assertEqual(e[0]["operation"],"02")
        self.assertEqual(booked,before)

    def test_invalid_windows_and_daily_limit(self):
        r=route(op("01",alt("A")))
        for intervals in ([("08:00","12:00"),("11:00","13:00")],[("22:00","02:00")],[("08:00","17:00")],[("08:60","09:00")]):
            with self.subTest(intervals=intervals),self.assertRaises(ConfigurationError):
                prepare([window("A",intervals)],{("A","2027-01-04"):480},{"P":r},"2027-01-04","2027-01-04")

    def test_competing_orders_no_overlap(self):
        r=route(op("01",alt("A")))
        w,_=prepare([window("A",[("08:00","12:00")])],{},{"P":r},"2027-01-04","2027-01-04")
        booked,used=defaultdict(list),defaultdict(lambda:Decimal(0))
        for start in ("08:00","09:00","10:00","11:00"):
            a,e=allocate(r,60,"2027-01-04","2027-01-05",w,booked)
            self.assertFalse(e)
            self.assertEqual(a[0]["start_time"],start)
            reserve(a,booked,used)
        a,e=allocate(r,1,"2027-01-04","2027-01-05",w,booked)
        self.assertFalse(a)
        self.assertEqual(used["A","2027-01-04"],240)

    def test_integrated_materials_and_shifts(self):
        d=load_company("empresa_a")
        rows=json.loads((ROOT/"turnos_demo.json").read_text(encoding="utf-8"))
        result=evaluate_capacity(d["snapshot"],d["analysis"],d["routes"],d["calendar"],shift_windows=rows)
        check=result["negotiation_and_residual_new"]
        self.assertEqual(check["timing_mode"],"hourly")
        order=next(r for r in check["orders"] if r["id"]=="planned/PL000101001")
        self.assertEqual(order["status"],"passes_fixed_date_screen")
        self.assertEqual(order["operations"][0]["minutes"],230)
        blocked=next(r for r in result["confirmed_only"]["orders"] if r["id"]=="planned/PL000101001")
        self.assertEqual(blocked["status"],"blocked")
        self.assertNotIn("operations",blocked)
        self.assertTrue(all(r["allocated_minutes"]<=r["available_minutes"] for r in check["capacity"]))
        self.assertNotIn("timing_mode",d["analysis"]["screens"]["confirmed_only"])

    def test_no_hours_inferred_from_daily_minutes(self):
        d=load_company("empresa_b")
        result=evaluate_capacity(d["snapshot"],d["analysis"],d["routes"],d["calendar"],shift_windows=[])
        self.assertFalse(any(r["status"]=="passes_fixed_date_screen" for r in result["negotiation_and_residual_new"]["orders"]))
        self.assertEqual(result["negotiation_and_residual_new"]["capacity"],[])

if __name__=="__main__":
    unittest.main()
