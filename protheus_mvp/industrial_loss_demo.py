"""Synthetic historical variance sample from reconciled closed OPs."""
import argparse
import tempfile
from pathlib import Path
from decimal import Decimal
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require
from financial import demo_inputs,evaluate_financial
from industrial_losses import show

def build_demo(company,path):
    profile=build_strategy(company,path)
    d=run_pipeline(profile,path)
    require(complete(d),"Pipeline bloqueado: "+str(d["stages"]))
    s=d["snapshot"]
    products=s["data"]["products"]
    eligible=[x for x in d["history"]["orders"] if x["kind"]=="manufacture" and x["eligible_closed_cohort"] and x["completed"]>=4 and x["last_posting"] is not None and x["last_posting"]>="2026-01-01"]
    require(bool(eligible),"Sem OP de demonstração conciliada")
    rows=[]
    for op in eligible:
        good=op["completed"]
        sku=op["sku"]
        key=op["id"]
        components=sorted({x["component"] for x in s["data"]["bom"] if x["parent"]==sku})
        require(bool(components),"OP fictícia sem componentes")
        rows.append({"op_id":key,"sku":sku,"unit":products[sku]["unit"],"completed_on":op["last_posting"],
                     "baseline_approved_on":"2026-01-01","baseline_source":"Ficha padrão fictícia anterior à OP",
                     "source":"Apontamento de qualidade fictício","evidence":key+"/quality",
                     "quantities":{"started":str(good+10),"first_pass_good":str(good-4),"direct_scrap":4,"sent_to_rework":10,"rework_recovered":4,"rework_scrap":6},
                     "standard_yield":"0.95","materials_complete_attested":True,
                     "materials":[{"sku":component,"unit":products[component]["unit"],"actual_quantity":str(good*2+10),
                                   "actual_cost":str((good*2+10)*11),"standard_quantity_per_good":2,"standard_unit_cost":10,
                                   "source":"Consumo e padrão históricos fictícios","evidence":key+"/material/"+component} for component in components],
                     "conversion":{"standard_per_good":2,"ordinary_actual":str(good*2+20),"rework_actual":35,"disposal_actual":15,
                                   "source":"Conversão fictícia segregada","evidence":key+"/conversion","no_overlap_attested":True}})
    raw={"company_id":company,"as_of":s["snapshot_date"],"currency":"BRL","period_start":"2026-01-01","source":"Amostra industrial fictícia","scope_complete":False,"orders":rows}
    return d,raw

def main():
    a=argparse.ArgumentParser()
    a.add_argument("company",choices=("empresa_a","empresa_b","all"))
    args=a.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if args.company=="all" else (args.company,):
            d,raw=build_demo(company,Path(tmp)/(company+".sqlite"))
            fin=demo_inputs(company)
            fin["industrial_losses"]=raw
            print("FORJA | DADOS FICTÍCIOS")
            show(evaluate_financial(d,fin)["industrial_loss_audit"])
if __name__=="__main__":
    main()
