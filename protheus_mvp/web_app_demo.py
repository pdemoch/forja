"""Interactive temporary synthetic environment; no default customer passwords."""
import argparse
import secrets
import tempfile
import webbrowser
from pathlib import Path
from local_access import Access
from synchronization import Registry,make_extractor
from document_finance_demo import build_demo
from service_api import Application,Server
from normalizer import require,ConfigurationError

def create(root,model=None):
    root=Path(root)
    access=Access(root/"access.sqlite",create=True)
    password=secrets.token_urlsafe(18)
    config={"companies":{},"model":model}
    for company in ("empresa_a","empresa_b"):
        db=root/(company+".sqlite")
        p,fin,policy,suppliers,transfers=build_demo(company,db)
        fin["cashflow"]["opening_cash"]=100000
        policy["minimum_cash"]=0
        result=Registry(root/"registry",company).sync(p,make_extractor("sqlite",p,db))
        require(result["status"]=="published","Falha na sincronização fictícia")
        config["companies"][company]={"version":result["version_id"],"finance":fin,"policy":policy,"suppliers":suppliers,"transfers":transfers}
    for user,role in (("operador","planner"),("controladoria","finance"),("administrador","admin"),("consulta","viewer")):
        access.add_user(user,password)
        for company in config["companies"]:
            access.grant(user,company,role)
    return Application(root/"registry",access.path,config,demo_mode=True),password

def main():
    p=argparse.ArgumentParser(description="FORJA | demonstração visual isolada")
    p.add_argument("--porta",type=int,default=8765)
    p.add_argument("--modelo")
    p.add_argument("--sem-abrir",action="store_true")
    args=p.parse_args()
    try:
        require(1024<=args.porta<=65535,"Porta inválida")
        with tempfile.TemporaryDirectory(prefix="forja-web-demo-") as tmp:
            app,password=create(tmp,args.modelo)
            with Server(app,args.porta) as server:
                print("FORJA | DEMONSTRAÇÃO FICTÍCIA",server.origin,flush=True)
                print("Empresas: empresa_a (MTS), empresa_b (MTO)")
                print("Usuários: administrador, operador, controladoria, consulta")
                print("Senha temporária:",password,flush=True)
                print("Ctrl+C encerra e descarta a demo. Versão expira em 60 minutos; reinicie para novo teste.",flush=True)
                if not args.sem_abrir:
                    webbrowser.open(server.origin)
                server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ConfigurationError,ValueError,OSError) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
