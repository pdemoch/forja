"""Joint economic stress case using original transfer fixtures and two suppliers."""
import argparse
import tempfile
import sqlite3
from contextlib import closing
from pathlib import Path
from transfer_demo import build_transfer_demo
from financial import demo_inputs
from economic_portfolio import evaluate,show

def build_demo(company,path):
    p,transfers=build_transfer_demo(company,path)
    branch=p["tables"]["SA2"]["branch_values"][0]
    branch5=p["tables"]["SA5"]["branch_values"][0]
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("INSERT INTO SA2 (A2_FILIAL,A2_COD,A2_LOJA,A2_NOME,D_E_L_E_T_,R_E_C_N_O_) VALUES (?,?,?,?,?,?)",(branch,"F002","01","Fornecedor flexível fictício"," ",501))
        db.execute("INSERT INTO SA5 (A5_FILIAL,A5_PRODUTO,A5_FORNECE,A5_LOJA,MVP_LEAD_DAYS,D_E_L_E_T_,R_E_C_N_O_) VALUES (?,?,?,?,?,?,?)",(branch5,"MP-RES","F002","01",2," ",501))
    common={"unit":"KG","supplier_store":"01","request_to_order_days":1,"order_approval_days":1,"dispatch_days":0,"source":"Cotação fictícia","max_horizon_quantity":10000}
    suppliers={"company_id":p["company_id"],"as_of":p["snapshot_date"],"source":"Cotações fictícias","reference_costs":transfers["reference_costs"],"max_combinations":8,
               "options":{"MP-RES":[{**common,"id":"padrao","supplier_code":"F001","minimum_lot":100,"lot_multiple":100,"unit_cost":10,"new_shelf_days":20},
                                     {**common,"id":"flexivel","supplier_code":"F002","minimum_lot":25,"lot_multiple":25,"unit_cost":14,"new_shelf_days":60}]}}
    finance=demo_inputs(company)
    finance["cashflow"]["opening_cash"]=10000
    policy={"source":"Restrições e descarte fictícios","minimum_cash":500,"max_candidates":36,
            "disposal":{"MP-RES":{"unit":"KG","unit_cost":2,"payment_days":5,"source":"Descarte fictício"},
                        "PA-A":{"unit":"UN","unit_cost":1,"payment_days":5,"source":"Descarte fictício"}},
            "supplier_payment_days":{"MP-RES":{"padrao":30,"flexivel":45}}}
    return p,finance,policy,suppliers,transfers

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    a.add_argument("--caixa",type=int,default=10000)
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            db=Path(tmp)/(company+".sqlite")
            p,fin,pol,sup,tr=build_demo(company,db)
            fin["cashflow"]["opening_cash"]=args.caixa
            show(evaluate(p,db,fin,pol,sup,tr))
if __name__=="__main__":
    main()
