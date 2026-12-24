import tempfile
import unittest
from decimal import Decimal as D
from pathlib import Path
from benefits import Ledger,demo,scenario_opportunities
from normalizer import ConfigurationError

class BenefitsTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"benefits.sqlite"
        self.book=Ledger(self.path,"empresa_a",True)
    def row(self,key="A",scope="frete",kind="cost_reduction"):
        return {"id":key,"scope":scope,"kind":kind,"estimate":1500,"identified_date":"2027-01-04",
                "period_start":"2027-01-04","period_end":"2027-04-03","actor":"PCP","baseline_ref":"BASE",
                "action_ref":"ACT","method":"Mesmo período e escopo"}
    def advance(self,key="A"):
        self.book.transition(key,"approved",{"actor":"COO","event_date":"2027-01-05","reference":"AP","approved_estimate":1200})
        self.book.transition(key,"executed",{"actor":"Compras","event_date":"2027-01-06","reference":"EX"})
    def verification(self,evidence="DOC"):
        return {"actor":"CFO","event_date":"2027-04-03","reference":"VAL","baseline_amount":2000,"actual_amount":800,
                "action_cost":100,"direction":"decrease","evidence":evidence,"comparable_scope":True,"no_overlap":True,"reconciliation":"Conciliação de teste"}
    def report(self,complete=True):
        return self.book.report("2027-01-04","2027-04-03",complete)
    def test_demo_roi(self):
        r=demo(self.book)
        self.assertEqual(r["verified_roi_benefits"],D(1100))
        self.assertEqual(r["program_costs"],D(500))
        self.assertEqual(r["roi_percent"],D(120))
        self.assertEqual(r["by_kind"]["purchase_commitment"]["identified"],D(5000))
    def test_no_roi_without_verified_or_complete_costs(self):
        self.book.register(self.row())
        self.assertIsNone(self.report()["roi_percent"])
        self.advance()
        self.book.transition("A","verified",self.verification())
        self.assertIsNone(self.report()["roi_percent"])
        self.book.record_investment({"id":"C","date":"2027-01-04","amount":100,"actor":"CFO","evidence":"COST","description":"Licença"})
        self.assertIsNone(self.report(False)["roi_percent"])
        self.assertEqual(self.report()["roi_percent"],D(1000))
    def test_no_duplicate_scope_and_evidence(self):
        self.book.register(self.row())
        with self.assertRaises(ConfigurationError):
            self.book.register(self.row("B"))
        self.advance()
        self.book.transition("A","verified",self.verification())
        self.book.register(self.row("B","outro"))
        self.advance("B")
        with self.assertRaises(ConfigurationError):
            self.book.transition("B","verified",self.verification())
        self.assertEqual(self.report()["verified_roi_count"],1)
    def test_invalid_transitions_and_separation(self):
        self.book.register(self.row())
        with self.assertRaises(ConfigurationError):
            self.book.transition("A","executed",{"actor":"Compras","event_date":"2027-01-05","reference":"EX"})
        with self.assertRaises(ConfigurationError):
            self.book.transition("A","approved",{"actor":"PCP","event_date":"2027-01-05","reference":"AP","approved_estimate":100})
        self.advance()
        with self.assertRaises(ConfigurationError):
            self.book.transition("A","verified",{**self.verification(),"actor":"Compras"})
        with self.assertRaises(ConfigurationError):
            self.book.transition("A","verified",{**self.verification(),"event_date":"2027-02-01"})
        self.assertEqual(self.report()["opportunities"][0]["state"],"executed")
    def test_negative_outcome_not_hidden(self):
        self.book.register(self.row())
        self.advance()
        self.book.transition("A","verified",{**self.verification(),"actual_amount":2300})
        self.assertEqual(self.report()["verified_roi_benefits"],D(-400))
    def test_non_roi_cash_and_isolation(self):
        self.book.register(self.row(kind="cash_recovery"))
        self.advance()
        self.book.transition("A","verified",{**self.verification(),"direction":"increase"})
        self.assertIsNone(self.report()["verified_roi_benefits"])
        self.assertEqual(self.report()["by_kind"]["cash_recovery"]["verified"],D(-1300))
        for b in (Ledger(self.path,"empresa_b",True),Ledger(self.path,"empresa_a",False)):
            self.assertEqual(b.report("2027-01-04","2027-04-03")["opportunities"],[])
    def test_period_and_audit(self):
        demo(self.book)
        r=self.book.report("2027-01-04","2027-02-01",True)
        self.assertIsNone(r["verified_roi_benefits"])
        self.assertEqual(r["opportunities"][0]["state"],"executed")
        self.assertEqual(len(self.report()["opportunities"][0]["audit"]),4)
    def test_scenario_candidates_not_earnings(self):
        r={"comparison":{"new_purchase_avoidance_vs_buy_only":D(5000),"revenue_risk_reduction_vs_confirmed":D(10000),
                         "margin_risk_reduction_vs_confirmed":D(2000),"average_stock_change_vs_buy_only":D(-100)}}
        rows=scenario_opportunities(r)
        self.assertEqual(len(rows),4)
        self.assertTrue(all(not x["roi_eligible"] for x in rows))

if __name__=="__main__":
    unittest.main()
