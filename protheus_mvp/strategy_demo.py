"""90-day MTS/MTO fixtures, isolated from the original regression databases."""
import argparse
import csv
import json
import sqlite3
import tempfile
from collections import defaultdict
from contextlib import closing
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path

from build_db import build
from normalizer import ROOT, ConfigurationError, ident, load_profile, normalize, require
from planner import plan
from constraints import read_capacity,screen
from supply_scenarios import reuse_pending

def build_strategy(company,path):
    profile=load_profile(company)
    config=json.loads((ROOT/"strategy"/(company+".json")).read_text(encoding="utf-8"))
    profile["planning_strategy"]=config["planning_strategy"]
    profile["horizon_days"]=config["horizon_days"]
    if "production_planned" in config:
        profile["roles"]["states"]["production_planned"]=config["production_planned"]
    build(company,path)
    schema=json.loads((ROOT/"schema.json").read_text(encoding="utf-8"))
    with closing(sqlite3.connect(path)) as db,db:
        for file in sorted((ROOT/"strategy"/company).glob("*.csv")):
            table=file.stem
            columns=schema[table]
            with file.open(encoding="utf-8",newline="") as stream:
                reader=csv.DictReader(stream)
                require(reader.fieldnames==list(columns),"Cabeçalho inválido: "+table)
                values=[[float(r[c]) if t=="REAL" else int(r[c]) if t=="INTEGER" else r[c] for c,t in columns.items()] for r in reader]
            db.executemany("INSERT INTO "+ident(table)+" VALUES ("+",".join("?" for _ in columns)+")",values)
        # Synthetic extension only. Real calendar must come from client.
        first=date.fromisoformat(profile["snapshot_date"])
        last=first+timedelta(days=profile["horizon_days"]-1)
        resources=[r[0] for r in db.execute("SELECT DISTINCT RESOURCE FROM MVP_CALENDAR")]
        branch=profile["tables"]["MVP_CALENDAR"]["branch_values"][0]
        next_id=db.execute("SELECT MAX(R_E_C_N_O_) FROM MVP_CALENDAR").fetchone()[0]+1
        for n in range((last-first).days+1):
            d=first+timedelta(days=n)
            key=d.strftime("%Y%m%d")
            for resource in resources:
                if db.execute("SELECT 1 FROM MVP_CALENDAR WHERE BRANCH=? AND DAY=? AND RESOURCE=?",(branch,key,resource)).fetchone():
                    continue
                db.execute("INSERT INTO MVP_CALENDAR VALUES (?,?,?,?,?,?)",(branch,key,resource,480 if d.weekday()<5 else 0," ",next_id))
                next_id+=1
    return profile

def analyze(company,path):
    profile=build_strategy(company,path)
    snapshot=normalize(profile,path)
    basis=profile["planning_schedule"]["day_basis"]
    routes,calendar=read_capacity(profile,path,snapshot)
    integrated=reuse_pending(snapshot,basis)
    original=integrated["original_plan"]
    simulated=integrated["scenario_plan"]
    checked=screen(snapshot,original,routes,calendar,False)
    alternative=screen(integrated["scenario_snapshot"],simulated,routes,calendar,True)
    return {"snapshot":snapshot,"original":original,"integrated":integrated,"fixed":checked,"alternative":alternative}

def show(result):
    s,p=result["snapshot"],result["original"]
    print("FORJA | Estratégia:",s["planning_strategy"],"|",s["company_id"],"|",s["snapshot_date"],"a",s["horizon_end"])
    print("\nCARTEIRA MESTRE NÃO EXPLODIDA | OP | SKU | Qtd | Início | Fim")
    for r in s["data"].get("planned_production",[]):
        print(r["id"],"|",r["sku"],"|",r["quantity"],"|",r["start"],"|",r["due"])
    print("\nCONSUMO VIRTUAL DIRETO DAS OPs PLANEJADAS | Data | Componente | Qtd | OP")
    for sku,inv in sorted(p["inventory"].items()):
        for row in inv["days"]:
            for ev in row["demand_sources"]:
                if ev["origin"]=="planned_parent":
                    print(row["date"],"|",sku,"|",ev["quantity"],"|",ev["ref"])
    print("\nNECESSIDADES TEÓRICAS | Tipo | SKU | Qtd | Início/emissão | Fim/recebimento")
    for r in p["proposals"]:
        print(r["kind"],"|",r["sku"],"|",r["quantity"],"|",r["release_date"],"|",r["receipt_date"])
    print("\nNEGOCIAÇÃO DE PEDIDOS EXISTENTES (hipótese)")
    for r in result["integrated"]["allocations"]:
        print(r["order_id"],"|",r["sku"],"|",r["quantity"],"|",r["original_due"],"->",r["due"])
    print("\nCOMPRAS NOVAS POR SKU E MÊS DE RECEBIMENTO | Original / Após hipótese")
    totals=defaultdict(lambda:[Decimal(0),Decimal(0)])
    for i,plan_result in enumerate((p,result["integrated"]["scenario_plan"])):
        for r in plan_result["proposals"]:
            if r["kind"]=="purchase":
                totals[r["sku"],r["receipt_date"][:7]][i]+=r["quantity"]
    for (sku,month),(a,b) in sorted(totals.items()):
        print(sku,"|",month,"|",a,"/",b)
    print("\nRISCO DE ESTOQUE | SKU | Primeira insuficiência da exposição | Déficit máximo")
    for sku,r in sorted(p["inventory"].items()):
        print(sku,"|",r["exposure_first_shortage"] or "—","|",r["max_exposure_deficit"],r["unit"])
    for label,key in (("Somente recebimentos confirmados","fixed"),("Negociação + novas compras","alternative")):
        check=result[key]
        print("\nTRIAGEM:",label)
        for r in check["orders"]:
            if r["origin"]=="planned":
                print(r["id"],"|",r["status"],"|",", ".join(e["type"] for e in r["reasons"]))
        print("OPs bloqueadas:",sum(r["status"]=="blocked" for r in check["orders"]))
    for a in p["alerts"]:
        if a["type"]=="mts_master_schedule_gap":
            print("REVISAR PLANO MESTRE:",a["sku"],"|",a["date"])
    print("\nSimulação sintética: OPs planejadas são entradas alvo, não estoque confirmado; sem escrita no ERP.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=["empresa_a","empresa_b"])
    args=parser.parse_args()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            show(analyze(args.company,Path(tmp)/"strategy.sqlite"))
    except (ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
