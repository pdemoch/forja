"""Read-only extraction contract and isolated snapshot import.

First adapters: mapped CSV bundle and SQLite reference source. No direct
Oracle/SQL Server/REST connection or native Protheus status derivation yet.
"""
import argparse
import copy
import csv
import hashlib
import json
import shutil
import sqlite3
from contextlib import closing
from datetime import datetime,timezone
from pathlib import Path

from normalizer import ConfigurationError,ident,require,text
from pipeline import requirements,run_pipeline,STAGE_NAMES

VERSION=1

def digest(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write_json(path,value):
    Path(path).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")

def profile_digest(profile):
    return hashlib.sha256(json.dumps(profile,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode("utf-8")).hexdigest()

def layout(profile):
    result={}
    seen=set()
    for alias,fields in sorted(requirements(profile).items()):
        cfg=profile["tables"][alias]
        require(alias.isascii() and alias.replace("_","").isalnum(),"Alias lógico inválido")
        source=text(cfg["source"],"Tabela física")
        require(source.casefold() not in seen,"Tabela física compartilhada entre aliases não suportada nesta versão: "+source)
        seen.add(source.casefold())
        branch=cfg["branch_values"]
        require(isinstance(branch,list) and len(branch)==1 and isinstance(branch[0],str),alias+": uma filial por tabela")
        require(set(fields)<=set(cfg["fields"]),alias+": mapeamento incompleto")
        cols=[cfg["fields"][f] for f in sorted(fields)]
        require(all(isinstance(c,str) and c for c in cols) and len({c.casefold() for c in cols})==len(cols),alias+": mapeamento ambíguo")
        for col in (cfg["branch_field"],cfg["deleted_field"]):
            ident(col)
            if col not in cols:
                cols.append(col)
        require(len({c.casefold() for c in cols})==len(cols),alias+": colunas físicas conflitantes")
        result[alias]={"source":source,"columns":cols,"branch_field":cfg["branch_field"],"branch":branch[0]}
    return result

def create_bundle(profile,source_database,destination):
    """Reference extractor: one read-only SQLite transaction, SELECT only."""
    path=Path(source_database).resolve()
    require(path.is_file(),"Banco de origem inexistente")
    mapping=layout(profile)
    dest=Path(destination)
    dest.mkdir(parents=True,exist_ok=False)
    try:
        tables={}
        with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
            db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN")
            for alias,s in mapping.items():
                source=s["source"]
                cols=s["columns"]
                try:
                    available={r[1] for r in db.execute("PRAGMA table_info("+ident(source)+")")}
                    require(set(cols)<=available,alias+": tabela ou campos físicos ausentes")
                    query="SELECT "+",".join(map(ident,cols))+" FROM "+ident(source)+" WHERE "+ident(s["branch_field"])+"=?"
                    count=0
                    csv_path=dest/(alias+".csv")
                    with csv_path.open("w",encoding="utf-8",newline="") as f:
                        writer=csv.writer(f)
                        writer.writerow(cols)
                        for row in db.execute(query,(s["branch"],)):
                            require(all(v is not None and not isinstance(v,bytes) for v in row),alias+": NULL ou binário não suportado no contrato CSV")
                            writer.writerow(row)
                            count+=1
                    tables[alias]={"status":"available","rows":count,"sha256":digest(csv_path)}
                except (ConfigurationError,sqlite3.Error) as exc:
                    (dest/(alias+".csv")).unlink(missing_ok=True)
                    tables[alias]={"status":"unavailable","reason":str(exc)}
        manifest={"version":VERSION,"company_id":profile["company_id"],"snapshot_date":profile["snapshot_date"],
                  "profile_sha256":profile_digest(profile),"source_kind":"sqlite_reference",
                  "extracted_at":datetime.now(timezone.utc).isoformat(),"tables":tables}
        write_json(dest/"manifest.json",manifest)
        return manifest
    except Exception:
        shutil.rmtree(dest)
        raise

def import_bundle(profile,bundle,destination):
    """Import physical columns as text (no loss of decimal digits/leading zeroes).

    A manifest explicitly distinguishes unavailable data from zero rows.
    Reject changed content and never overwrite a previous import.
    """
    bundle=Path(bundle)
    manifest=read_json(bundle/"manifest.json")
    mapping=layout(profile)
    require(manifest["version"]==VERSION,"Versão de pacote não suportada")
    require(manifest["company_id"]==profile["company_id"] and manifest["snapshot_date"]==profile["snapshot_date"],"Empresa ou data-base divergente")
    require(manifest["profile_sha256"]==profile_digest(profile),"Perfil divergente do pacote")
    require(set(manifest["tables"])==set(mapping),"Inventário de tabelas do pacote incompleto")
    text(manifest["source_kind"],"Origem")
    extracted=datetime.fromisoformat(manifest["extracted_at"])
    require(extracted.tzinfo is not None,"Data de extração deve incluir fuso horário")
    dest=Path(destination)
    dest.mkdir(parents=True,exist_ok=False)
    try:
        work=dest/"snapshot.sqlite"
        with closing(sqlite3.connect(work)) as db,db:
            for alias,s in mapping.items():
                entry=manifest["tables"][alias]
                path=bundle/(alias+".csv")
                if entry["status"]=="unavailable":
                    text(entry["reason"],alias+" motivo")
                    require(not path.exists(),alias+": arquivo presente mas marcado indisponível")
                    continue
                require(entry["status"]=="available",alias+": situação inválida")
                require(type(entry["rows"]) is int and entry["rows"]>=0,alias+": contagem inválida")
                require(digest(path)==entry["sha256"],alias+": conteúdo divergente do manifesto")
                cols=s["columns"]
                db.execute("CREATE TABLE "+ident(s["source"])+" ("+",".join(ident(c)+" TEXT" for c in cols)+")")
                count=0
                with path.open(encoding="utf-8",newline="") as f:
                    reader=csv.reader(f,strict=True)
                    require(next(reader,None)==cols,alias+": cabeçalho físico divergente")
                    branch_index=cols.index(s["branch_field"])
                    query="INSERT INTO "+ident(s["source"])+" VALUES ("+",".join("?" for _ in cols)+")"
                    for row in reader:
                        require(len(row)==len(cols),alias+": linha com quantidade de campos inválida")
                        require(row[branch_index]==s["branch"],alias+": registro de outra filial")
                        db.execute(query,row)
                        count+=1
                require(count==entry["rows"],alias+": quantidade de registros divergente")
                require(digest(path)==entry["sha256"],alias+": arquivo mudou durante importação")
        mapped=copy.deepcopy(profile)
        mapped["source"]={"kind":"mapped_snapshot","manifest_sha256":digest(bundle/"manifest.json"),"original_source_kind":manifest["source_kind"]}
        write_json(dest/"profile.json",mapped)
        write_json(dest/"manifest.json",manifest)
        write_json(dest/"integrity.json",{"database_sha256":digest(work),"profile_sha256":profile_digest(mapped),"manifest_sha256":digest(dest/"manifest.json")})
        return dest
    except Exception:
        shutil.rmtree(dest)
        raise

def open_snapshot(directory):
    directory=Path(directory)
    integrity=read_json(directory/"integrity.json")
    profile=read_json(directory/"profile.json")
    db=directory/"snapshot.sqlite"
    require(profile["source"]["kind"]=="mapped_snapshot","Fonte de trabalho inválida")
    require(profile_digest(profile)==integrity["profile_sha256"],"Perfil da cópia alterado")
    require(digest(db)==integrity["database_sha256"],"Banco da cópia alterado")
    require(digest(directory/"manifest.json")==integrity["manifest_sha256"],"Manifesto da cópia alterado")
    return profile,db

def report(directory):
    profile,db=open_snapshot(directory)
    result=run_pipeline(profile,db)
    print("FORJA | DIAGNÓSTICO DE CÓPIA MAPEADA |",profile["company_id"],"| data-base:",profile["snapshot_date"])
    for key,row in result["stages"].items():
        print(STAGE_NAMES[key],"|",row["status"],"|",row["detail"])
    for row in result["sources"]:
        if row["status"]=="blocked":
            print("FONTE INDISPONÍVEL:",row["alias"],row["detail"])
    if result["analysis"] is not None:
        for row in result["analysis"]["new_purchase_comparison"]:
            print("NECESSIDADE:",row["sku"],row["original"],"->",row["remaining"],row["unit"],"(hipótese)")
    print("Somente leitura da cópia. Não é homologação de ambiente real.")
    return result

def main():
    parser=argparse.ArgumentParser(description="FORJA — conectores de cópia somente leitura")
    sub=parser.add_subparsers(dest="action",required=True)
    for action in ("extrair-sqlite","importar"):
        p=sub.add_parser(action)
        p.add_argument("--perfil",required=True,type=Path)
        p.add_argument("--origem",required=True,type=Path)
        p.add_argument("--destino",required=True,type=Path)
    p=sub.add_parser("diagnosticar")
    p.add_argument("--origem",required=True,type=Path)
    p=sub.add_parser("demo")
    p.add_argument("company",choices=("empresa_a","empresa_b"))
    p.add_argument("--destino",required=True,type=Path)
    args=parser.parse_args()
    try:
        if args.action=="demo":
            from strategy_demo import build_strategy
            import tempfile
            # The output directory is reserved, never replaced.
            args.destino.mkdir(parents=True,exist_ok=False)
            with tempfile.TemporaryDirectory() as tmp:
                path=Path(tmp)/"source.sqlite"
                profile=build_strategy(args.company,path)
                write_json(args.destino/"perfil.json",profile)
                create_bundle(profile,path,args.destino/"pacote")
                import_bundle(profile,args.destino/"pacote",args.destino/"copia")
            report(args.destino/"copia")
        elif args.action=="extrair-sqlite":
            m=create_bundle(read_json(args.perfil),args.origem,args.destino)
            print("Pacote criado:",args.destino,"| tabelas:",len(m["tables"]))
        elif args.action=="importar":
            print("Cópia importada:",import_bundle(read_json(args.perfil),args.origem,args.destino))
        else:
            report(args.origem)
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError,sqlite3.Error,csv.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
