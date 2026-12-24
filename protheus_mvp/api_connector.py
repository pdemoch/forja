"""Authenticated GET-only adapter for a mapped snapshot service.

This is a FORJA integration contract, not a claim that these endpoints exist
in standard Protheus. The approved upstream must supply an immutable cut.
"""
import argparse
import csv
import json
import os
import re
import shutil
import ssl
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlsplit,urlencode
from urllib.request import Request,build_opener,HTTPSHandler,HTTPRedirectHandler,ProxyHandler
from urllib.error import URLError

from connectors import VERSION,layout,profile_digest,digest,read_json,write_json,import_bundle
from normalizer import ConfigurationError,require,text

SAFE_TOKEN=re.compile(r"[A-Za-z0-9_.~-]{1,200}",re.ASCII)
SAFE_PATH=re.compile(r"(?:/[A-Za-z0-9_-]+)*",re.ASCII)

def token(value,label):
    require(isinstance(value,str) and SAFE_TOKEN.fullmatch(value) is not None,label+": identificador inválido")
    return value

def checked(config,profile):
    require(isinstance(config,dict) and set(config)<= {"base_url","page_size","timeout_seconds","max_pages_per_table","max_response_bytes"},"Configuração API inválida; credenciais ficam fora do arquivo")
    base=text(config["base_url"],"Endereço API").rstrip("/")
    u=urlsplit(base)
    require(u.scheme=="https" and u.hostname is not None and not u.username and not u.password and not u.query and not u.fragment and SAFE_PATH.fullmatch(u.path) is not None,"Informe URL HTTPS sem credenciais, parâmetros ou caminhos especiais")
    page=config.get("page_size",500)
    timeout=config.get("timeout_seconds",60)
    max_pages=config.get("max_pages_per_table",10000)
    max_bytes=config.get("max_response_bytes",8*1024*1024)
    for v,lo,hi,label in ((page,1,5000,"Página"),(timeout,1,600,"Timeout"),(max_pages,1,100000,"Limite de páginas"),(max_bytes,1024,64*1024*1024,"Limite de resposta")):
        require(type(v) is int and lo<=v<=hi,label+" inválido")
    return base,page,timeout,max_pages,max_bytes,layout(profile)

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        raise ConfigurationError("Redirecionamento HTTP recusado")

def reject_constant(value):
    raise ValueError("Número JSON não finito")

def unique_object(pairs):
    out={}
    for k,v in pairs:
        require(k not in out,"Chave JSON duplicada")
        out[k]=v
    return out

class HTTPSReadTransport:
    def __init__(self,base,timeout,max_bytes,bearer):
        require(isinstance(bearer,str) and bool(bearer) and len(bearer)<=8192 and not any(c.isspace() for c in bearer),"Token de acesso inválido")
        self.base=base
        self.timeout=timeout
        self.max_bytes=max_bytes
        self.bearer=bearer
        self.opener=build_opener(ProxyHandler({}),HTTPSHandler(context=ssl.create_default_context()),NoRedirect())

    def get(self,path,params):
        require(SAFE_PATH.fullmatch(path) is not None and path.startswith("/"),"Rota inválida")
        url=self.base+path+"?"+urlencode(params)
        request=Request(url,headers={"Authorization":"Bearer "+self.bearer,"Accept":"application/json"},method="GET")
        try:
            with self.opener.open(request,timeout=self.timeout) as response:
                require(response.status==200,"Resposta HTTP inesperada")
                require(response.headers.get_content_type()=="application/json","Resposta não é JSON")
                raw=response.read(self.max_bytes+1)
                require(len(raw)<=self.max_bytes,"Resposta acima do limite")
                return json.loads(raw.decode("utf-8"),parse_float=Decimal,parse_constant=reject_constant,object_pairs_hook=unique_object)
        except (URLError,OSError,ValueError,ConfigurationError):
            raise ConfigurationError("Falha na leitura HTTPS; confira autenticação, certificado, resposta e limites") from None

def scalar(value):
    if isinstance(value,str):
        return value
    if type(value) is int:
        return str(value)
    if isinstance(value,Decimal):
        require(value.is_finite(),"Número não finito")
        return format(value,"f")
    raise ConfigurationError("Campo nulo ou tipo inválido; transformação exige homologação")

def validate_cut(row,profile,mapping):
    require(isinstance(row,dict) and row.get("contract_version")==VERSION,"Versão de contrato API inválida")
    require(row.get("company_id")==profile["company_id"] and row.get("snapshot_date")==profile["snapshot_date"],"Empresa ou data-base da API divergente")
    require(row.get("profile_sha256")==profile_digest(profile),"Perfil da API divergente")
    cut=token(row.get("snapshot_id"),"Snapshot")
    stamp=datetime.fromisoformat(row["extracted_at"])
    require(stamp.tzinfo is not None,"Extração API sem fuso horário")
    tables=row["tables"]
    require(isinstance(tables,dict) and set(tables)==set(mapping),"Inventário API incompleto")
    for alias,entry in tables.items():
        require(isinstance(entry,dict),alias+": metadados inválidos")
        if entry.get("status")=="unavailable":
            text(entry.get("reason"),alias+" motivo")
        else:
            require(entry.get("status")=="available",alias+": situação inválida")
            require(type(entry.get("rows")) is int and entry["rows"]>=0,alias+": contagem inválida")
    return cut,tables

def export_api(profile,config,destination,transport=None):
    base,page,timeout,max_pages,max_bytes,mapping=checked(config,profile)
    if transport is None:
        transport=HTTPSReadTransport(base,timeout,max_bytes,os.environ.get("FORJA_API_TOKEN"))
    dest=Path(destination)
    dest.mkdir(parents=True,exist_ok=False)
    alias="metadados"
    try:
        cut_info=transport.get("/snapshot",{"company_id":profile["company_id"],"snapshot_date":profile["snapshot_date"],"profile_sha256":profile_digest(profile)})
        cut,tables=validate_cut(cut_info,profile,mapping)
        output={}
        for alias,s in mapping.items():
            entry=tables[alias]
            if entry["status"]=="unavailable":
                output[alias]={"status":"unavailable","reason":entry["reason"]}
                continue
            path=dest/(alias+".csv")
            count=0
            cursor=None
            seen=set()
            with path.open("w",encoding="utf-8",newline="") as stream:
                writer=csv.writer(stream)
                writer.writerow(s["columns"])
                for _ in range(max_pages):
                    query={"snapshot_id":cut,"company_id":profile["company_id"],"branch":s["branch"],"page_size":page}
                    if cursor is not None:
                        query["cursor"]=cursor
                    response=transport.get("/tables/"+alias,query)
                    require(isinstance(response,dict) and response.get("snapshot_id")==cut and response.get("company_id")==profile["company_id"] and response.get("alias")==alias,"Página de snapshot/empresa/tabela divergente")
                    require(response.get("branch")==s["branch"],"Filial de página divergente")
                    rows=response.get("rows")
                    require(isinstance(rows,list) and len(rows)<=page and "next_cursor" in response,"Página inválida")
                    for row in rows:
                        require(isinstance(row,dict) and set(row)==set(s["columns"]),"Campos retornados divergem do mapeamento")
                        require(row[s["branch_field"]]==s["branch"],"Registro de outra filial")
                        writer.writerow([scalar(row[c]) for c in s["columns"]])
                        count+=1
                        require(count<=entry["rows"],"Mais registros que o manifesto")
                    cursor=response["next_cursor"]
                    if cursor is None:
                        break
                    token(cursor,"Cursor")
                    require(rows and cursor not in seen,"Paginação repetida ou vazia")
                    seen.add(cursor)
                else:
                    raise ConfigurationError("Limite de páginas atingido")
            require(count==entry["rows"],"Quantidade de registros divergente")
            output[alias]={"status":"available","rows":count,"sha256":digest(path)}
        manifest={"version":VERSION,"company_id":profile["company_id"],"snapshot_date":profile["snapshot_date"],
                  "profile_sha256":profile_digest(profile),"source_kind":"https_mapped_snapshot",
                  "extracted_at":cut_info["extracted_at"],"extraction_finished_at":datetime.now(timezone.utc).isoformat(),
                  "upstream_snapshot_id":cut,"consistency":"upstream_immutable_snapshot_contract","tables":output}
        write_json(dest/"manifest.json",manifest)
        return manifest
    except Exception as exc:
        shutil.rmtree(dest,ignore_errors=True)
        if isinstance(exc,ConfigurationError):
            raise ConfigurationError(alias+": "+str(exc)) from None
        raise ConfigurationError("Extração API interrompida em "+alias+"; verifique contrato e conexão") from None

def main():
    parser=argparse.ArgumentParser(description="FORJA — API mapeada, somente leitura")
    parser.add_argument("--perfil",required=True,type=Path)
    parser.add_argument("--conexao",required=True,type=Path)
    parser.add_argument("--destino",required=True,type=Path)
    parser.add_argument("--importar",type=Path)
    args=parser.parse_args()
    try:
        profile,config=read_json(args.perfil),read_json(args.conexao)
        result=export_api(profile,config,args.destino)
        print("Pacote API criado:",args.destino,"| tabelas:",len(result["tables"]))
        if args.importar:
            print("Cópia criada:",import_bundle(profile,args.destino,args.importar))
    except (ConfigurationError,ValueError,TypeError,KeyError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
