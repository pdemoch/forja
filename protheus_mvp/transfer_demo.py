"""Synthetic released source warehouse and two transfer alternatives."""
import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from lot_demo import build_lot_demo
from pipeline import run_pipeline,complete
from transfer_portfolio import evaluate,show
from normalizer import require

def build_transfer_demo(company,path):
    p=build_lot_demo(company,path)
    source=p["roles"]["warehouses"]["excluded"][0]
    dest=p["roles"]["warehouses"]["raw"][0]
    branch=p["tables"]["SB8"]["branch_values"][0]
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("UPDATE SB8 SET B8_SALDO=300 WHERE B8_PRODUTO='MP-RES' AND B8_LOTECTL='L002'")
        db.execute("INSERT INTO SB8 VALUES (?,?,?,?,?,?,?,?,?)",(branch,"MP-RES",source,"LIB",600,"20270430","OK"," ",501))
    src="Evidência fictícia de origem e liberação"
    lot=source+"/LIB"
    common={"sku":"MP-RES","origin":source,"destination":dest,"lot":lot,"lead_days":1,"payment_days":15,"unit_cost":"0.50","fixed_cost":20,"source":"Cotação fictícia"}
    raw={"company_id":p["company_id"],"as_of":p["snapshot_date"],"currency":"BRL","source":"Estudo de transferência fictício",
         "source_policies":[{"sku":"MP-RES","location":source,"unit":"KG","retained_quantity":100,"releasable_lots":{lot:500},"source":src}],
         "reference_costs":{sku:{"unit":unit,"unit_cost":cost,"source":"Referência fictícia"} for sku,unit,cost in (("MP-RES","KG",10),("MP-EMB","UN",1),("MP-EXC","KG",5))},
         "alternatives":[{"id":"transfer_100","moves":[{**common,"id":"T100","quantity":100}]},
                         {"id":"transfer_400","moves":[{**common,"id":"T400","quantity":400}]}]}
    return p,raw

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    arg=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if arg.company=="all" else (arg.company,):
            db=Path(tmp)/(company+".sqlite")
            p,raw=build_transfer_demo(company,db)
            d=run_pipeline(p,db)
            require(complete(d),"Pipeline bloqueado: "+str(d["stages"]))
            show(evaluate(p,d,raw))
if __name__=="__main__":
    main()
