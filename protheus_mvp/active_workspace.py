"""Use one pinned, verified planning version for downstream decisions."""
import argparse
from pathlib import Path
from normalizer import require,ConfigurationError
from connectors import open_snapshot,read_json,digest
from synchronization import Registry,engine_hash,sha,summary
from pipeline import run_pipeline,complete

def load(root,company,max_age_minutes=60,allow_stale=False):
    require(type(allow_stale) is bool,"Política de atualização inválida")
    registry=Registry(root,company)
    state=registry.status(max_age_minutes)
    active=state["active"]
    require(active is not None and state["integrity_ok"],"Sem versão ativa íntegra; sincronize primeiro")
    require(allow_stale or not state["stale"],"Versão desatualizada; sincronize antes de decidir")
    metadata=active["metadata"]
    require(metadata["engine_sha256"]==engine_hash(),"Versão calculada por outro motor; sincronize novamente")
    path=registry.version_path(active["id"])
    profile,db=open_snapshot(path)
    require(profile["company_id"]==company,"Empresa divergente")
    archive=path/"local_inputs.json"
    require(archive.is_file() and digest(archive)==metadata.get("local_archive_sha256"),"Cadastros versionados ausentes ou alterados; sincronize novamente")
    local=read_json(archive)
    require(set(local)=={"entries","local"} and sha(local)==metadata["local_inputs_sha256"],"Cadastros não conciliados")
    data=run_pipeline(profile,db,local["entries"],local["local"])
    require(summary(data)==read_json(path/"calculation.json"),"Recálculo não corresponde à versão publicada")
    # Pin remains coherent even if a new version is published concurrently.
    # It must not be advertised as the currently active pointer in that case.
    final=registry.status(max_age_minutes)
    require(final["active"] is not None and final["active"]["id"]==active["id"] and final["integrity_ok"],"Versão ativa mudou ou perdeu integridade; repita a leitura")
    require(allow_stale or not final["stale"],"Versão perdeu atualidade durante o cálculo")
    return {"version":active["id"],"stale":final["stale"],"profile":profile,"database":db,"entries":local["entries"],"local":local["local"],"data":data}

def financial(workspace,raw):
    from financial import evaluate_financial
    require(complete(workspace["data"]),"Pipeline ativo não está completo")
    return evaluate_financial(workspace["data"],raw)

def economic(workspace,raw,policy,suppliers=None,transfers=None):
    from economic_portfolio import evaluate
    require(complete(workspace["data"]),"Pipeline ativo não está completo")
    return evaluate(workspace["profile"],workspace["database"],raw,policy,suppliers,transfers,workspace["entries"],workspace["local"])

def main():
    parser=argparse.ArgumentParser(description="FORJA | versão ativa, sem fallback para demo")
    parser.add_argument("company")
    parser.add_argument("--raiz",type=Path,required=True)
    parser.add_argument("--idade-maxima",type=int,default=60)
    parser.add_argument("--permitir-desatualizada",action="store_true")
    parser.add_argument("--financeiro",type=Path)
    parser.add_argument("--politica-economica",type=Path)
    parser.add_argument("--fornecedores",type=Path)
    parser.add_argument("--transferencias",type=Path)
    args=parser.parse_args()
    try:
        w=load(args.raiz,args.company,args.idade_maxima,args.permitir_desatualizada)
        print("FORJA | VERSÃO",w["version"],"| empresa",args.company,"| desatualizada:",w["stale"])
        print(w["data"]["stages"])
        if args.politica_economica:
            require(args.financeiro is not None,"Informe parâmetros financeiros")
            from economic_portfolio import show
            show(economic(w,read_json(args.financeiro),read_json(args.politica_economica),read_json(args.fornecedores) if args.fornecedores else None,read_json(args.transferencias) if args.transferencias else None))
        elif args.financeiro:
            from financial import show
            show(financial(w,read_json(args.financeiro)))
        else:
            print(summary(w["data"]))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
