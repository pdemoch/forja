"""Synthetic normalized fiscal extract with partial invoicing and settlement."""
import argparse
import tempfile
from pathlib import Path
from decimal import Decimal
from document_finance_demo import build_demo as base
from normalizer import normalize
from fiscal_reconciliation import reconcile
from economic_portfolio import evaluate
from financial import money

def build_demo(company,path):
    p,fin,pol,sup,tr=base(company,path)
    snap=normalize(p,path)
    data=snap["data"]
    source="Extrato fiscal fictício"
    orders=[]
    invoices=[]
    titles=[]
    for kind,rows in (("purchase",data["confirmed_receipts"]+data["pending_purchases"]),("sale",data["sales"])):
        for i,x in enumerate(rows):
            # Independent synthetic fiscal history; the open balance is preserved.
            billed=Decimal(10) if i==0 else Decimal(0)
            orders.append({"kind":kind,"id":x["id"],"sku":x["sku"],"unit":data["products"][x["sku"]]["unit"],
                           "ordered_quantity":str(x["quantity"]+billed),"cancelled_quantity":"0","source":source})
            if billed:
                ref="NF-FICTICIA-"+kind
                direction="out" if kind=="purchase" else "in"
                invoices.append({"id":ref,"kind":kind,"issued":"2027-01-02","source":source,
                                 "lines":[{"id":"01","sku":x["sku"],"unit":data["products"][x["sku"]]["unit"],"quantity":str(billed),
                                           "order_id":x["id"],"unlinked_reason":None,"settlement_amount":"200.00","source":source}]})
                titles.extend([{"id":ref+"/01","invoice_id":ref,"installment":"01","direction":direction,"face_amount":"100.00",
                                "settled_amount":"100.00","reductions_amount":"0","expected_date":None,"source":source},
                               {"id":ref+"/02","invoice_id":ref,"installment":"02","direction":direction,"face_amount":"100.00",
                                "settled_amount":"20.00","reductions_amount":"5.00","expected_date":"2027-01-20","source":source}])
    raw={"company_id":company,"as_of":snap["snapshot_date"],"currency":"BRL","source":source,"complete_scope_attested":True,
         "orders":orders,"invoices":invoices,"titles":titles}
    report=reconcile(snap,raw)
    fin["cashflow"]["opening_events"]=[{**x,"amount":str(x["amount"])} for x in report["opening_events"]]
    pol["document_finance"]["opening_titles"]=report["opening_titles"]
    pol["document_finance"]["fiscal_reconciliation"]=raw
    return p,fin,pol,sup,tr

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            path=Path(tmp)/(company+".sqlite")
            p,fin,pol,sup,tr=build_demo(company,path)
            r=evaluate(p,path,fin,pol,sup,tr)
            audit=r["fiscal_reconciliation"]
            print("FORJA | CONCILIAÇÃO DOCUMENTAL FICTÍCIA |",company)
            for direction,totals in audit["totals"].items():
                print(direction,{k:money(v) for k,v in totals.items()})
            print("Pedidos:",len(audit["orders"]),"NFs:",audit["invoices"],"títulos:",audit["title_count"],"cenários:",len(r["candidates"]))
            print("FRONTEIRA:",r["frontier"])
if __name__=="__main__":
    main()
