"""Two equivalent sources: base units vs alternative purchase/sales/BOM units."""
import argparse
import copy
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from lot_demo import build_lot_demo
from normalizer import require
from pipeline import run_pipeline,complete

def build_unit_demo(company,path):
    p=build_lot_demo(company,path)
    with closing(sqlite3.connect(path)) as db,db:
        # Fixture only; production Reader never performs UPDATE/ALTER.
        db.execute("ALTER TABLE SC7 ADD COLUMN SOURCE_UM TEXT")
        db.execute("UPDATE SC7 SET SOURCE_UM=(SELECT B1_UM FROM SB1 WHERE B1_COD=C7_PRODUTO)")
        db.execute("UPDATE SC7 SET C7_QUANT=C7_QUANT/10.0,C7_QUJE=C7_QUJE/10.0,SOURCE_UM='SAC10' WHERE C7_PRODUTO='MP-RES'")
        db.execute("UPDATE SD1 SET D1_QUANT=D1_QUANT/10.0 WHERE D1_COD='MP-RES'")
        db.execute("UPDATE SB2 SET B2_QATU=B2_QATU/10.0,B2_QEMP=B2_QEMP/10.0,B2_RESERVA=B2_RESERVA/10.0 WHERE B2_COD='MP-RES'")
        db.execute("UPDATE SB8 SET B8_SALDO=B8_SALDO/10.0 WHERE B8_PRODUTO='MP-RES'")
        db.execute("UPDATE SG1 SET G1_QUANT=G1_QUANT*1000 WHERE G1_COMP='MP-RES'")
        db.execute("UPDATE SC6 SET C6_QTDVEN=C6_QTDVEN/10.0,C6_QTDENT=C6_QTDENT/10.0 WHERE C6_PRODUTO='PA-A'")
    p["tables"]["SC7"]["fields"]["MVP_SOURCE_UM"]="SOURCE_UM"
    src="Conversões fictícias homologadas para a demonstração"
    p["unit_conversion"]={"items":{
        "MP-RES":{"base_unit":"KG","factors":{"SAC10":10,"G":"0.001"},"source":src},
        "PA-A":{"base_unit":"UN","factors":{"CX10":10},"source":src}},
        "tables":{"SC7":{"unit_field":"MVP_SOURCE_UM","source":src},
                  **{a:{"units_by_sku":{"MP-RES":"SAC10"},"source":src} for a in ("SD1","SB2","SB8")},
                  "SG1":{"units_by_sku":{"MP-RES":"G"},"source":"Gramas de componente por unidade base do pai"},
                  "SC6":{"units_by_sku":{"PA-A":"CX10"},"source":src}}}
    return p

def compare(a,b):
    require(complete(a) and complete(b),"Pipeline bloqueado: "+str(a["stages"])+" / "+str(b["stages"]))
    require(a["snapshot"]["data"]==b["snapshot"]["data"],"Normalização não equivalente")
    require(a["analysis"]["screens"]==b["analysis"]["screens"],"Triagem não equivalente")
    require(a["analysis"]["original_plan"]["inventory"]==b["analysis"]["original_plan"]["inventory"],"MRP não equivalente")
    require(a["history"]["orders"]==b["history"]["orders"],"Histórico não equivalente")

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    arg=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if arg.company=="all" else (arg.company,):
            base=Path(tmp)/(company+"_base.sqlite")
            alt=Path(tmp)/(company+"_unidades.sqlite")
            d=run_pipeline(build_lot_demo(company,base),base)
            p=build_unit_demo(company,alt)
            c=run_pipeline(p,alt)
            compare(d,c)
            print("FORJA |",company,"| equivalência de MRP, capacidade, lotes e histórico")
            for key,value in c["snapshot"]["audit"].items():
                if "converted_rows" in value:
                    print(key,"linhas convertidas:",value["converted_rows"])
            print("Unidades canônicas: MP-RES KG, PA-A UN; bases fictícias, sem alteração do ERP.")
if __name__=="__main__":
    main()
