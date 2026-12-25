"""Immutable-by-application parameter revisions pinned to a verified operational cut.

A local operator controls storage and identity. Hashes detect accidental changes,
not a malicious administrator able to modify both database and hashes.
"""
import argparse
import getpass
import json
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from normalizer import require,text,ConfigurationError
from synchronization import Registry,COMPANY,VERSION,canonical,sha,now,engine_hash
from active_workspace import load,financial,economic
from local_access import Access
from connectors import read_json

KEYS={"finance","policy","suppliers","transfers","dictionary","stress","forecast","lead","weighted_stress"}

def verify_contract(w,inputs):
    require(isinstance(inputs,dict) and bool(inputs) and set(inputs)<=KEYS,"Pacote de premissas inválido")
    require(all(isinstance(v,dict) for v in inputs.values()),"Premissas devem ser objetos")
    require("policy" not in inputs or "finance" in inputs,"Política econômica exige financeiro")
    require(not ({"suppliers","transfers"}&set(inputs)) or "policy" in inputs,"Alternativas exigem política econômica")
    result={}
    if "policy" in inputs:
        report=economic(w,inputs["finance"],inputs["policy"],inputs.get("suppliers"),inputs.get("transfers"))
        result["economic"]={"status":report["status"],"candidates":len(report["candidates"]),"frontier":report["frontier"]}
    elif "finance" in inputs:
        report=financial(w,inputs["finance"])
        result["financial"]={"scenarios":sorted(report["scenarios"])}
    if "dictionary" in inputs:
        from sx3_catalog import audit
        report=audit(w["data"],inputs["dictionary"],w["version"])
        result["dictionary"]={"fingerprint":report["fingerprint"],"counts":report["counts"],"metadata_covered":report["mapping_metadata_covered"]}
    if "forecast" in inputs:
        from demand_forecast import evaluate
        forecast=evaluate(w["data"]["snapshot"],inputs["forecast"])
        result["forecast"]={"validated_items":len(forecast["items"])}
    if "lead" in inputs:
        from supply_uncertainty import lead_times
        lead=lead_times(w["data"]["snapshot"],inputs["lead"])
        result["lead"]={"validated_groups":len(lead["groups"])}
    if "weighted_stress" in inputs:
        from supply_uncertainty import weighted_risk
        require("stress" in inputs,"Pesos exigem hipóteses de estresse")
        weighted=weighted_risk(w["data"],inputs["stress"],inputs["weighted_stress"])
        result["weighted_stress"]={"status":weighted["status"]}
    if "stress" in inputs:
        from stress_testing import clean
        _,shocks=clean(w["data"],inputs["stress"])
        result["stress"]={"validated_hypotheses":len(shocks),"replayed":False}
    return result

class Premises:
    def __init__(self,root,company):
        require(isinstance(company,str) and COMPANY.fullmatch(company) is not None,"Empresa inválida")
        self.root=Path(root).resolve()
        self.company=company
        self.path=self.root/company/"premises.sqlite"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS revisions (
                id TEXT PRIMARY KEY, company TEXT NOT NULL, version TEXT NOT NULL,
                created TEXT NOT NULL, author TEXT NOT NULL, engine TEXT NOT NULL,
                payload TEXT NOT NULL, fingerprint TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS pointer (
                slot INTEGER PRIMARY KEY CHECK(slot=1),
                revision TEXT NOT NULL REFERENCES revisions(id));
            """)
    def connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.execute("PRAGMA foreign_keys=ON")
        db.row_factory=sqlite3.Row
        return db
    def operational_current(self,version,engine):
        status=Registry(self.root,self.company).status()
        a=status["active"]
        require(a is not None and a["id"]==version and status["integrity_ok"] and not status["stale"],"Versão operacional inválida ou alterada")
        require(engine==engine_hash()==a["metadata"]["engine_sha256"],"Motor divergente")
    def active_id(self,db):
        row=db.execute("SELECT revision FROM pointer WHERE slot=1").fetchone()
        return row[0] if row else None
    def row(self,db,ref):
        require(isinstance(ref,str) and VERSION.fullmatch(ref) is not None,"ID de premissas inválido")
        row=db.execute("SELECT * FROM revisions WHERE id=? AND company=?",(ref,self.company)).fetchone()
        require(row is not None,"Revisão inexistente neste escopo")
        payload=json.loads(row["payload"])
        require(isinstance(payload,dict) and sha(payload)==row["fingerprint"],"Integridade das premissas inválida")
        require(all(payload[k]==row[k] for k in ("id","company","version","created","author","engine")),"Metadados de premissas divergentes")
        return payload,row["fingerprint"]
    def status(self):
        with closing(self.connect()) as db:
            ref=self.active_id(db)
            if ref is None:
                return {"company":self.company,"active":None}
            p,h=self.row(db,ref)
        return {"company":self.company,"active":{k:p[k] for k in ("id","version","created","author","engine","previous","checks")},"fingerprint":h}
    def publish(self,access_path,user,password,expected_version,expected_previous,inputs,reason):
        actor=Access(access_path).authenticate(user,password,self.company,{"admin"})
        require(expected_previous is None or isinstance(expected_previous,str) and VERSION.fullmatch(expected_previous) is not None,"Revisão anterior inválida")
        reason=text(reason,"Justificativa")
        require(len(reason)<=2000,"Justificativa extensa")
        w=load(self.root,self.company)
        version=w["version"]
        require(expected_version==version,"Versão operacional divergente")
        engine=engine_hash()
        inputs=json.loads(canonical(inputs))
        checks=verify_contract(w,inputs)
        ref=uuid.uuid4().hex
        payload={"id":ref,"company":self.company,"version":version,"created":now(),"author":actor["user"],"engine":engine,
                 "previous":expected_previous,"reason":reason,"inputs":inputs,"checks":checks,
                 "profile_hash":w["data"]["snapshot"]["profile_hash"]}
        fingerprint=sha(payload)
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            require(self.active_id(db)==expected_previous,"Premissas alteradas por outra publicação; consulte status")
            if expected_previous is not None:
                self.row(db,expected_previous)
            self.operational_current(version,engine)
            db.execute("INSERT INTO revisions VALUES(?,?,?,?,?,?,?,?)",(ref,self.company,version,payload["created"],actor["user"],engine,canonical(payload),fingerprint))
            db.execute("INSERT INTO pointer VALUES(1,?) ON CONFLICT(slot) DO UPDATE SET revision=excluded.revision",(ref,))
        return {"id":ref,"version":version,"fingerprint":fingerprint,"checks":checks}
    def current(self,version,expected=None,operational=True):
        with closing(self.connect()) as db:
            db.execute("BEGIN")
            ref=self.active_id(db)
            require(ref is not None,"Premissas ainda não publicadas")
            p,h=self.row(db,ref)
            require(p["version"]==version and p["engine"]==engine_hash(),"Premissas de outra versão ou motor")
            if expected is not None:
                require(expected=={"id":ref,"fingerprint":h},"Revisão de premissas substituída")
            if operational:
                self.operational_current(version,p["engine"])
            return {"version":version,**p["inputs"],"premises_ref":{"id":ref,"fingerprint":h}}
    def historical(self,access_path,user,password,ref):
        Access(access_path).authenticate(user,password,self.company,{"admin"})
        with closing(self.connect()) as db:
            p,h=self.row(db,ref)
        return {"revision":p,"fingerprint":h}

def main():
    parser=argparse.ArgumentParser(description="FORJA | premissas versionadas por empresa")
    parser.add_argument("company")
    parser.add_argument("--raiz",type=Path,required=True)
    parser.add_argument("--acessos",type=Path,required=True)
    parser.add_argument("--usuario",required=True)
    sub=parser.add_subparsers(dest="action",required=True)
    sub.add_parser("status")
    pub=sub.add_parser("publish")
    pub.add_argument("--versao",required=True)
    pub.add_argument("--anterior",help="Omitir somente na primeira revisão")
    pub.add_argument("--arquivo",type=Path,required=True)
    pub.add_argument("--motivo",required=True)
    rd=sub.add_parser("read");rd.add_argument("id")
    a=parser.parse_args()
    try:
        password=getpass.getpass("Senha: ")
        # Authenticate before creating a store through the CLI.
        Access(a.acessos).authenticate(a.usuario,password,a.company,{"admin"})
        reg=Premises(a.raiz,a.company)
        if a.action=="publish":
            out=reg.publish(a.acessos,a.usuario,password,a.versao,a.anterior,read_json(a.arquivo),a.motivo)
        elif a.action=="read":
            out=reg.historical(a.acessos,a.usuario,password,a.id)
        else:
            out=reg.status()
        print(json.dumps(out,ensure_ascii=False,indent=2))
    except (ConfigurationError,ValueError,TypeError,KeyError,OSError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
