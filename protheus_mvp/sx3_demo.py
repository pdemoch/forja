"""Small deliberately partial synthetic dictionary; not a native SX3 dump."""
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline,complete
from normalizer import require
from sx3_catalog import audit,show

def extract(data,version="demo"):
    s=data["snapshot"]
    fields=data["profile"]["tables"]
    rows=[{"X3_ARQUIVO":"SB1","X3_CAMPO":"B1_COD","X3_TIPO":"C","X3_TAMANHO":15,"X3_DECIMAL":0,"X3_TITULO":"Produto","X3_DESCRIC":"Código fictício","X3_CONTEXT":"R"},
          {"X3_ARQUIVO":"SB2","X3_CAMPO":"B2_QATU","X3_TIPO":"N","X3_TAMANHO":14,"X3_DECIMAL":3,"X3_TITULO":"Saldo","X3_DESCRIC":"Saldo físico fictício","X3_CONTEXT":""},
          {"X3_ARQUIVO":"SC2","X3_CAMPO":"C2_VIRTUAL","X3_TIPO":"C","X3_TAMANHO":1,"X3_DECIMAL":0,"X3_TITULO":"Campo virtual fictício","X3_DESCRIC":"Não gravado","X3_CONTEXT":"V"}]
    bindings=[]
    for alias,logical,kind,native in (("SB1","B1_COD","sx3","B1_COD"),("SB2","B2_QATU","sx3","B2_QATU"),
                                      ("SC2","MVP_STATUS","derived",None),("MVP_CALENDAR","DAY","local",None)):
        bindings.append({"alias":alias,"logical_field":logical,"physical_field":fields[alias]["fields"][logical],"kind":kind,
                         "sx3_alias":alias if native else None,"sx3_field":native,"source":"Vínculo fictício, não homologado"})
    return {"company_id":s["company_id"],"as_of":s["snapshot_date"],"version":version,"profile_hash":s["profile_hash"],
            "release":"FIXTURE","source":"Dicionário fictício parcial","active_scope_attested":True,"rows":rows,"bindings":bindings}

def build_demo(company,path):
    p=build_strategy(company,path)
    data=run_pipeline(p,path)
    require(complete(data),"Pipeline incompleto")
    return data,extract(data)

def main():
    with tempfile.TemporaryDirectory() as tmp:
        for company in ("empresa_a","empresa_b"):
            data,raw=build_demo(company,Path(tmp)/(company+".sqlite"))
            show(audit(data,raw,"demo"))
if __name__=="__main__":
    main()
