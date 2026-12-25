"""Synthetic fiscal projections in the same SQLite source and mapped bundle."""
import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from fiscal_demo import build_demo as fiscal
from fiscal_sources import FIELDS
from normalizer import ident,require
from pipeline import run_pipeline,complete
from economic_portfolio import evaluate

def build_demo(company,path):
    p,fin,pol,sup,tr=fiscal(company,path)
    raw=pol["document_finance"].pop("fiscal_reconciliation")
    p["fiscal_extract"]={"source":raw["source"],"complete_scope_attested":True,"date_format":"ISO"}
    rows={
        "MVP_FISCAL_ORDER":[(x["kind"],x["id"],x["sku"],x["unit"],x["ordered_quantity"],x["cancelled_quantity"],x["source"]) for x in raw["orders"]],
        "MVP_FISCAL_LINE":[(x["id"],x["kind"],x["issued"],x["source"],y["id"],y["sku"],y["unit"],y["quantity"],y["order_id"] or "",y["unlinked_reason"] or "",y["settlement_amount"],y["source"]) for x in raw["invoices"] for y in x["lines"]],
        "MVP_FISCAL_TITLE":[(x["id"],x["invoice_id"],x["installment"],x["direction"],x["face_amount"],x["settled_amount"],x["reductions_amount"],x["expected_date"] or "",x["source"]) for x in raw["titles"]]
    }
    branch=p["tables"]["SC7"]["branch_values"][0]
    with closing(sqlite3.connect(path)) as db,db:
        for alias,fields in FIELDS.items():
            # Physical names intentionally differ from logical fields.
            source=alias+"_VIEW"
            cols={k:"F_"+k for k in fields}
            p["tables"][alias]={"source":source,"branch_field":"F_BRANCH","branch_values":[branch],"deleted_field":"F_DELETED","deleted_values":["*"],"fields":cols}
            physical=[*cols.values(),"F_BRANCH","F_DELETED"]
            db.execute("CREATE TABLE "+ident(source)+" ("+",".join(ident(k)+" TEXT" for k in physical)+")")
            sql="INSERT INTO "+ident(source)+" VALUES ("+",".join("?" for _ in physical)+")"
            db.executemany(sql,[(*r,branch," ") for r in rows[alias]])
    return p,fin,pol,sup,tr

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
        with tempfile.TemporaryDirectory() as tmp:
            db=Path(tmp)/"source.sqlite"
            p,f,pol,s,t=build_demo(company,db)
            data=run_pipeline(p,db)
            require(complete(data) and data["fiscal_extract"]["status"]=="reconciled","Projeções fiscais não conciliadas")
            r=evaluate(p,db,f,pol,s,t)
            print("FORJA | EXTRAÇÃO FISCAL MAPEADA |",company,data["fiscal_extract"],"| candidatos",len(r["candidates"]),"| fronteira",r["frontier"])
if __name__=="__main__":
    main()
