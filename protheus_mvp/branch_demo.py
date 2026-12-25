import argparse
import tempfile
import sqlite3
from contextlib import closing
from pathlib import Path
from lot_demo import build_lot_demo
from pipeline import run_pipeline,complete
from normalizer import require
from branch_network import evaluate,show

def build_demo(root,commercial=False):
    root=Path(root)
    pa,pb=build_lot_demo("empresa_a",root/"origin.sqlite"),build_lot_demo("empresa_b",root/"destination.sqlite")
    if commercial:
        for p in (pa,pb):
            p["commercial_service"]={"source":"Política fictícia","default":{"priority":100,"mandatory":False,"max_late_days":0,"min_remaining_days":0},"orders":{}}
    pa["company_id"]="filial_origem"
    pb["company_id"]="filial_destino"
    loc=pa["roles"]["warehouses"]["raw"][0]
    with closing(sqlite3.connect(root/"origin.sqlite")) as db,db:
        db.execute("UPDATE SB2 SET B2_QATU=B2_QATU+2000 WHERE B2_COD='MP-RES' AND B2_LOCAL=?",(loc,))
        db.execute("INSERT INTO SB8 VALUES (?,?,?,?,?,?,?,?,?)",(pa["tables"]["SB8"]["branch_values"][0],"MP-RES",loc,"EXTRA",2000,"20270430","OK"," ",901))
    a,b=run_pipeline(pa,root/"origin.sqlite"),run_pipeline(pb,root/"destination.sqlite")
    require(complete(a) and complete(b),"Pipeline de filial bloqueado")
    cost={sku:{"unit":unit,"unit_cost":value,"source":"Referência fictícia"} for sku,unit,value in (("MP-RES","KG",10),("MP-EMB","UN",1),("MP-EXC","KG",5))}
    common={"sku":"MP-RES","source_lot":loc+"/EXTRA","destination_location":pb["roles"]["warehouses"]["raw"][0],"lead_days":1,"payment_days":15,"unit_cost":"0.50","fixed_cost":20,"source":"Rota fictícia"}
    raw={"legal_company":"GRUPO_FICTICIO","origin":pa["company_id"],"destination":pb["company_id"],"as_of":pa["snapshot_date"],"source":"Titularidade e liberação fictícias","same_owner_attested":True,
         "retention":{"MP-RES":{"unit":"KG","additional_quantity":100,"released_lots":{loc+"/EXTRA":1800},"source":"Liberação fictícia"}},
         "reference_costs":{pa["company_id"]:cost,pb["company_id"]:cost},
         "alternatives":[{"id":"transfer_100","moves":[{**common,"id":"T100","quantity":100}]},{"id":"transfer_1800","moves":[{**common,"id":"T1800","quantity":1800}]}]}
    return a,b,raw

def main():
    with tempfile.TemporaryDirectory() as tmp:
        a,b,raw=build_demo(tmp)
        show(evaluate(a,b,raw))
if __name__=="__main__":
    main()
