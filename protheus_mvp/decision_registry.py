"""Version-pinned economic proposals and separated human review.

Local operator boundary only: protect all stores with OS ACLs. No ERP action.
"""
import argparse
import getpass
import json
import re
import sqlite3
import uuid
from contextlib import closing
from pathlib import Path

from normalizer import require,text,ConfigurationError
from local_access import Access,valid
from synchronization import Registry,canonical,sha,engine_hash,now
from active_workspace import load,economic
from connectors import read_json

REVIEW_ROLES={"finance","admin"}
READ_ROLES={"planner","finance","admin"}
CREATE_ROLES={"planner","admin"}
KEY=re.compile(r"[a-f0-9]{32}",re.ASCII)

def identity(value):
    require(isinstance(value,str) and KEY.fullmatch(value) is not None,"ID de decisão inválido")
    return value

def compact(result):
    rows=[]
    for c in result["candidates"]:
        row={k:v for k,v in c.items() if k!="metrics"}
        if c["status"]=="calculated":
            m=c["metrics"]
            row["metrics"]={k:m[k] for k in ("axes","eligible","reasons","min_cash","new_purchase_commitment","negotiated_commitment","ending_backlog","blocked_fixed","expiry_by_sku","purchase_acquisition_bridge")}
        rows.append(row)
    return {k:v for k,v in result.items() if k!="candidates"}|{"candidates":rows}

class Decisions:
    def __init__(self,root,access_path,company):
        valid(company)
        require(re.fullmatch(r"[A-Za-z0-9_-]{1,80}",company) is not None,"Escopo inválido")
        self.root=Path(root).resolve()
        self.company=company
        self.access=Access(access_path)
        # The registry is local and scoped; never accept arbitrary database path
        # from an application user. CLI operator owns root.
        self.path=self.root/company/"decisions.sqlite"
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with closing(self.connect()) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS proposals (
                id TEXT PRIMARY KEY, company TEXT NOT NULL, version TEXT NOT NULL,
                author TEXT NOT NULL, created TEXT NOT NULL, engine TEXT NOT NULL,
                payload TEXT NOT NULL, fingerprint TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS reviews (
                proposal TEXT PRIMARY KEY REFERENCES proposals(id), reviewer TEXT NOT NULL,
                role TEXT NOT NULL, action TEXT NOT NULL CHECK(action IN ('approved','rejected')),
                candidate INTEGER, reason TEXT NOT NULL, created TEXT NOT NULL,
                proposal_fingerprint TEXT NOT NULL);
            """)
    def connect(self):
        db=sqlite3.connect(self.path,timeout=15)
        db.execute("PRAGMA foreign_keys=ON")
        db.row_factory=sqlite3.Row
        return db
    def current(self,version,engine):
        state=Registry(self.root,self.company).status()
        require(state["active"] is not None and state["active"]["id"]==version and state["integrity_ok"] and not state["stale"],"Versão operacional mudou, está inválida ou desatualizada")
        require(engine==engine_hash()==state["active"]["metadata"]["engine_sha256"],"Motor alterado; sincronize e calcule novamente")
    def publish(self,user,password,finance,policy,suppliers=None,transfers=None,expected_version=None,premises_ref=None):
        actor=self.access.authenticate(user,password,self.company,CREATE_ROLES)
        w=load(self.root,self.company)
        version=w["version"]
        require(expected_version is None or expected_version==version,"Premissas pertencem a outra versão operacional")
        engine=engine_hash()
        inputs=json.loads(canonical({"finance":finance,"policy":policy,"suppliers":suppliers,"transfers":transfers}))
        if premises_ref is not None:
            from premises_registry import Premises
            ctx=Premises(self.root,self.company).current(version,premises_ref)
            require(inputs==json.loads(canonical({k:ctx.get(k) for k in inputs})),"Parâmetros não correspondem à revisão publicada")
        report=compact(economic(w,inputs["finance"],inputs["policy"],inputs["suppliers"],inputs["transfers"]))
        require(report["company"]==self.company,"Resultado econômico de outra empresa")
        self.current(version,engine)
        if premises_ref is not None:
            Premises(self.root,self.company).current(version,premises_ref)
        ref=uuid.uuid4().hex
        payload={"id":ref,"company":self.company,"version":version,"author":actor["user"],"created":now(),"engine":engine,
                 "inputs":inputs,"report":report,**({"premises_ref":premises_ref} if premises_ref is not None else {})}
        encoded=canonical(payload)
        fingerprint=sha(payload)
        with closing(self.connect()) as db,db:
            db.execute("INSERT INTO proposals VALUES(?,?,?,?,?,?,?,?)",(ref,self.company,version,actor["user"],payload["created"],engine,encoded,fingerprint))
        return {"id":ref,"version":version,"fingerprint":fingerprint,"status":"proposed","frontier":report["frontier"]}
    def read_row(self,db,ref):
        row=db.execute("SELECT * FROM proposals WHERE id=? AND company=?",(identity(ref),self.company)).fetchone()
        require(row is not None,"Decisão não encontrada neste escopo")
        payload=json.loads(row["payload"])
        require(sha(payload)==row["fingerprint"],"Integridade da proposta inválida")
        require(all(payload[k]==row[k] for k in ("id","company","version","author","created","engine")),"Metadados da proposta divergentes")
        review=db.execute("SELECT * FROM reviews WHERE proposal=?",(ref,)).fetchone()
        if review:
            require(review["proposal_fingerprint"]==row["fingerprint"],"Revisão não corresponde à proposta")
        return payload,row["fingerprint"],dict(review) if review else None
    def read(self,user,password,ref):
        self.access.authenticate(user,password,self.company,READ_ROLES)
        with closing(self.connect()) as db:
            payload,fingerprint,review=self.read_row(db,ref)
        return {"proposal":payload,"fingerprint":fingerprint,"review":review,"status":review["action"] if review else "proposed"}
    def review(self,user,password,ref,action,reason,candidate=None):
        actor=self.access.authenticate(user,password,self.company,REVIEW_ROLES)
        require(action in ("approved","rejected"),"Ação de revisão inválida")
        reason=text(reason,"Justificativa humana")
        require(len(reason)<=2000,"Justificativa excede limite")
        with closing(self.connect()) as db,db:
            db.execute("BEGIN IMMEDIATE")
            payload,fingerprint,previous=self.read_row(db,ref)
            require(previous is None,"Decisão já revisada; crie nova proposta")
            require(payload["author"]!=actor["user"],"Autor não pode revisar a própria proposta")
            if action=="approved":
                self.current(payload["version"],payload["engine"])
                if "premises_ref" in payload:
                    from premises_registry import Premises
                    Premises(self.root,self.company).current(payload["version"],payload["premises_ref"])
                require(type(candidate) is int,"Informe candidato aprovado")
                selected=[x for x in payload["report"]["candidates"] if x.get("id")==candidate and x["status"]=="calculated"]
                require(len(selected)==1 and selected[0]["metrics"]["eligible"],"Candidato inexistente ou inelegível")
                # Require the non-dominated set for approval, not merely feasible.
                require(candidate in payload["report"]["frontier"],"Candidato fora da fronteira; ajuste premissas e recalcule")
            else:
                require(candidate is None,"Rejeição se refere à proposta inteira")
            db.execute("INSERT INTO reviews VALUES(?,?,?,?,?,?,?,?)",(ref,actor["user"],actor["role"],action,candidate,reason,now(),fingerprint))
        return {"id":ref,"status":action,"candidate":candidate,"version":payload["version"],"fingerprint":fingerprint}

def main():
    p=argparse.ArgumentParser(description="FORJA | registro de decisões, sem execução ERP")
    p.add_argument("company")
    p.add_argument("--raiz",type=Path,required=True)
    p.add_argument("--acessos",type=Path,required=True)
    p.add_argument("--usuario",required=True)
    sub=p.add_subparsers(dest="action",required=True)
    a=sub.add_parser("publish")
    a.add_argument("--financeiro",type=Path,required=True)
    a.add_argument("--politica",type=Path,required=True)
    a.add_argument("--fornecedores",type=Path)
    a.add_argument("--transferencias",type=Path)
    a=sub.add_parser("read");a.add_argument("id")
    for name in ("approve","reject"):
        a=sub.add_parser(name)
        a.add_argument("id");a.add_argument("--motivo",required=True)
        if name=="approve":
            a.add_argument("--candidato",type=int,required=True)
    args=p.parse_args()
    try:
        d=Decisions(args.raiz,args.acessos,args.company)
        password=getpass.getpass("Senha: ")
        if args.action=="publish":
            out=d.publish(args.usuario,password,read_json(args.financeiro),read_json(args.politica),
                          read_json(args.fornecedores) if args.fornecedores else None,read_json(args.transferencias) if args.transferencias else None)
        elif args.action=="read":
            out=d.read(args.usuario,password,args.id)
        else:
            out=d.review(args.usuario,password,args.id,"approved" if args.action=="approve" else "rejected",args.motivo,getattr(args,"candidato",None))
        print(json.dumps(json.loads(canonical(out)),indent=2,ensure_ascii=False))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")
if __name__=="__main__":
    main()
