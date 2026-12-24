"""Read-only database adapters for a mapped extraction contract.

Only approved tables/views, never arbitrary SQL. The DBA must grant SELECT
only. No native Protheus status or routing semantics are inferred here.
"""
import argparse
import csv
import os
import re
import shutil
from contextlib import closing
from datetime import datetime,date,timezone
from decimal import Decimal
from pathlib import Path

from connectors import VERSION,layout,profile_digest,digest,read_json,write_json,import_bundle
from normalizer import ConfigurationError,require,text

ENGINES=("oracle","sqlserver")
IDENT=re.compile(r"[A-Za-z_][A-Za-z0-9_$#]*",re.ASCII)

def identifier(name,engine):
    require(engine in ENGINES,"Banco não suportado")
    require(isinstance(name,str) and IDENT.fullmatch(name) is not None,"Identificador de banco inválido")
    return ('"'+name+'"') if engine=="oracle" else ("["+name+"]")

def config_checked(config,profile):
    require(set(config)<= {"engine","schema","unavailable","blank_if_null","batch_size","timeout_seconds"},"Configuração de conexão desconhecida; não inclua credenciais")
    engine=config["engine"]
    schema=config["schema"]
    identifier(schema,engine)
    mapping=layout(profile)
    unavailable=config.get("unavailable",{})
    require(isinstance(unavailable,dict) and set(unavailable)<=set(mapping),"Aliases indisponíveis inválidos")
    for reason in unavailable.values():
        text(reason,"Motivo de indisponibilidade")
    blanks=config.get("blank_if_null",{})
    require(isinstance(blanks,dict) and set(blanks)<=set(mapping),"Campos NULL inválidos")
    for alias,cols in blanks.items():
        require(isinstance(cols,list) and set(cols)<=set(mapping[alias]["columns"]),"Campo NULL não mapeado")
        # Only the deletion indicator may be interpreted as blank by explicit
        # policy. Quantities/status/dates must never be silently defaulted.
        require(set(cols)<= {profile["tables"][alias]["deleted_field"]},"NULL como branco permitido apenas no indicador de exclusão")
    for alias,s in mapping.items():
        if alias not in unavailable:
            identifier(s["source"],engine)
            for col in s["columns"]:
                identifier(col,engine)
    batch=config.get("batch_size",1000)
    timeout=config.get("timeout_seconds",60)
    require(type(batch) is int and 1<=batch<=10000,"Tamanho do lote inválido")
    require(type(timeout) is int and 1<=timeout<=600,"Timeout inválido")
    return engine,schema,mapping,unavailable,blanks,batch,timeout

def select_statement(engine,schema,s):
    cols=",".join(identifier(c,engine) for c in s["columns"])
    table=identifier(schema,engine)+"."+identifier(s["source"],engine)
    branch=identifier(s["branch_field"],engine)
    # Explicit branch selection, including shared Oracle tables where a
    # blank CHAR value may be represented by NULL.
    if engine=="oracle":
        if not s["branch"].strip():
            return "SELECT "+cols+" FROM "+table+" WHERE TRIM("+branch+") IS NULL",()
        return "SELECT "+cols+" FROM "+table+" WHERE TRIM("+branch+") = :1",(s["branch"].strip(),)
    return "SELECT "+cols+" FROM "+table+" WHERE LTRIM(RTRIM("+branch+")) = ?",(s["branch"].strip(),)

def scalar(value):
    if isinstance(value,str):
        return value
    if isinstance(value,datetime):
        require(value.tzinfo is None and value.time()==datetime.min.time(),"Data com horário/fuso exige transformação homologada")
        return value.strftime("%Y%m%d")
    if isinstance(value,date):
        return value.strftime("%Y%m%d")
    if isinstance(value,Decimal):
        require(value.is_finite(),"Número inválido na origem")
        return format(value,"f")
    if type(value) is int:
        return str(value)
    # Float rejected: preserve decimal precision rather than guess.
    raise ConfigurationError("Tipo de dado não suportado; use visão com texto/decimal exato")

def serialize_row(row,s,engine,blank_columns):
    cols=s["columns"]
    require(len(row)==len(cols),"Quantidade de colunas divergente")
    result=[]
    for col,value in zip(cols,row):
        if col==s["branch_field"]:
            if engine=="oracle" and value is None and not s["branch"].strip():
                value=""
            require(isinstance(value,str) and value.strip()==s["branch"].strip(),"Registro de filial divergente")
            result.append(s["branch"])
        elif value is None and col in blank_columns:
            result.append("")
        else:
            result.append(scalar(value))
    return result

def export_connection(connection,profile,config,destination):
    """Consumes a fresh DB-API connection; caller owns connection close.

    Entire run fails on any unexpected source/query error. Only explicitly
    declared unavailable aliases are omitted. Always roll back, never commit.
    """
    engine,schema,mapping,unavailable,blanks,batch,_=config_checked(config,profile)
    dest=Path(destination)
    dest.mkdir(parents=True,exist_ok=False)
    alias="sessão"
    try:
        tables={}
        with closing(connection.cursor()) as cursor:
            if engine=="oracle":
                cursor.execute("SET TRANSACTION READ ONLY")
            else:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL SNAPSHOT")
            cursor.arraysize=batch
            extracted_at=datetime.now(timezone.utc).isoformat()
            for alias,s in mapping.items():
                if alias in unavailable:
                    tables[alias]={"status":"unavailable","reason":unavailable[alias]}
                    continue
                sql,params=select_statement(engine,schema,s)
                if engine=="oracle":
                    cursor.execute(sql,params,fetch_decimals=True)
                else:
                    cursor.execute(sql,params)
                require(cursor.description is not None and [str(c[0]).casefold() for c in cursor.description]==[c.casefold() for c in s["columns"]],"Colunas retornadas divergem do mapeamento")
                path=dest/(alias+".csv")
                count=0
                with path.open("w",encoding="utf-8",newline="") as f:
                    writer=csv.writer(f)
                    writer.writerow(s["columns"])
                    while True:
                        rows=cursor.fetchmany(batch)
                        if not rows:
                            break
                        for row in rows:
                            writer.writerow(serialize_row(row,s,engine,set(blanks.get(alias,[]))))
                            count+=1
                tables[alias]={"status":"available","rows":count,"sha256":digest(path)}
        connection.rollback()
        manifest={"version":VERSION,"company_id":profile["company_id"],"snapshot_date":profile["snapshot_date"],
                  "profile_sha256":profile_digest(profile),"source_kind":engine+"_mapped_read_only",
                  "extracted_at":extracted_at,"extraction_finished_at":datetime.now(timezone.utc).isoformat(),
                  "consistency":"oracle_read_only_transaction" if engine=="oracle" else "sqlserver_snapshot_transaction",
                  "tables":tables}
        write_json(dest/"manifest.json",manifest)
        return manifest
    except Exception as exc:
        try:
            connection.rollback()
        finally:
            shutil.rmtree(dest,ignore_errors=True)
        # Never expose driver exception text (may contain credentials or data).
        if isinstance(exc,ConfigurationError):
            raise ConfigurationError(alias+": "+str(exc)) from None
        raise ConfigurationError("Extração interrompida em "+alias+"; verifique conexão, permissões, isolamento e mapeamento") from None

def env_required(name):
    value=os.environ.get(name)
    require(isinstance(value,str) and bool(value),"Variável de ambiente não configurada: "+name)
    return value

def odbc_value(value):
    return "{"+value.replace("}","}}")+"}"

def open_connection(config):
    engine=config["engine"]
    timeout=config.get("timeout_seconds",60)
    try:
        if engine=="oracle":
            import oracledb
            connection=oracledb.connect(user=env_required("FORJA_ORACLE_USER"),password=env_required("FORJA_ORACLE_PASSWORD"),dsn=env_required("FORJA_ORACLE_DSN"),tcp_connect_timeout=timeout)
            try:
                connection.call_timeout=timeout*1000
            except Exception:
                connection.close()
                raise
            return connection
        if engine=="sqlserver":
            import pyodbc
            dsn=env_required("FORJA_SQLSERVER_DSN")
            user=env_required("FORJA_SQLSERVER_USER")
            password=env_required("FORJA_SQLSERVER_PASSWORD")
            # DSN must be a preconfigured Microsoft ODBC SQL Server driver.
            # TLS enforced, with server certificate validation.
            connection=pyodbc.connect("DSN="+odbc_value(dsn)+";UID="+odbc_value(user)+";PWD="+odbc_value(password)+";Encrypt=yes;TrustServerCertificate=no;",autocommit=False,readonly=True,timeout=timeout)
            try:
                connection.timeout=timeout
            except Exception:
                connection.close()
                raise
            return connection
        raise ConfigurationError("Banco não suportado")
    except ImportError:
        raise ConfigurationError("Driver não instalado; consulte requirements-connectors.txt") from None
    except ConfigurationError:
        raise
    except Exception:
        raise ConfigurationError("Falha na conexão; confira as variáveis de ambiente e a configuração do DBA") from None

def extract(profile,config,destination):
    config_checked(config,profile)
    with closing(open_connection(config)) as connection:
        return export_connection(connection,profile,config,destination)

def main():
    parser=argparse.ArgumentParser(description="FORJA — extração somente leitura de visões mapeadas")
    parser.add_argument("--perfil",required=True,type=Path)
    parser.add_argument("--conexao",required=True,type=Path)
    parser.add_argument("--destino",required=True,type=Path)
    parser.add_argument("--importar",type=Path,help="Destino opcional da cópia de trabalho")
    args=parser.parse_args()
    try:
        profile,config=read_json(args.perfil),read_json(args.conexao)
        manifest=extract(profile,config,args.destino)
        print("Extração concluída:",args.destino,"| aliases:",len(manifest["tables"]))
        if args.importar:
            print("Cópia criada:",import_bundle(profile,args.destino,args.importar))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
