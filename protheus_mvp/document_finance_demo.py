"""Synthetic document-level prices and two-installment payment schedules."""
import argparse
import tempfile
from pathlib import Path
from manufacturing_cost_demo import build_demo as manufacturing_demo
from normalizer import normalize
from economic_portfolio import evaluate
from financial import money

def build_demo(company,path):
    p,fin,pol,sup,tr=manufacturing_demo(company,path)
    snap=normalize(p,path)
    data=snap["data"]
    purchases={}
    sales={}
    for x in data["confirmed_receipts"]+data["pending_purchases"]:
        purchases[x["id"]]={"sku":x["sku"],"unit":data["products"][x["sku"]]["unit"],"unit_cost":9 if x["confirmed"] else 11,
            "installments":[{"days":15,"basis_points":4000},{"days":45,"basis_points":6000}],"source":"PC fictício por item"}
    for x in data["sales"]:
        pol["manufacturing_costing"]["order_prices"][x["id"]]["net_price"]=32 if x["sku"]=="PA-A" else 24
        sales[x["id"]]={"sku":x["sku"],"unit":data["products"][x["sku"]]["unit"],"installments":[{"days":10,"basis_points":5000},{"days":40,"basis_points":5000}],"source":"PV fictício por item"}
    fin["cashflow"]["opening_events"]=[{"id":"AP-001","due":"2027-01-15","direction":"out","amount":100,"source":"Título fictício de NF anterior"}]
    pol["document_finance"]={"company_id":snap["company_id"],"as_of":snap["snapshot_date"],"currency":"BRL","source":"Conciliação fictícia",
         "purchases":purchases,"sales":sales,"unbilled_balances_attested":True,
         "opening_titles":{"AP-001":{"document":"NF-ANTERIOR-001","installment":"01","issued":"2027-01-02","source":"Evidência fictícia"}}}
    return p,fin,pol,sup,tr

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(company+".sqlite")
            p,f,pol,s,t=build_demo(company,db)
            r=evaluate(p,db,f,pol,s,t)
            print("FORJA | FINANCEIRO POR DOCUMENTO |",company,"| fictício")
            for x in r["candidates"]:
                if x["status"]!="calculated":
                    print(x)
                    continue
                m=x["metrics"]
                print(x["id"],x["supplier_choices"],x["transfer"],x["scenario"],"| elegível",m["eligible"],"| caixa mínimo",money(m["min_cash"]),"| margem firme",money(m["axes"]["firm_gross_margin"]),"| compromisso",money(m["axes"]["purchase_commitment"]))
                if x["id"] in r["frontier"]:
                    for event in m["cash"]["events"]:
                        if "document_id" in event:
                            print("  ",event["document_id"],event["kind"],event["date"],money(event["amount"]))
            print("FRONTEIRA:",r["frontier"])
if __name__=="__main__":
    main()
