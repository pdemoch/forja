"""Opt-in extended policy fixture; does not alter original regression cases."""
import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline
from normalizer import require

def build_extended(company,path):
    p=build_strategy(company,path)
    common={"source":"Premissas fictícias homologáveis","minimum_lot":0}
    p["supply_parameters"]={"items":{
        "MP-RES":{**common,"unit":"KG","minimum_lot":250,"lot_multiple":100,"supplier_code":"F001","supplier_store":"01","request_to_order_days":2,"order_approval_days":1,"dispatch_days":1},
        "MP-EMB":{**common,"unit":"UN","minimum_lot":100,"lot_multiple":50,"supplier_code":"F001","supplier_store":"01","request_to_order_days":1,"order_approval_days":1,"dispatch_days":0},
        "PI-BASE":{**common,"unit":"UN","minimum_lot":100,"lot_multiple":20},
        "PA-A":{**common,"unit":"UN","minimum_lot":150,"lot_multiple":50},
        "PA-B":{**common,"unit":"UN","minimum_lot":60,"lot_multiple":20},
    }}
    p["purchase_cycle_history"]=True
    for alias,columns in (("SC1",("C1_EMISSAO",)),("SC7",("C7_NUMSC","C7_ITEMSC"))):
        for col in columns:
            p["tables"][alias]["fields"][col]=col
    branch=p["tables"]["SC1"]["branch_values"][0]
    loc=p["roles"]["warehouses"]["raw"][0]
    closed=p["roles"]["states"]["closed"][0]
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("ALTER TABLE SC1 ADD COLUMN C1_EMISSAO TEXT NOT NULL DEFAULT '20261228'")
        db.execute("ALTER TABLE SC7 ADD COLUMN C7_NUMSC TEXT NOT NULL DEFAULT ''")
        db.execute("ALTER TABLE SC7 ADD COLUMN C7_ITEMSC TEXT NOT NULL DEFAULT ''")
        for i,(num,issued) in enumerate((("PC0101","20261029"),("PC0102","20261111"),("PC0103","20261126")),101):
            sc="SC"+str(i).zfill(4)
            db.execute("INSERT INTO SC1 (C1_FILIAL,C1_NUM,C1_ITEM,C1_PRODUTO,C1_LOCAL,C1_QUANT,C1_QUJE,C1_DATPRF,MVP_STATUS,D_E_L_E_T_,R_E_C_N_O_,C1_EMISSAO) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                       (branch,sc,"01","MP-RES",loc,100,100,"20261207",closed," ",i,issued))
            db.execute("UPDATE SC7 SET C7_NUMSC=?,C7_ITEMSC='01' WHERE C7_NUM=?",(sc,num))
    return p

def show(d):
    print("FORJA | LOTES E CICLO DE COMPRAS — PREMISSAS FICTÍCIAS")
    for k,v in d["stages"].items():
        print(k,v["status"],v["detail"])
    require(d["analysis"] is not None,"MRP indisponível")
    print("\nSKU | Necessidade | Mínimo | Múltiplo | Quantidade | UM | Prazo total")
    for r in d["analysis"]["original_plan"]["proposals"]:
        print(r["sku"],r["net_requirement"],r["minimum_lot"],r["lot_multiple"],r["quantity"],r["unit"],r["lead_days"])
        c=r.get("purchase_cycle")
        if c:
            print(" ",c["supplier"],"| SC:",c["request_date"],"| PC:",c["order_issue_date"],"| aprovação:",c["approval_date"],"| envio:",c["dispatch_date"],"| entrega:",r["receipt_date"],"| primeira entrega se iniciar agora:",r["earliest_receipt_if_started_now"])
    print("\nHistórico SC/PC:")
    if d["history"] is not None:
        for r in d["history"]["purchase_cycle"]["indicators"]:
            print(r)
    print("SC aberta não é recebimento. Datas são hipóteses; cotação, fornecedor e aprovações exigem confirmação.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=("empresa_a","empresa_b"))
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"fixture.sqlite"
        p=build_extended(args.company,db)
        show(run_pipeline(p,db))

if __name__=="__main__":
    main()
