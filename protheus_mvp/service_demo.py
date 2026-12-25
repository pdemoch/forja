"""Ephemeral HTTP smoke test with two synthetic companies."""
import http.client
import json
import tempfile
import threading
from pathlib import Path
from strategy_demo import build_strategy
from synchronization import Registry,make_extractor
from local_access import Access
from service_api import Application,Server,API
from normalizer import require

PASSWORD="ficticio-demo-123"

def setup(root):
    root=Path(root)
    access=Access(root/"access.sqlite",create=True)
    access.add_user("viewer",PASSWORD)
    access.add_user("finance",PASSWORD)
    access.add_user("admin",PASSWORD)
    access.grant("viewer","empresa_a","viewer")
    access.grant("finance","empresa_a","finance")
    access.grant("admin","empresa_b","admin")
    versions={}
    for company in ("empresa_a","empresa_b"):
        db=root/(company+".sqlite")
        p=build_strategy(company,db)
        result=Registry(root/"registry",company).sync(p,make_extractor("sqlite",p,db))
        require(result["status"]=="published","Sincronização fictícia falhou")
        versions[company]=result["version_id"]
    from financial import demo_inputs
    config={"companies":{"empresa_a":{"version":versions["empresa_a"],"finance":demo_inputs("empresa_a")},"empresa_b":{}},"model":None}
    return root/"registry",access,config

class Client:
    def __init__(self,server):
        self.server=server
        self.cookie=None
        self.csrf=None
    def call(self,method,path,body=None,headers=None,automatic=True):
        h={"Host":self.server.host}
        if automatic:
            if self.cookie:
                h["Cookie"]=self.cookie
            if method=="POST":
                h["Origin"]=self.server.origin
                h["Content-Type"]="application/json"
                if self.csrf:
                    h["X-CSRF-Token"]=self.csrf
        h.update(headers or {})
        conn=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=30)
        try:
            conn.request(method,API+path,None if body is None else json.dumps(body,ensure_ascii=False).encode("utf-8"),h)
            r=conn.getresponse()
            response_headers=dict(r.getheaders())
            data=json.loads(r.read())
            if r.status==200 and "Set-Cookie" in response_headers:
                self.cookie=response_headers["Set-Cookie"].split(";",1)[0]
                self.csrf=data.get("csrf")
            return r.status,data,response_headers
        finally:
            conn.close()
    def login(self,user="viewer",company="empresa_a",password=PASSWORD):
        return self.call("POST","/login",{"user":user,"company":company,"password":password})

def main():
    with tempfile.TemporaryDirectory() as tmp:
        root,access,config=setup(tmp)
        with Server(Application(root,access.path,config),0) as server:
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            try:
                client=Client(server)
                require(client.login()[0]==200,"Login falhou")
                status,overview,_=client.call("GET","/overview")
                require(status==200,"Visão geral falhou")
                print("FORJA | API HTTP FICTÍCIA |",overview["company"],overview["version"],overview["products"],"SKUs")
                status,sku,_=client.call("POST","/sku",{"sku":"MP-RES"})
                require(status==200,"SKU falhou")
                print("SKU:",sku["sku"],"dias:",len(sku["days"]))
                require(client.call("GET","/financial")[0]==403,"Papel não foi respeitado")
                status,oracle,_=client.call("POST","/oracle",{"question":"estoque MP-RES","tasks":["stock","financial"]})
                require(status==200 and oracle["agents"][1]["status"]=="denied","Oráculo não respeitou papel")
                require(client.call("POST","/logout",{})[0]==200,"Logout falhou")
                require(client.call("GET","/overview")[0]==401,"Sessão não revogada")
                print("API, escopo, Oráculo, autorização e revogação: OK")
            finally:
                server.shutdown();t.join()
if __name__=="__main__":
    main()
