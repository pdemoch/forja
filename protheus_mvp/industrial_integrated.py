"""Four full synthetic SQLite variants with more products and supplier choices.

Reuse structural schemas, not assumptions of real Protheus deployments.
"""
import argparse
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
from lot_demo import build_lot_demo
from pipeline import run_pipeline,complete
from normalizer import require,ident
from supplier_portfolio import evaluate,show

PROFILES={
    "gama":{"base":"empresa_a","name":"Gama — alimentos","suffix":"GAM","short_days":8,"long_days":35,"blocked":10,"opening_expiry":"20270110","qty":40,"setup":35},
    "delta":{"base":"empresa_b","name":"Delta — farmacêutica","suffix":"DEL","short_days":10,"long_days":45,"blocked":30,"opening_expiry":"20270120","qty":20,"setup":60},
    "epsilon":{"base":"empresa_a","name":"Epsilon — química","suffix":"EPS","short_days":5,"long_days":40,"blocked":5,"opening_expiry":"20270108","qty":60,"setup":45},
    "zeta":{"base":"empresa_b","name":"Zeta — componentes","suffix":"ZET","short_days":120,"long_days":180,"blocked":0,"opening_expiry":"20270430","qty":30,"setup":100},
}

INSERT_COLUMNS = {
    "SB1":"B1_FILIAL B1_COD B1_DESC B1_TIPO B1_UM B1_PE B1_EMIN B1_LOTE B1_LE B1_MRP D_E_L_E_T_ R_E_C_N_O_".split(),
    "SBZ":"BZ_FILIAL BZ_COD BZ_PE BZ_EMIN BZ_LOTE BZ_LE D_E_L_E_T_ R_E_C_N_O_".split(),
    "SB2":"B2_FILIAL B2_COD B2_LOCAL B2_QATU B2_QEMP B2_RESERVA D_E_L_E_T_ R_E_C_N_O_".split(),
    "SB8":"B8_FILIAL B8_PRODUTO B8_LOCAL B8_LOTECTL B8_SALDO B8_DTVALID MVP_QUALITY D_E_L_E_T_ R_E_C_N_O_".split(),
    "SG1":"G1_FILIAL G1_COD G1_COMP G1_QUANT G1_INI G1_FIM D_E_L_E_T_ R_E_C_N_O_".split(),
    "SG2":"G2_FILIAL G2_PRODUTO G2_OPERAC G2_RECURSO MVP_MIN_PER_UNIT MVP_SETUP_MIN D_E_L_E_T_ R_E_C_N_O_".split(),
    "SC5":"C5_FILIAL C5_NUM C5_CLIENTE C5_LOJACLI C5_EMISSAO MVP_STATUS D_E_L_E_T_ R_E_C_N_O_".split(),
    "SC6":"C6_FILIAL C6_NUM C6_ITEM C6_PRODUTO C6_LOCAL C6_QTDVEN C6_QTDENT C6_ENTREG D_E_L_E_T_ R_E_C_N_O_".split(),
    "SC4":"C4_FILIAL C4_PRODUTO MVP_FORECAST_DATE MVP_FORECAST_QTY D_E_L_E_T_ R_E_C_N_O_".split(),
    "SC2":"C2_FILIAL C2_NUM C2_ITEM C2_SEQUEN C2_PRODUTO C2_LOCAL C2_QUANT C2_QUJE C2_DATPRI C2_DATPRF MVP_STATUS D_E_L_E_T_ R_E_C_N_O_".split(),
    "SA2":"A2_FILIAL A2_COD A2_LOJA A2_NOME D_E_L_E_T_ R_E_C_N_O_".split(),
    "SA5":"A5_FILIAL A5_PRODUTO A5_FORNECE A5_LOJA MVP_LEAD_DAYS D_E_L_E_T_ R_E_C_N_O_".split(),
}

def insert_fixture(db,table,values):
    """Explicit column contract; never maintain a separate placeholder count."""
    columns=INSERT_COLUMNS[table]
    actual={x[1] for x in db.execute("PRAGMA table_info("+ident(table)+")")}
    require(actual==set(columns),"Schema de fixture divergente: "+table)
    require(len(values)==len(columns),"Quantidade de valores divergente: "+table)
    db.execute("INSERT INTO "+ident(table)+" ("+",".join(ident(c) for c in columns)+") VALUES ("+",".join("?" for _ in columns)+")",values)

def build_industrial(name,path):
    cfg=PROFILES[name]
    p=build_lot_demo(cfg["base"],path)
    p["company_id"]="empresa_"+name
    p["company_name"]=cfg["name"]+" (fictícia)"
    raw,pa="MP-"+cfg["suffix"],"PA-"+cfg["suffix"]
    roles=p["roles"]
    b=lambda alias:p["tables"][alias]["branch_values"][0]
    raw_loc=roles["warehouses"]["raw"][0]
    sale_loc=roles["warehouses"]["sale"][0]
    enabled=roles["planning_eligibility"]["include"][0]
    with closing(sqlite3.connect(path)) as db,db:
        for i,(sku,kind,unit,loc,lead,multiple,stock) in enumerate(((raw,"raw","KG",raw_loc,5,25,30),(pa,"finished","UN",sale_loc,1,10,0)),501):
            insert_fixture(db,"SB1",(b("SB1"),sku,"Produto "+sku,roles["product_types"][kind][0],unit,lead,0,multiple,multiple,enabled," ",i))
            if roles["product_parameters_source"]=="SBZ":
                insert_fixture(db,"SBZ",(b("SBZ"),sku,lead,0,multiple,multiple," ",i))
            insert_fixture(db,"SB2",(b("SB2"),sku,loc,stock,0,0," ",i))
        for i,(q,quality) in enumerate(((30-cfg["blocked"],"OK"),(cfg["blocked"],"BLOCKED")),501):
            if q:
                insert_fixture(db,"SB8",(b("SB8"),raw,raw_loc,"L"+str(i),q,cfg["opening_expiry"],quality," ",i))
        insert_fixture(db,"SG1",(b("SG1"),pa,raw,1,"20270101","20271231"," ",501))
        insert_fixture(db,"SG2",(b("SG2"),pa,"10","LINHA01",2,cfg["setup"]," ",501))
        insert_fixture(db,"SC5",(b("SC5"),"PV0501","CLI001","01","20270101",roles["states"]["sales_open"][0]," ",501))
        insert_fixture(db,"SC6",(b("SC6"),"PV0501","01",pa,sale_loc,20,0,"20270120"," ",501))
        insert_fixture(db,"SC4",(b("SC4"),pa,"20270120",cfg["qty"]," ",501))
        if p["planning_strategy"]=="MTS":
            insert_fixture(db,"SC2",(b("SC2"),"PL0501","01","001",pa,sale_loc,cfg["qty"],0,"20270118","20270119",roles["states"]["production_planned"][0]," ",501))
        insert_fixture(db,"SA2",(b("SA2"),"F002","01","Fornecedor alternativo fictício"," ",501))
        insert_fixture(db,"SA5",(b("SA5"),raw,"F001","01",5," ",501))
        insert_fixture(db,"SA5",(b("SA5"),raw,"F002","01",2," ",502))
    p["lot_control"]["items"][raw]={"unit":"KG","new_shelf_days":cfg["short_days"],"commercial_min_days":0,"receipt_expiry":{},"source":"Premissa fictícia"}
    p["lot_control"]["items"][pa]={"unit":"UN","new_shelf_days":30,"commercial_min_days":7,"receipt_expiry":{},"source":"Premissa fictícia"}
    p["supply_parameters"]={"items":{raw:{"unit":"KG","minimum_lot":100,"lot_multiple":25,"supplier_code":"F001","supplier_store":"01",
                                           "request_to_order_days":2,"order_approval_days":1,"dispatch_days":1,"source":"Política fictícia padrão"}}}
    common={"unit":"KG","supplier_store":"01","request_to_order_days":2,"order_approval_days":1,"dispatch_days":1,"source":"Cotação fictícia, sem promessa de entrega"}
    terms={"company_id":p["company_id"],"as_of":p["snapshot_date"],"source":"Estudo fictício "+cfg["name"],"max_combinations":8,
           "reference_costs":{sku:{"unit":unit,"unit_cost":cost,"source":"Referência fictícia"} for sku,unit,cost in (("MP-RES","KG",10),("MP-EMB","UN",1),("MP-EXC","KG",5))},
           "options":{raw:[{**common,"id":"lote_padrao","supplier_code":"F001","minimum_lot":100,"lot_multiple":25,"unit_cost":10,"max_horizon_quantity":10000,"new_shelf_days":cfg["short_days"]},
                           {**common,"id":"lote_flexivel","supplier_code":"F002","minimum_lot":10,"lot_multiple":5,"unit_cost":14,"max_horizon_quantity":10000,"new_shelf_days":cfg["long_days"]}]}}
    return p,terms

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("company",choices=tuple(PROFILES)+("all",))
    args=parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        for name in PROFILES if args.company=="all" else (args.company,):
            db=Path(tmp)/(name+".sqlite")
            p,terms=build_industrial(name,db)
            d=run_pipeline(p,db)
            print("\nFORJA | BANCO INDUSTRIAL INTEGRADO |",p["company_name"])
            print("Etapas:",d["stages"])
            require(complete(d),"Pipeline bloqueado: "+name)
            print("Produtos:",len(d["snapshot"]["data"]["products"]),"| Estratégia:",p["planning_strategy"])
            show(evaluate(p,db,terms))
if __name__=="__main__":
    main()
