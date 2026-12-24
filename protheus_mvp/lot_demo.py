"""Adverse lot-controlled integrated database variations of Alfa/Beta."""
import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require

def build_lot_demo(company,path):
    p=build_strategy(company,path)
    p["lot_control"]={"quality_released":["OK"],"quality_blocked":["BLOCKED"],"items":{
        "MP-RES":{"unit":"KG","new_shelf_days":20,"commercial_min_days":0,"receipt_expiry":{"PC0001 / 01":"2027-01-07","PC0002 / 01":"2027-01-25"},"source":"Validade fictícia"},
        "PA-A":{"unit":"UN","new_shelf_days":30,"commercial_min_days":7,"receipt_expiry":{},"source":"Validade residual fictícia"},
    }}
    branch=p["tables"]["SB8"]["branch_values"][0]
    raw=p["roles"]["warehouses"]["raw"][0]
    sale=p["roles"]["warehouses"]["sale"][0]
    excluded=p["roles"]["warehouses"]["excluded"][0]
    with closing(sqlite3.connect(path)) as db,db:
        db.execute("UPDATE SB8 SET B8_SALDO=60,B8_DTVALID='20270105' WHERE B8_PRODUTO='MP-RES' AND B8_LOTECTL='L001'")
        for i,(sku,loc,lot,q,expiry,quality) in enumerate([
            ("MP-RES",raw,"QUAR",40,"20270201","BLOCKED"),
            ("PA-A",sale,"CURTO",20,"20270106","OK"),
            ("PA-A",excluded,"EXCL",500,"20270201","BLOCKED")],101):
            db.execute("INSERT INTO SB8 VALUES (?,?,?,?,?,?,?,?,?)",(branch,sku,loc,lot,q,expiry,quality," ",i))
    return p

def show(d):
    print("FORJA | MRP/APS COM LOTES —",d["company"],"| DADOS FICTÍCIOS")
    for k,v in d["stages"].items():
        print(k,v["status"],v["detail"])
    require(complete(d),"Pipeline não concluído")
    for x in d["snapshot"]["data"]["lot_control"]["exclusions"]:
        print("EXCLUSÃO INICIAL",x)
    for sku,inv in d["analysis"]["original_plan"]["inventory"].items():
        if "lot_events" in inv:
            print("MRP",sku,"primeira ruptura:",inv["exposure_first_shortage"],"lotes fim:",inv["days"][-1]["lots"])
    for name,s in d["analysis"]["screens"].items():
        print(name,"OPs bloqueadas:",sum(x["status"]=="blocked" for x in s["orders"]),"atraso final:",s["inventory"][-1]["commercial_backlog"])
        for sku,events in s["lot_events"].items():
            for x in events:
                if x["type"]=="expiry":
                    print("  VENCIMENTO",sku,x["lot"],x["date"],x["quantity"])
    print("Sem baixa ou escrita no ERP. Datas e liberação futura são condicionais.")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("company",choices=("empresa_a","empresa_b"))
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"fixture.sqlite"
        show(run_pipeline(build_lot_demo(a.company,db),db))
if __name__=="__main__":
    main()
