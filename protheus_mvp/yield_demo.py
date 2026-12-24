"""Independent demo of good output vs gross process, without ERP writes."""
import argparse
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require

def build_yield_demo(company,path):
    p=build_strategy(company,path)
    common={"unit":"UN","bom_basis":"gross_started","existing_capacity_basis":"remaining_good","source":"Rendimento hipotético, unidade de saída boa"}
    p["production_yield"]={"items":{
        "PI-BASE":{**common,"yield_rate":"0.80","process_multiple":1},
        "PA-A":{**common,"yield_rate":"0.90","process_multiple":5}}}
    return p

def show(d):
    print("FORJA | RENDIMENTO INDUSTRIAL |",d["company"],"| DADOS FICTÍCIOS")
    print("Etapas:",d["stages"])
    require(complete(d),"Pipeline não concluído")
    for x in d["analysis"]["original_plan"]["proposals"]:
        if "process_quantity" in x:
            print("PROPOSTA",x["sku"],x["need_date"],"| saída boa:",x["quantity"],"| bruto:",x["process_quantity"],"| perda esperada:",x["expected_scrap_quantity"],"| saída extra não creditada:",x["uncredited_good_quantity"])
    for name,screen in d["analysis"]["screens"].items():
        print("CENÁRIO",name)
        for x in screen["orders"]:
            if "process_quantity" in x:
                print(x["id"],x["status"],"| saída:",x["quantity"],"| bruto:",x["process_quantity"],"| carga:",x.get("load_minutes"))
    print("Perda esperada não é baixa real; não duplicar custo do insumo nem reexplodir empenhos de OP existente.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=("empresa_a","empresa_b"))
    a=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        db=Path(tmp)/"fixture.sqlite"
        show(run_pipeline(build_yield_demo(a.company,db),db))
if __name__=="__main__":
    main()
