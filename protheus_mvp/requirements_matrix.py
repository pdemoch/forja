"""Export exact source requirements for a supplied profile, not an SX3 claim."""
import argparse
import csv
import json
from pathlib import Path
from normalizer import require,ConfigurationError
from pipeline import requirements
from connectors import layout

ROOT=Path(__file__).resolve().parent
HEADERS=("alias_logico","campo_logico","coluna_fisica_mapeada","fonte_fisica_mapeada","filial_fisica",
         "tipo_contrato","natureza","finalidade","modulo","responsavel","grao_chave_candidata",
         "impacto_ausencia","evidencia_sx3","status_homologacao")

def catalog():
    return json.loads((ROOT/"implementation"/"field_catalog.json").read_text(encoding="utf-8"))

def matrix(profile):
    req=requirements(profile)
    physical=layout(profile) # rejects missing/ambiguous mappings
    meta=catalog()
    out=[]
    for alias,fields in sorted(req.items()):
        cfg=profile["tables"][alias]
        t=meta.get(alias,{})
        def add(logical,col,role=None):
            v=t.get("fields",{}).get(logical,{})
            out.append(dict(zip(HEADERS,(alias,logical,col,physical[alias]["source"],physical[alias]["branch"],
                v.get("type","homologar"),v.get("kind","projection" if alias.startswith("MVP_") or logical.startswith("MVP_") else "unclassified"),
                role or v.get("purpose","Campo adicional exigido pelo perfil; homologar semântica"),
                t.get("module","Perfil / integração"),t.get("owner","TI + área responsável"),
                t.get("grain","Homologar identidade na origem"),t.get("absence","Leitura ou módulo dependente indisponível"),
                "","pendente"))))
        mapped=set()
        for logical in sorted(fields):
            col=cfg["fields"][logical]
            add(logical,col);mapped.add(col)
        for label,key in (("FILTRO_FILIAL","branch_field"),("FILTRO_EXCLUSAO","deleted_field")):
            col=cfg[key]
            if col not in mapped:
                add(label,col,"Filial física (inclusive branco compartilhado)" if key=="branch_field" else "Exclusão lógica conforme perfil")
                mapped.add(col)
        require(mapped==set(physical[alias]["columns"]),"Matriz diverge do layout de extração")
    return out

def excel_safe(value):
    # CSV is an inspection aid, never use it as input to the ERP adapter.
    s=str(value)
    return "'"+s if s.lstrip().startswith(("=","+","-","@")) or s.startswith(("\t","\r","\n")) else s

def export(profile,destination):
    rows=matrix(profile)
    with Path(destination).open("x",encoding="utf-8-sig",newline="") as fd:
        w=csv.DictWriter(fd,fieldnames=HEADERS,delimiter=";")
        w.writeheader()
        w.writerows({k:excel_safe(v) for k,v in row.items()} for row in rows)
    return len(rows)

def main():
    p=argparse.ArgumentParser(description="FORJA | matriz de requisitos do perfil")
    p.add_argument("--perfil",type=Path,required=True)
    p.add_argument("--destino",type=Path,required=True)
    args=p.parse_args()
    try:
        profile=json.loads(args.perfil.read_text(encoding="utf-8"))
        print("Campos/filtros exportados:",export(profile,args.destino))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
