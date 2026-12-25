import argparse
import tempfile
from pathlib import Path
from lot_demo import build_lot_demo
from pipeline import run_pipeline,complete
from normalizer import require
from quality_recovery import evaluate,show

def build_demo(company,path):
    p=build_lot_demo(company,path)
    d=run_pipeline(p,path)
    require(complete(d),"Pipeline bloqueado")
    s=d["snapshot"]
    common={"sku":"MP-RES","lot":p["roles"]["warehouses"]["raw"][0]+"/QUAR","unit":"KG","input_quantity":40,"resource":"MISTURA01","minutes":30,"release_days":1,
            "conversion_cost":80,"disposal_unit_cost":2,"quality_approval_source":"Ficha de recuperação e critério de liberação fictícios","no_additional_materials_attested":True}
    raw={"company_id":company,"as_of":s["snapshot_date"],"source":"Recuperação fictícia",
         "reference_costs":{sku:{"unit":unit,"unit_cost":cost,"source":"Referência fictícia"} for sku,unit,cost in (("MP-RES","KG",10),("MP-EMB","UN",1),("MP-EXC","KG",5))},
         "alternatives":[{"id":"recover_30","actions":[{**common,"id":"R30","recovered_quantity":30}]},{"id":"recover_zero","actions":[{**common,"id":"R0","recovered_quantity":0}]}]}
    return d,raw

def main():
    p=argparse.ArgumentParser()
    p.add_argument("company",choices=("empresa_a","empresa_b","all"))
    a=p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b") if a.company=="all" else (a.company,):
            d,raw=build_demo(company,Path(tmp)/(company+".sqlite"))
            show(evaluate(d,raw))
if __name__=="__main__":
    main()
