"""Loopback HTTP/JSON application boundary for FORJA.

No arbitrary ERP queries, client file paths, network exposure or implicit demo.
All decisions are suggestions / local approval records, never ERP writes.
"""
import argparse
import copy
import json
import re
import sqlite3
import threading
from contextlib import closing
from decimal import Decimal
from http.cookies import SimpleCookie,CookieError
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from normalizer import require,ConfigurationError
from connectors import read_json
from synchronization import Registry,canonical,engine_hash,COMPANY,VERSION
from active_workspace import load,financial
from decision_registry import Decisions,READ_ROLES,CREATE_ROLES,REVIEW_ROLES
from oracle_local import SCREENS
from orchestrator import run,RunLog
from web_sessions import Sessions,HTTPError,fail

API="/api/v1"
COOKIE="forja_session"
MAX_BODY=65536
MAX_RESPONSE=2*1024*1024
CONFIG_KEYS={"version","finance","policy","suppliers","transfers","dictionary","stress","forecast","lead","weighted_stress","registry"}
FIN_ROLES={"finance","admin"}
WEB=Path(__file__).resolve().parent/"web"
ASSETS={"/":("index.html","text/html; charset=utf-8"),"/assets/forja.css":("forja.css","text/css; charset=utf-8"),"/assets/forja.js":("forja.js","text/javascript; charset=utf-8"),"/assets/mark.svg":("mark.svg","image/svg+xml")}

def exact(raw,required=(),optional=()):
    if not isinstance(raw,dict) or not set(required)<=set(raw)<=set(required)|set(optional):
        fail(400,"Campos da requisição inválidos.")
    return raw

def scenario(raw):
    value=raw.get("scenario","negotiation_and_residual_new")
    if value not in SCREENS:
        fail(400,"Cenário inválido.")
    return value

def json_load(raw):
    def pairs(items):
        result={}
        for key,value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key]=value
        return result
    def constant(value):
        raise ValueError("non-finite number")
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=constant)

class Application:
    def __init__(self,root,access_path,configuration,clock=None,demo_mode=False):
        require(type(demo_mode) is bool,"Modo inválido")
        self.demo_mode=demo_mode
        self.root=Path(root).resolve()
        self.access_path=Path(access_path).resolve()
        require(isinstance(configuration,dict) and set(configuration)=={"companies","model"},"Configuração de serviços inválida")
        contexts=configuration["companies"]
        require(isinstance(contexts,dict) and 1<=len(contexts)<=64,"Empresas permitidas inválidas")
        for key,row in contexts.items():
            require(isinstance(key,str) and COMPANY.fullmatch(key) is not None,"Identificador de empresa inválido")
            require(isinstance(row,dict) and set(row)<=CONFIG_KEYS,"Contexto de empresa inválido")
            if "registry" in row:
                require(row=={"registry":True} and row["registry"] is True,"Modo de premissas versionadas não pode misturar configuração avulsa")
            elif row:
                require(isinstance(row.get("version"),str) and VERSION.fullmatch(row["version"]) is not None,"Premissas devem estar vinculadas à versão")
                require(all(isinstance(v,dict) for k,v in row.items() if k!="version"),"Premissas inválidas")
        model=configuration["model"]
        require(model is None or isinstance(model,str) and re.fullmatch(r"[A-Za-z0-9_.:-]{1,100}",model) is not None and "cloud" not in model.lower(),"Modelo local inválido")
        self.contexts=copy.deepcopy(contexts)
        self.model=model
        self.sessions=Sessions(self.access_path,contexts,**({"clock":clock} if clock else {}))
        self.work=threading.BoundedSemaphore(1)
    def guard(self,actor,roles):
        if actor["role"] not in roles:
            fail(403,"Papel sem autorização.")
    def workspace(self,actor):
        return load(self.root,actor["company"])
    def context(self,actor,w):
        row=self.contexts[actor["company"]]
        if row.get("registry") is True:
            from premises_registry import Premises
            return Premises(self.root,actor["company"]).current(w["version"])
        if row and row["version"]!=w["version"]:
            fail(409,"Premissas de outra versão; atualizar configuração do operador.")
        return row
    def status(self,actor):
        state=Registry(self.root,actor["company"]).status()
        active=state["active"]
        current=bool(active and active["metadata"]["engine_sha256"]==engine_hash())
        return {"company":actor["company"],"version":active["id"] if active else None,"integrity_ok":state["integrity_ok"],
                "stale":state["stale"],"engine_current":current,"version_count":state["version_count"],
                "source_age_minutes":state["source_age_minutes"]}
    def dispatch(self,method,path,body,token=None,csrf=None):
        # Return response object and optional cookie command. HTTP transport is
        # responsible for host/origin/body checks before calling this method.
        if method=="POST" and path==API+"/login":
            exact(body,("user","password","company"))
            token2,result=self.sessions.login(body["user"],body["password"],body["company"])
            if token!=token2:
                self.sessions.revoke(token)
            return {**result,"demo":self.demo_mode,"model_enabled":self.model is not None},token2
        actor=self.sessions.get(token,csrf,post=method=="POST")
        if method=="POST" and path==API+"/logout":
            exact(body)
            self.sessions.revoke(token)
            return {"status":"logged_out"},""
        if method=="GET" and path==API+"/session":
            return {**actor,"demo":self.demo_mode,"model_enabled":self.model is not None},None
        if method=="GET" and path==API+"/status":
            return self.status(actor),None
        if not self.work.acquire(blocking=False):
            fail(503,"Outro cálculo local em andamento.")
        try:
            return self.calculate(method,path,body,actor),None
        finally:
            self.work.release()
    def calculate(self,method,path,body,actor):
        company=actor["company"]
        if method=="GET" and path==API+"/overview":
            w=self.workspace(actor)
            d=w["data"];s=d["snapshot"];a=d["analysis"]
            return {"company":company,"version":w["version"],"as_of":s["snapshot_date"],"horizon_end":s["horizon_end"],
                    "strategy":s["planning_strategy"],"products":len(s["data"]["products"]),"stages":d["stages"],
                    "scenarios":{k:{"blocked_orders":sum(x["status"]=="blocked" for x in v["orders"]),
                                  "skus_with_backlog":sum(q>0 for q in v["inventory"][-1]["commercial_backlog"].values()),
                                  "mandatory_eligible":v.get("commercial_service",{}).get("eligible")} for k,v in a["screens"].items()}}
        if method=="POST" and path==API+"/products":
            exact(body,(),("offset","limit","query"))
            offset=body.get("offset",0);limit=body.get("limit",50);q=body.get("query","")
            if type(offset) is not int or type(limit) is not int or not 0<=offset<=1000000 or not 1<=limit<=100 or not isinstance(q,str) or len(q)>100:
                fail(400,"Paginação inválida.")
            w=self.workspace(actor);products=w["data"]["snapshot"]["data"]["products"]
            rows=[{"sku":k,"name":v["name"],"unit":v["unit"],"kind":v["kind"]} for k,v in sorted(products.items()) if q.casefold() in (k+" "+v["name"]).casefold()]
            return {"company":company,"version":w["version"],"total":len(rows),"rows":rows[offset:offset+limit]}
        if method=="POST" and path==API+"/operations":
            exact(body,("kind",),("scenario","offset","limit","query","blocked_only"))
            kind=body["kind"];name=scenario(body)
            offset=body.get("offset",0);limit=body.get("limit",50);q=body.get("query","")
            blocked=body.get("blocked_only",False)
            if kind not in ("purchases","production","capacity","stock") or type(offset) is not int or type(limit) is not int or not 0<=offset<=1000000 or not 1<=limit<=100 or not isinstance(q,str) or len(q)>100 or type(blocked) is not bool or (blocked and kind!="production"):
                fail(400,"Filtro operacional inválido.")
            w=self.workspace(actor);d=w["data"];s=d["snapshot"];a=d["analysis"];sc=a["screens"][name]
            products=s["data"]["products"];p=a["scenario_plan"] if name in ("negotiation_only","negotiation_and_residual_new") else a["original_plan"]
            if kind=="purchases":
                proposals={x["id"]:x for x in p["proposals"] if x["kind"]=="purchase"}
                rows=[{**x,"kind":"new_purchase","unit":products[x["sku"]]["unit"],"release_date":proposals[x["id"]]["release_date"]} for x in sc["purchase_scenario"]]
                rows.extend({**x,"kind":"negotiation","unit":products[x["sku"]]["unit"],"target":x["due"],"conditional_arrival":x["due"],"included":True} for x in sc["conditional_receipts"])
            elif kind=="production":
                rows=[{**x,"unit":products[x["sku"]]["unit"]} for x in sc["orders"] if not blocked or x["status"]=="blocked"]
            elif kind=="capacity":
                rows=sc["capacity"]
            else:
                end=sc["inventory"][-1]
                rows=[{"sku":k,"name":v["name"],"unit":v["unit"],"opening":s["data"]["stock"][k]["physical"],
                       "excluded":s["data"]["stock"][k]["excluded"],"ending":end["stock"][k],"backlog":end["commercial_backlog"][k],
                       "first_shortage":p["inventory"][k]["exposure_first_shortage"],
                       "expiry":sum((e["quantity"] for e in sc.get("lot_events",{}).get(k,[]) if e["type"]=="expiry"),Decimal(0)) if k in sc.get("lot_events",{}) else None} for k,v in sorted(products.items())]
            rows=[x for x in rows if q.casefold() in " ".join(str(x.get(k,"")) for k in ("sku","id","name","resource","status")).casefold()]
            return {"company":company,"version":w["version"],"scenario":name,"kind":kind,"total":len(rows),"rows":rows[offset:offset+limit],
                    "limitations":["Triagem e propostas condicionais, não execução no ERP. Quantidades de SKUs diferentes não são somadas."]}
        if method=="POST" and path==API+"/sku":
            exact(body,("sku",),("scenario",))
            w=self.workspace(actor);d=w["data"];a=d["analysis"];s=d["snapshot"];sku=body["sku"];name=scenario(body)
            if not isinstance(sku,str) or sku not in s["data"]["products"]:
                fail(404,"SKU não encontrado neste escopo.")
            sc=a["screens"][name];p=a["scenario_plan"] if name in ("negotiation_only","negotiation_and_residual_new") else a["original_plan"]
            return {"company":company,"version":w["version"],"scenario":name,"sku":sku,"product":s["data"]["products"][sku],
                    "opening":s["data"]["stock"][sku],"mrp":p["inventory"][sku],
                    "days":[{"date":x["date"],"stock":x["stock"][sku],"backlog":x["commercial_backlog"][sku]} for x in sc["inventory"]],
                    "proposals":[x for x in p["proposals"] if x["sku"]==sku][:100],
                    "orders":[x for x in sc["orders"] if x["sku"]==sku][:100],
                    "limitations":["Listas limitadas a 100 registros por tipo; propostas não são ordens liberadas."]}
        if method=="POST" and path==API+"/oracle":
            exact(body,("question",),("sku","scenario","use_model","tasks"))
            if type(body.get("use_model",False)) is not bool:
                fail(400,"Seleção de modelo inválida.")
            w=self.workspace(actor);c=self.context(actor,w);role=actor["role"]
            if body.get("use_model") and self.model is None:
                fail(409,"Modelo local não habilitado pelo operador.")
            result=run(w["data"],w["version"],scenario(body),body["question"],role,body.get("sku"),body.get("tasks"),
                       c.get("finance") if role in FIN_ROLES else None,c.get("dictionary") if role=="admin" else None,c.get("stress"),
                       self.model if body.get("use_model") else None,forecast_raw=c.get("forecast"),lead_raw=c.get("lead"),weighted_stress=c.get("weighted_stress"))
            RunLog(self.root/company/"web_runs.sqlite").record(actor,result)
            return result
        if method=="GET" and path==API+"/financial":
            self.guard(actor,FIN_ROLES)
            w=self.workspace(actor);c=self.context(actor,w)
            if "finance" not in c:
                fail(409,"Premissas financeiras indisponíveis.")
            f=financial(w,c["finance"])
            return {"company":company,"version":w["version"],"as_of":f["as_of"],"synthetic":f["synthetic"],
                    "scenarios":{k:{m:v[m] for m in ("new_purchase","negotiated_purchase","revenue_risk","margin_risk","ending_stock","average_stock","blocked_orders")} for k,v in f["scenarios"].items()},
                    "comparison":f["comparison"],"limitations":f["limitations"]}
        if path in (API+"/decisions",API+"/decisions/read",API+"/decisions/publish",API+"/decisions/review"):
            self.guard(actor,READ_ROLES)
            d=Decisions(self.root,self.access_path,company)
            if method=="GET" and path==API+"/decisions":
                with closing(d.connect()) as db:
                    rows=db.execute("SELECT p.id,p.version,p.author,p.created,r.action FROM proposals p LEFT JOIN reviews r ON r.proposal=p.id WHERE p.company=? ORDER BY p.created DESC LIMIT 100",(company,)).fetchall()
                return {"company":company,"rows":[dict(x) for x in rows],"limit":100}
            if method=="POST" and path==API+"/decisions/read":
                exact(body,("id",))
                with closing(d.connect()) as db:
                    payload,fingerprint,review=d.read_row(db,body["id"])
                # Do not send archived input files, even to planners.
                return {"proposal":{k:v for k,v in payload.items() if k!="inputs"},"fingerprint":fingerprint,"review":review}
            if method=="POST" and path==API+"/decisions/publish":
                self.guard(actor,CREATE_ROLES)
                exact(body,("password","version"))
                w=self.workspace(actor);c=self.context(actor,w)
                if body["version"]!=w["version"] or not {"finance","policy"}<=set(c):
                    fail(409,"Versão ou premissas indisponíveis.")
                self.sessions.reauthenticate(actor,body["password"])
                return d.publish(actor["user"],body["password"],c["finance"],c["policy"],c.get("suppliers"),c.get("transfers"),expected_version=w["version"],premises_ref=c.get("premises_ref"))
            if method=="POST" and path==API+"/decisions/review":
                self.guard(actor,REVIEW_ROLES)
                exact(body,("id","password","action","reason"),("candidate",))
                self.sessions.reauthenticate(actor,body["password"])
                return d.review(actor["user"],body["password"],body["id"],body["action"],body["reason"],body.get("candidate"))
        fail(404,"Rota não encontrada.")

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    def __init__(self,app,port=8765):
        self.app=app
        self.slots=threading.BoundedSemaphore(8)
        super().__init__(("127.0.0.1",port),Handler)
        self.host="127.0.0.1:"+str(self.server_port)
        self.origin="http://"+self.host
    def process_request(self,request,address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self,request,address):
        try:
            super().process_request_thread(request,address)
        finally:
            self.slots.release()

class Handler(BaseHTTPRequestHandler):
    server_version="FORJA"
    sys_version=""
    def setup(self):
        self.request.settimeout(10)
        super().setup()
    def log_message(self,*args):
        pass  # Never log credentials, request body or query parameters.
    def send_json(self,status,result,cookie=None):
        raw=canonical(result).encode("utf-8")
        if len(raw)>MAX_RESPONSE:
            status=413;raw=b'{"error":"Resposta excede limite."}';cookie=None
        self.send_response(status)
        self.send_header("Content-Type","application/json; charset=utf-8")
        self.send_header("Content-Length",str(len(raw)))
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if cookie is not None:
            # Plain HTTP is intentionally restricted to loopback. Secure cookies
            # require HTTPS in a future remote deployment.
            self.send_header("Set-Cookie",COOKIE+"="+cookie+"; Path=/; HttpOnly; SameSite=Strict"+("; Max-Age=0" if not cookie else ""))
        self.send_header("Connection","close")
        self.end_headers()
        self.close_connection=True
        self.wfile.write(raw)
    def request_token(self):
        try:
            c=SimpleCookie()
            c.load(self.headers.get("Cookie",""))
            return c[COOKIE].value if COOKIE in c else None
        except CookieError:
            return None
    def handle_api(self,method):
        try:
            if self.headers.get_all("Host")!=[self.server.host]:
                fail(403,"Host não permitido.")
            origin=self.headers.get_all("Origin")
            if (method=="POST" and origin!=[self.server.origin]) or (origin is not None and origin!=[self.server.origin]):
                fail(403,"Origem não permitida.")
            if self.headers.get("Sec-Fetch-Site") in ("cross-site","same-site"):
                fail(403,"Requisição de outra origem.")
            if "?" in self.path or "#" in self.path or not self.path.startswith(API+"/"):
                fail(404,"Rota não encontrada.")
            body={}
            if method=="POST":
                if self.headers.get("Transfer-Encoding") or self.headers.get_content_type()!="application/json":
                    fail(415,"Somente JSON sem transferência fragmentada.")
                lengths=self.headers.get_all("Content-Length")
                if not lengths or len(lengths)!=1 or not re.fullmatch(r"[0-9]{1,8}",lengths[0]):
                    fail(400,"Tamanho inválido.")
                n=int(lengths[0])
                if not 1<=n<=MAX_BODY:
                    fail(413,"Corpo da requisição excede limite.")
                raw=self.rfile.read(n)
                if len(raw)!=n:
                    fail(400,"Corpo incompleto.")
                try:
                    body=json_load(raw.decode("utf-8"))
                except (ValueError,UnicodeError,RecursionError):
                    fail(400,"JSON inválido.")
                if not isinstance(body,dict):
                    fail(400,"Objeto JSON obrigatório.")
            result,cookie=self.server.app.dispatch(method,self.path,body,self.request_token(),self.headers.get("X-CSRF-Token"))
            self.send_json(200,result,cookie)
        except HTTPError as exc:
            self.send_json(exc.status,{"error":str(exc)})
        except (ConfigurationError,ValueError,TypeError,KeyError,ArithmeticError,RecursionError,sqlite3.Error,OSError):
            self.send_json(409,{"error":"Dados ou operação indisponíveis. Revise versão, premissas e permissões."})
        except Exception:
            self.send_json(500,{"error":"Falha interna. Consulte o operador."})
    def do_GET(self):
        if self.path in ASSETS:
            if self.headers.get_all("Host")!=[self.server.host] or self.headers.get("Sec-Fetch-Site") in ("cross-site","same-site"):
                self.send_json(403,{"error":"Origem não permitida."})
                return
            origin=self.headers.get_all("Origin")
            if origin is not None and origin!=[self.server.origin]:
                self.send_json(403,{"error":"Origem não permitida."})
                return
            filename,mime=ASSETS[self.path]
            try:
                raw=(WEB/filename).read_bytes()
            except OSError:
                self.send_json(404,{"error":"Recurso indisponível."})
                return
            self.send_response(200)
            self.send_header("Content-Type",mime)
            self.send_header("Content-Length",str(len(raw)))
            self.send_header("Cache-Control","no-store")
            self.send_header("X-Content-Type-Options","nosniff")
            self.send_header("X-Frame-Options","DENY")
            self.send_header("Referrer-Policy","no-referrer")
            self.send_header("Content-Security-Policy","default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.send_header("Connection","close")
            self.end_headers()
            self.close_connection=True
            self.wfile.write(raw)
            return
        self.handle_api("GET")
    def do_POST(self):
        self.handle_api("POST")

def main():
    p=argparse.ArgumentParser(description="FORJA | API local 127.0.0.1 (não expor à rede)")
    p.add_argument("--raiz",required=True,type=Path)
    p.add_argument("--acessos",required=True,type=Path)
    p.add_argument("--config",required=True,type=Path)
    p.add_argument("--porta",type=int,default=8765)
    a=p.parse_args()
    try:
        require(1024<=a.porta<=65535,"Porta inválida")
        app=Application(a.raiz,a.acessos,read_json(a.config))
        with Server(app,a.porta) as server:
            print("FORJA | API LOCAL:",server.origin+API,flush=True)
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    except (ConfigurationError,ValueError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
