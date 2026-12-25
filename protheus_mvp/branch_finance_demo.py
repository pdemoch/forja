import tempfile
from branch_demo import build_demo as branches
from financial import demo_inputs
from branch_finance import evaluate,show

def build_demo(root):
    a,b,raw=branches(root,commercial=True)
    finance={}
    policies={}
    for d in (a,b):
        s=d["snapshot"];key=s["company_id"];data=s["data"]
        fin=demo_inputs(key)
        fin["cashflow"]["opening_cash"]=100000
        finance[key]=fin
        lots={}
        def add(sku,row):
            # Deliberately different branch reference values: the destination
            # must inherit the source lot cost rather than its own rate.
            rate=6 if row["id"].endswith("/EXTRA") else 8 if key=="filial_origem" else 12
            lots.setdefault(sku,{})[row["id"]]={"unit":data["products"][sku]["unit"],"unit_cost":rate,"source":"Custo fictício"}
        for sku,rows in data["lot_control"]["opening"].items():
            for row in rows:
                add(sku,row)
        for row in data["lot_control"]["exclusions"]:
            add(row["sku"],row)
        policies[key]={"source":"Política fictícia","minimum_cash":0,"max_candidates":36,"supplier_payment_days":{},
                       "disposal":{sku:{"unit":data["products"][sku]["unit"],"unit_cost":2,"payment_days":5,"source":"Descarte fictício"} for sku in data["lot_control"]["policy"]},
                       "lot_costing":{"source":"Custos fictícios","opening_lots":lots,"production":{"PA-A":{"unit":"UN","unit_cost":23,"source":"Referência fictícia"}}},
                       "manufacturing_costing":{"source":"Custeio fictício",
                           "conversion":{sku:{"unit":x["unit"],"per_started_unit":2,"fixed_per_op":15,"source":"Conversão fictícia"} for sku,x in data["products"].items() if x["kind"] in ("finished","intermediate")},
                           "opening_wip":{"existing/"+x["id"]:{"amount":50,"source":"WIP fictício"} for x in data["production"]},
                           "order_prices":{x["id"]:{"unit":data["products"][x["sku"]]["unit"],"net_price":fin["items"][x["sku"]]["sale_net_price"],"source":"Preço fictício"} for x in data["sales"]}}}
    return a,b,raw,finance,policies,{"source":"Segregação fictícia","disjoint_external_flows_attested":True,"no_cash_pooling":True}

def main():
    with tempfile.TemporaryDirectory() as tmp:
        show(evaluate(*build_demo(tmp)))
if __name__=="__main__":
    main()
