import argparse
import tempfile
from pathlib import Path
from fiscal_demo import build_demo as base
from economic_portfolio import evaluate
from financial import money

def build_demo(company,path):
    p,fin,pol,sup,tr=base(company,path)
    for x in pol["document_finance"]["purchases"].values():
        x["payable_unit_amount"]=x["unit_cost"]+3
    fin["items"]["MP-RES"]["purchase_payable_unit_amount"]=12
    pol["supplier_payable_unit_amounts"]={"MP-RES":{"padrao":13,"flexivel":17}}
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
            print("FORJA | AQUISIÇÃO VS PAGAMENTO |",company,"| fictício")
            for c in r["candidates"]:
                if c["status"]=="calculated":
                    m=c["metrics"]
                    print(c["id"],c["supplier_choices"],c["transfer"],c["scenario"],{k:money(v) for k,v in m["purchase_acquisition_bridge"].items()},"| caixa mínimo",money(m["min_cash"]))
            print("FRONTEIRA:",r["frontier"])
if __name__=="__main__":
    main()
