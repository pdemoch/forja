"""Full SQLite fixture with configurable extra PA/MP pairs, shared resource.

Benchmark measures actual elapsed time on the machine running it. No SLA.
"""
import argparse
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path
from datetime import date,timedelta
from strategy_demo import build_strategy
from industrial_integrated import insert_fixture
from normalizer import require
from pipeline import run_pipeline,complete
from connectors import digest

def build_scale(company,path,pairs):
    require(type(pairs) is int and 1<=pairs<=2500,"Informe 1 a 2500 pares")
    p=build_strategy(company,path)
    roles=p["roles"]
    branch=lambda alias:p["tables"][alias]["branch_values"][0]
    rawloc=roles["warehouses"]["raw"][0]
    saleloc=roles["warehouses"]["sale"][0]
    flag=roles["planning_eligibility"]["include"][0]
    first=date.fromisoformat(p["snapshot_date"])
    with closing(sqlite3.connect(path)) as db,db:
        for i in range(pairs):
            pa="ESC-PA-"+str(i).zfill(5)
            mp="ESC-MP-"+str(i).zfill(5)
            pv="ESV"+str(i).zfill(5)
            pc="ESC"+str(i).zfill(5)
            rec=100000+2*i
            due=first+timedelta(days=20+i%40)
            while due.weekday()>=5:
                due+=timedelta(days=1)
            start=due-timedelta(days=1)
            while start.weekday()>=5:
                start-=timedelta(days=1)
            for j,(sku,kind,um,loc,lead,multiple,stock) in enumerate(((pa,"finished","UN",saleloc,1,10,0),(mp,"raw","KG",rawloc,3,25,5))):
                insert_fixture(db,"SB1",(branch("SB1"),sku,sku,roles["product_types"][kind][0],um,lead,0,multiple,multiple,flag," ",rec+j))
                if roles["product_parameters_source"]=="SBZ":
                    insert_fixture(db,"SBZ",(branch("SBZ"),sku,lead,0,multiple,multiple," ",rec+j))
                insert_fixture(db,"SB2",(branch("SB2"),sku,loc,stock,0,0," ",rec+j))
            insert_fixture(db,"SG1",(branch("SG1"),pa,mp,2,"20270101","20271231"," ",rec))
            insert_fixture(db,"SG2",(branch("SG2"),pa,"10","LINHA01",2,10," ",rec))
            insert_fixture(db,"SC5",(branch("SC5"),pv,"CLI001","01","20270101",roles["states"]["sales_open"][0]," ",rec))
            insert_fixture(db,"SC6",(branch("SC6"),pv,"01",pa,saleloc,20,0,due.strftime("%Y%m%d")," ",rec))
            insert_fixture(db,"SC4",(branch("SC4"),pa,due.strftime("%Y%m%d"),30," ",rec))
            if p["planning_strategy"]=="MTS":
                insert_fixture(db,"SC2",(branch("SC2"),"ESP"+str(i).zfill(5),"01","001",pa,saleloc,30,0,start.strftime("%Y%m%d"),due.strftime("%Y%m%d"),roles["states"]["production_planned"][0]," ",rec))
            db.execute("INSERT INTO SC7 (C7_FILIAL,C7_NUM,C7_ITEM,C7_PRODUTO,C7_LOCAL,C7_QUANT,C7_QUJE,C7_EMISSAO,C7_DATPRF,C7_FORNECE,C7_LOJA,MVP_STATUS,D_E_L_E_T_,R_E_C_N_O_) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (branch("SC7"),pc,"01",mp,rawloc,25,0,"20261220",start.strftime("%Y%m%d"),"F001","01",roles["states"]["purchase_pending"][0]," ",rec))
    p["company_id"]="escala_"+company
    p["company_name"]="Banco de escala fictício"
    return p

def benchmark(company,path,pairs):
    t=time.perf_counter()
    p=build_scale(company,path,pairs)
    construction=time.perf_counter()-t
    checksum=digest(path)
    t=time.perf_counter()
    d=run_pipeline(p,path)
    duration=time.perf_counter()-t
    require(complete(d),"Pipeline bloqueado: "+str(d["stages"]))
    require(checksum==digest(path),"Fonte de escala alterada")
    a=d["analysis"]
    return d,{"company":p["company_id"],"synthetic":True,"products":len(d["snapshot"]["data"]["products"]),"bom":len(d["snapshot"]["data"]["bom"]),
              "construction_seconds":round(construction,3),"calculation_seconds":round(duration,3),"database_bytes":path.stat().st_size,
              "proposals":len(a["original_plan"]["proposals"]),"allocations":len(a["allocations"]),
              "scenarios":{k:{"blocked_orders":sum(x["status"]=="blocked" for x in v["orders"]),
                               "skus_with_end_backlog":sum(q>0 for q in v["inventory"][-1]["commercial_backlog"].values()),
                               "days":len(v["inventory"])} for k,v in a["screens"].items()}}

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    a.add_argument("--pares",type=int,default=500)
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            _,result=benchmark(company,Path(tmp)/(company+".sqlite"),args.pares)
            print("FORJA | BENCHMARK FICTÍCIO",result)
if __name__=="__main__":
    main()
