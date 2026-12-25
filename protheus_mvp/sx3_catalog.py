"""Installation-specific SX3 metadata: explicit mappings, no executable expressions.

The input is a scoped, active-row extract supplied by the installation owner.
No SQL, ADVPL evaluation, automatic mapping changes or ERP writes.
"""
import argparse
import re
from collections import Counter
from pathlib import Path
from normalizer import require,text,ConfigurationError
from pipeline import requirements,complete
from synchronization import sha
from connectors import read_json

COLUMNS={"X3_ARQUIVO","X3_CAMPO","X3_TIPO","X3_TAMANHO","X3_DECIMAL","X3_TITULO","X3_DESCRIC","X3_CONTEXT"}
CODE=re.compile(r"[A-Z0-9_]{1,64}",re.ASCII)

def code(x,label):
    v=text(x,label).upper()
    require(CODE.fullmatch(v) is not None,label+" inválido")
    return v

def integer(x,label,maximum,blank_zero=False):
    if blank_zero and isinstance(x,str) and not x.strip():
        return 0
    require(type(x) is int or (isinstance(x,str) and x.strip().isascii() and x.strip().isdigit()),label+" inválido")
    v=int(x)
    require(0<=v<=maximum,label+" fora do limite")
    return v

def label(x,maximum):
    require(isinstance(x,str) and len(x)<=maximum and all(ord(c)>=32 or c in "\r\n\t" for c in x),"Texto SX3 inválido")
    return " ".join(x.split())

def audit(data,raw,version):
    require(complete(data),"Pipeline indisponível")
    snap=data["snapshot"]
    profile=data["profile"]
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","version","profile_hash","release","source","active_scope_attested","rows","bindings"},"Extrato SX3 incompleto")
    require(raw["company_id"]==snap["company_id"] and raw["as_of"]==snap["snapshot_date"] and raw["version"]==version and raw["profile_hash"]==snap["profile_hash"],"SX3 de outra empresa, versão ou perfil")
    require(raw["active_scope_attested"] is True,"Declare extrato de linhas ativas do escopo homologado")
    release=text(raw["release"],"Release da instalação")
    source=text(raw["source"],"Fonte SX3")
    require(isinstance(raw["rows"],list) and len(raw["rows"])<=100000,"Limite de linhas SX3 excedido")
    require(isinstance(raw["bindings"],list) and len(raw["bindings"])<=10000,"Limite de vínculos excedido")
    index={}
    for x in raw["rows"]:
        require(isinstance(x,dict) and set(x)==COLUMNS,"Linha SX3 deve conter apenas metadados permitidos")
        alias=code(x["X3_ARQUIVO"],"Alias SX3")
        field=code(x["X3_CAMPO"],"Campo SX3")
        key=alias,field
        require(key not in index,"Campo SX3 duplicado: "+alias+"."+field)
        typ=code(x["X3_TIPO"],"Tipo SX3")
        require(isinstance(x["X3_CONTEXT"],str),"Contexto SX3 inválido")
        ctx=x["X3_CONTEXT"].strip().upper()
        # Unknown context is not treated as physical.
        context="physical" if ctx in ("","R") else "virtual" if ctx=="V" else "unknown"
        length=integer(x["X3_TAMANHO"],"Tamanho SX3",1000000)
        decimals=integer(x["X3_DECIMAL"],"Decimais SX3",1000,True)
        require(decimals<=length,"Decimais excedem tamanho")
        index[key]={"alias":alias,"field":field,"type":typ,"length":length,"decimals":decimals,
                    "context":context,"title":label(x["X3_TITULO"],500),"description":label(x["X3_DESCRIC"],2000)}
    req=requirements(profile)
    expected={(a,k) for a,fields in req.items() for k in fields}
    bindings={}
    for x in raw["bindings"]:
        require(isinstance(x,dict) and set(x)=={"alias","logical_field","physical_field","kind","sx3_alias","sx3_field","source"},"Vínculo SX3 incompleto")
        key=x["alias"],x["logical_field"]
        require(key in expected and key not in bindings,"Vínculo não requerido ou duplicado")
        mapped=profile["tables"].get(key[0],{}).get("fields",{}).get(key[1])
        require(isinstance(mapped,str) and x["physical_field"]==mapped,"Vínculo diverge do perfil")
        require(x["kind"] in ("sx3","derived","local"),"Origem de campo inválida")
        native=None
        if x["kind"]=="sx3":
            native=(code(x["sx3_alias"],"Alias vinculado"),code(x["sx3_field"],"Campo vinculado"))
        else:
            require(x["sx3_alias"] is None and x["sx3_field"] is None,"Campo local/derivado não pode declarar coluna SX3")
        bindings[key]={"kind":x["kind"],"native":native,"source":text(x["source"],"Evidência do vínculo")}
    records=[]
    for alias,field in sorted(expected):
        mapped=profile["tables"].get(alias,{}).get("fields",{}).get(field)
        b=bindings.get((alias,field))
        meta=None
        if b is None:
            status="unmapped_profile" if mapped is None else "binding_missing"
        elif b["kind"]!="sx3":
            status=b["kind"]+"_declared"
        else:
            meta=index.get(b["native"])
            status="sx3_missing" if meta is None else "sx3_physical_declared" if meta["context"]=="physical" else "sx3_not_physical"
        records.append({"alias":alias,"logical_field":field,"physical_field":mapped,"status":status,
                        "binding":b,"metadata":meta})
    counts=dict(Counter(x["status"] for x in records))
    covered={"sx3_physical_declared","derived_declared","local_declared"}
    return {"company":snap["company_id"],"as_of":snap["snapshot_date"],"version":version,"profile_hash":snap["profile_hash"],
            "release":release,"source":source,"fingerprint":sha(raw),"dictionary_fields":len(index),"required_fields":len(records),
            "counts":counts,"mapping_metadata_covered":all(x["status"] in covered for x in records),"records":records,
            "catalog":[index[k] for k in sorted(index)],
            "limitations":["Metadados e vínculos declarados não comprovam semântica, tipos físicos, presença na base ou completude do ERP.",
                           "Campos virtuais não são colunas físicas; vínculos locais/derivados exigem regra externa homologada.",
                           "A auditoria não altera o perfil, não executa expressões SX3 nem autoriza consulta arbitrária."]}

def show(report):
    print("FORJA | SX3 |",report["company"],report["version"],report["release"])
    print("Campos no extrato:",report["dictionary_fields"],"| Requeridos:",report["required_fields"],"| Cobertura declarada:",report["counts"])
    for x in report["records"]:
        print(x["alias"]+"."+x["logical_field"],"|",x["physical_field"],"|",x["status"])
    print("SHA256:",report["fingerprint"])
    for line in report["limitations"]:
        print("-",line)

def main():
    p=argparse.ArgumentParser(description="FORJA | auditoria local de metadados SX3")
    p.add_argument("company")
    p.add_argument("--raiz",type=Path,required=True)
    p.add_argument("--acessos",type=Path,required=True)
    p.add_argument("--usuario",required=True)
    p.add_argument("--extrato",type=Path,required=True)
    a=p.parse_args()
    try:
        import getpass
        from local_access import Access
        from active_workspace import load
        Access(a.acessos).authenticate(a.usuario,getpass.getpass("Senha: "),a.company,{"admin"})
        w=load(a.raiz,a.company)
        show(audit(w["data"],read_json(a.extrato),w["version"]))
    except (ConfigurationError,ValueError,TypeError,KeyError,OSError) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
