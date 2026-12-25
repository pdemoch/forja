import argparse
import tempfile
from pathlib import Path
from document_finance_demo import build_demo as documents
from quality_recovery_demo import build_demo as quality
from pipeline import run_pipeline,complete
from normalizer import require
from recovery_finance import evaluate,show

def build_demo(company,root):
    root=Path(root)
    _,raw=quality(company,root/"quality.sqlite")
    path=root/"documents.sqlite"
    p,fin,policy,_,_=documents(company,path)
    policy["supplier_payment_days"]={}
    data=run_pipeline(p,path)
    require(complete(data),"Pipeline incompleto")
    terms={"source":"Premissa fictícia","all_incremental_costs_cash_attested":True,
           "items":{"MP-RES":{"unit":"KG","conversion_days":10,"disposal_days":5,"source":"Pagamento fictício"}}}
    return data,raw,fin,policy,terms

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
        with tempfile.TemporaryDirectory() as tmp:
            show(evaluate(*build_demo(company,tmp)))
if __name__=="__main__":
    main()
