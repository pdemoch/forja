import copy
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal
from strategy_demo import build_strategy
from normalizer import normalize,ConfigurationError
from constraints import read_capacity,screen
from supply_scenarios import reuse_pending
from routing import allocate

def alternative(r,minutes=1,setup=0):
    return {"resource":r,"minutes_per_unit":Decimal(minutes),"setup_minutes":Decimal(setup)}

def operation(id,*alts):
    return {"id":id,"alternatives":list(alts)}

class RoutingTests(unittest.TestCase):
    def test_sequence_and_alternative(self):
        route={"operations":[operation("01",alternative("A"),alternative("B")),operation("02",alternative("C"))]}
        calendar={("A","2027-01-04"):0,("B","2027-01-04"):100,("C","2027-01-05"):100}
        used={}
        slots,errors=allocate(route,50,"2027-01-04","2027-01-06",calendar,used)
        self.assertEqual(errors,[])
        self.assertEqual([(x["resource"],x["date"]) for x in slots],[("B","2027-01-04"),("C","2027-01-05")])
        self.assertEqual(used,{})

    def test_failure_atomic_and_no_missing_as_capacity(self):
        route={"operations":[operation("01",alternative("A")),operation("02",alternative("B"))]}
        used={("A","2027-01-04"):10}
        before=copy.deepcopy(used)
        slots,errors=allocate(route,50,"2027-01-04","2027-01-06",{("A","2027-01-04"):100},used)
        self.assertEqual(slots,[])
        self.assertTrue(errors)
        self.assertEqual(used,before)

    def test_preference_and_competing_load(self):
        route={"operations":[operation("01",alternative("A",2,10),alternative("B",1,10))]}
        cal={("A","2027-01-04"):100,("B","2027-01-04"):100}
        a,_=allocate(route,40,"2027-01-04","2027-01-05",cal,{})
        self.assertEqual(a[0]["resource"],"A")
        b,_=allocate(route,40,"2027-01-04","2027-01-05",cal,{("A","2027-01-04"):20})
        self.assertEqual(b[0]["resource"],"B")

    def test_invalid_duplicate_operation(self):
        route={"operations":[operation("01",alternative("A")),operation("01",alternative("B"))]}
        with self.assertRaises(ConfigurationError):
            allocate(route,1,"2027-01-04","2027-01-06",{},{})

    def test_material_and_capacity_integration(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"fixture.sqlite"
            profile=build_strategy("empresa_a",path)
            snapshot=normalize(profile,path)
            routes,cal=read_capacity(profile,path,snapshot)
            n=reuse_pending(snapshot,"weekdays")
            s,p=n["scenario_snapshot"],n["scenario_plan"]
            # PA-A has an existing order with a one-day window. A single
            # operation with an approved alternative still fits that window.
            routes["PA-A"]={"operations":[operation("01",alternative("LINHA01",2,30),alternative("LINHA02",2,30))]}
            for day in {d for _,d in cal}:
                cal["LINHA02",day]=cal.get(("LINHA01",day),0)
            cal["LINHA01","2027-01-08"]=0
            result=screen(s,p,routes,cal,True)
            row=next(x for x in result["orders"] if x["id"]=="planned/PL000101001")
            self.assertEqual(row["status"],"passes_fixed_date_screen")
            self.assertEqual(row["operations"][0]["resource"],"LINHA02")
            self.assertTrue(all(r["allocated_minutes"]<=r["available_minutes"] for r in result["capacity"]))
            blocked=screen(snapshot,n["original_plan"],routes,cal,False)
            row=next(x for x in blocked["orders"] if x["id"]=="planned/PL000101001")
            self.assertEqual(row["status"],"blocked")
            self.assertNotIn("operations",row)

if __name__=="__main__":
    unittest.main()
