"""Versioned local ingestion and conservative publication of planning snapshots.

A registry transaction serializes updates per company. ERP adapters only read.
An interrupted or rejected candidate never replaces the active version.
"""
import argparse
import hashlib
import json
import re
import sqlite3
import tempfile
import time
import uuid
from contextlib import closing
from datetime import datetime,timezone,date
from decimal import Decimal
from pathlib import Path

from connectors import create_bundle,import_bundle,open_snapshot,read_json,write_json,profile_digest,digest
from normalizer import ROOT,ConfigurationError,require
from pipeline import run_pipeline,STAGE_NAMES
from local_routing import empty as empty_routing

REQUIRED_STAGES=("normalization","materials")
COMPANY=re.compile(r"[A-Za-z0-9_-]{1,80}",re.ASCII)
VERSION=re.compile(r"[a-f0-9]{32}",re.ASCII)

def now():
    return datetime.now(timezone.utc).isoformat()

def timestamp(value):
    result=datetime.fromisoformat(value)
    require(result.tzinfo is not None,"Instante de extração sem fuso")
    return result

def encode(value):
    if isinstance(value,Decimal):
        return str(value)
    raise TypeError("Tipo não serializável: "+type(value).__name__)

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),default=encode)

def sha(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()

def engine_hash():
    # Conservative invalidation: any change to the local application code
    # triggers a new calculation, even if the change is unrelated to MRP.
    return sha({p.name:digest(p) for p in sorted(ROOT.glob("*.py")) if not p.name.startswith("test_")})

def table_fingerprints(manifest):
    return {alias:{"status":v["status"],**({"sha256":v["sha256"],"rows":v["rows"]} if v["status"]=="available" else {"reason":v["reason"]})}
            for alias,v in sorted(manifest["tables"].items())}

def changed_tables(before,after):
    return sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))

def local_inputs(store_path,company):
    if store_path is None:
        return [],empty_routing()
    from complements import Store
    # Read a consistent local cut, without creating a new store implicitly.
    path=Path(store_path).resolve()
    require(path.is_file(),"Banco de cadastros não encontrado")
    import local_routing
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        entries=[{"kind":k,"item":i,"day":d,"value":Decimal(v),"reason":r,"updated_at":t}
                 for k,i,d,v,r,t in db.execute("SELECT kind,item,day,value,reason,updated_at FROM complement WHERE company=? ORDER BY kind,item,day",(company,))]
        local=local_routing.read(db,company)
    return entries,local

def summary(data):
    analysis=data["analysis"]
    out={"stages":data["stages"],"purchases":[],"scenarios":{}}
    if analysis is not None:
        out["purchases"]=analysis["new_purchase_comparison"]
        for key,r in analysis.get("screens",{}).items():
            out["scenarios"][key]={"blocked_orders":sum(x["status"]=="blocked" for x in r["orders"]),
                                   "final_backlog":r["inventory"][-1]["commercial_backlog"]}
            if "commercial_service" in r:
                out["scenarios"][key]["commercial_service"]=r["commercial_service"]
            if "lot_events" in r:
                out["scenarios"][key]["lot_events"]=r["lot_events"]
                out["scenarios"][key]["lot_opening_exclusions"]=r["lot_opening_exclusions"]
    if "fiscal_extract" in data:
        out["fiscal_extract"]=data["fiscal_extract"]
        if data["fiscal_extract"]["status"]=="reconciled":
            out["fiscal_extract_sha256"]=sha(data["snapshot"]["data"]["mapped_fiscal_extract"])
    return json.loads(canonical(out))

class Registry:
    def __init__(self,root,company):
        require(isinstance(company,str) and COMPANY.fullmatch(company) is not None,"Identificador de empresa inválido")
        self.company=company
        self.root=Path(root).resolve()/company
        self.root.mkdir(parents=True,exist_ok=True)
        self.versions=self.root/"versions"
        self.versions.mkdir(exist_ok=True)
        self.path=self.root/"registry.sqlite"
        with closing(self.connect()) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS versions(
                id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL,
                snapshot_date TEXT NOT NULL, extracted_at TEXT NOT NULL,
                published_at TEXT NOT NULL, metadata TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS active(
                singleton INTEGER PRIMARY KEY CHECK(singleton=1),
                version_id TEXT NOT NULL REFERENCES versions(id),
                verified_at TEXT NOT NULL, verified_extraction TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS attempts(
                id INTEGER PRIMARY KEY, started_at TEXT NOT NULL,
                finished_at TEXT NOT NULL, status TEXT NOT NULL,
                version_id TEXT, detail TEXT NOT NULL, changed_tables TEXT NOT NULL);
            """)

    def connect(self):
        db=sqlite3.connect(self.path,timeout=30)
        db.execute("PRAGMA foreign_keys=ON")
        return db

    def version_path(self,version):
        require(isinstance(version,str) and VERSION.fullmatch(version) is not None,"Versão inválida")
        return self.versions/version

    def active(self,db):
        row=db.execute("SELECT v.id,v.fingerprint,v.snapshot_date,v.extracted_at,v.published_at,v.metadata,a.verified_at,a.verified_extraction FROM active a JOIN versions v ON v.id=a.version_id WHERE a.singleton=1").fetchone()
        if row is None:
            return None
        keys=("id","fingerprint","snapshot_date","extracted_at","published_at","metadata","verified_at","verified_extraction")
        result=dict(zip(keys,row))
        result["metadata"]=json.loads(result["metadata"])
        return result

    def event(self,db,started,status,version,detail,changed):
        db.execute("INSERT INTO attempts(started_at,finished_at,status,version_id,detail,changed_tables) VALUES (?,?,?,?,?,?)",
                   (started,now(),status,version,detail,canonical(changed)))

    def status(self,max_age_minutes=60):
        require(type(max_age_minutes) is int and max_age_minutes>0,"Idade máxima inválida")
        with closing(self.connect()) as db:
            active=self.active(db)
            attempt=db.execute("SELECT started_at,finished_at,status,version_id,detail,changed_tables FROM attempts ORDER BY id DESC LIMIT 1").fetchone()
            count=db.execute("SELECT COUNT(*) FROM versions").fetchone()[0]
        latest=None
        if attempt:
            latest=dict(zip(("started_at","finished_at","status","version_id","detail","changed_tables"),attempt))
            latest["changed_tables"]=json.loads(latest["changed_tables"])
        age=None
        stale=True
        integrity=False
        if active:
            age=(datetime.now(timezone.utc)-timestamp(active["verified_extraction"])).total_seconds()/60
            stale=age<0 or age>max_age_minutes or bool(latest and latest["status"]=="failed")
            try:
                p,_=open_snapshot(self.version_path(active["id"]))
                require(p["company_id"]==self.company,"Empresa da versão divergente")
                require(digest(self.version_path(active["id"])/"calculation.json")==active["metadata"]["calculation_sha256"],"Resultado alterado")
                if "local_archive_sha256" in active["metadata"]:
                    require(digest(self.version_path(active["id"])/"local_inputs.json")==active["metadata"]["local_archive_sha256"],"Cadastros arquivados alterados")
                integrity=True
            except (ConfigurationError,ValueError,KeyError,TypeError,OSError):
                stale=True
        return {"company_id":self.company,"active":active,"last_attempt":latest,"version_count":count,
                "source_age_minutes":age,"stale":stale,"integrity_ok":integrity}

    def sync(self,profile,extractor,entries=(),local=None,require_capacity=True):
        require(profile["company_id"]==self.company,"Perfil de outra empresa")
        require(type(require_capacity) is bool,"Política de capacidade inválida")
        entries=list(entries)
        local=empty_routing() if local is None else local
        started=now()
        changed=[]
        with closing(self.connect()) as db:
            # Serialize writers only within this company's local registry.
            db.execute("BEGIN IMMEDIATE")
            previous=self.active(db)
            try:
                with tempfile.TemporaryDirectory(prefix="candidate-",dir=self.root) as tmp:
                    tmp=Path(tmp)
                    bundle=tmp/"bundle"
                    candidate=tmp/"work"
                    extractor(bundle)
                    manifest=read_json(bundle/"manifest.json")
                    # Always verify bundle contents, even when unchanged.
                    import_bundle(profile,bundle,candidate)
                    mapped,path=open_snapshot(candidate)
                    extracted=timestamp(manifest["extracted_at"])
                    current_date=date.fromisoformat(mapped["snapshot_date"])
                    require(extracted<=datetime.now(timezone.utc),"Extração com instante futuro")
                    tables=table_fingerprints(manifest)
                    inputs_hash=sha({"entries":entries,"local":local})
                    fingerprint=sha({"profile":profile_digest(profile),"source_kind":manifest["source_kind"],"tables":tables,
                                     "local":inputs_hash,"engine":engine_hash(),"require_capacity":require_capacity})
                    changed=changed_tables(previous["metadata"]["tables"] if previous else {},tables)
                    if previous:
                        require(current_date>=date.fromisoformat(previous["snapshot_date"]),"Data-base anterior à versão ativa")
                        require(extracted>=timestamp(previous["verified_extraction"]),"Extração anterior à última verificada")
                        if extracted==timestamp(previous["verified_extraction"]):
                            require(tables==previous["metadata"]["tables"],"Mesmo instante de extração com conteúdo divergente")
                        if fingerprint==previous["fingerprint"]:
                            old=self.version_path(previous["id"])
                            open_snapshot(old)
                            require(digest(old/"calculation.json")==previous["metadata"]["calculation_sha256"],"Resultado ativo alterado")
                            require(digest(old/"local_inputs.json")==previous["metadata"].get("local_archive_sha256"),"Cadastros ativos alterados")
                            db.execute("UPDATE active SET verified_at=?,verified_extraction=? WHERE singleton=1",(now(),manifest["extracted_at"]))
                            self.event(db,started,"unchanged",previous["id"],"Conteúdo, perfil e cadastros iguais; cálculo anterior reutilizado.",[])
                            db.commit()
                            return {"status":"unchanged","version_id":previous["id"],"changed_tables":[]}
                    data=run_pipeline(mapped,path,entries,local)
                    stages=data["stages"]
                    mandatory=set(REQUIRED_STAGES)
                    if require_capacity:
                        mandatory.add("capacity")
                    if previous:
                        # Never silently downgrade a previously calculated module.
                        mandatory.update(k for k,v in previous["metadata"]["stage_status"].items() if v=="calculated" and k!="source")
                    failed=sorted(k for k in mandatory if stages[k]["status"]!="calculated")
                    require(not failed,"Etapas obrigatórias bloqueadas: "+"; ".join(k+": "+stages[k]["detail"] for k in failed))
                    result=summary(data)
                    write_json(candidate/"calculation.json",result)
                    write_json(candidate/"local_inputs.json",json.loads(canonical({"entries":entries,"local":local})))
                    version=uuid.uuid4().hex
                    meta={"tables":tables,"stage_status":{k:v["status"] for k,v in stages.items()},"local_inputs_sha256":inputs_hash,
                          "calculation_sha256":digest(candidate/"calculation.json"),"local_archive_sha256":digest(candidate/"local_inputs.json"),"engine_sha256":engine_hash(),
                          "source_kind":manifest["source_kind"],"changed_tables":changed,"require_capacity":require_capacity}
                    published=now()
                    # Move completed immutable-by-convention directory first.
                    # If interrupted before registry commit it is an orphan,
                    # never active. Do not delete it on ambiguous commit errors.
                    candidate.rename(self.version_path(version))
                    db.execute("INSERT INTO versions VALUES (?,?,?,?,?,?)",(version,fingerprint,mapped["snapshot_date"],manifest["extracted_at"],published,canonical(meta)))
                    db.execute("INSERT INTO active VALUES (1,?,?,?) ON CONFLICT(singleton) DO UPDATE SET version_id=excluded.version_id,verified_at=excluded.verified_at,verified_extraction=excluded.verified_extraction",
                               (version,published,manifest["extracted_at"]))
                    self.event(db,started,"published",version,"Cálculo validado e publicado.",changed)
                    db.commit()
                    return {"status":"published","version_id":version,"changed_tables":changed}
            except Exception as exc:
                db.rollback()
                detail=str(exc) if isinstance(exc,ConfigurationError) else "Falha na extração/importação/cálculo; consulte a configuração local."
                # No update to the pointer on failure. Audit on new transaction.
                db.execute("BEGIN IMMEDIATE")
                current=self.active(db)
                self.event(db,started,"failed",current["id"] if current else None,detail,changed)
                db.commit()
                return {"status":"failed","version_id":current["id"] if current else None,"changed_tables":changed,"detail":detail}

def make_extractor(kind,profile,origin,config=None):
    if kind=="sqlite":
        return lambda dest:create_bundle(profile,origin,dest)
    if kind=="bundle":
        import shutil
        def copy_bundle(dest):
            source=Path(origin)
            require(source.is_dir(),"Pacote de origem não encontrado")
            dest.mkdir()
            shutil.copyfile(source/"manifest.json",dest/"manifest.json")
            from connectors import layout
            for alias in layout(profile):
                p=source/(alias+".csv")
                if p.is_file():
                    shutil.copyfile(p,dest/(alias+".csv"))
        return copy_bundle
    if kind in ("oracle","sqlserver"):
        from db_connectors import extract
        require(config is not None and config.get("engine")==kind,"Configuração de banco divergente")
        return lambda dest:extract(profile,config,dest)
    if kind=="api":
        from api_connector import export_api
        require(config is not None,"Informe configuração API")
        return lambda dest:export_api(profile,config,dest)
    raise ConfigurationError("Origem não suportada")

def show(result):
    print(json.dumps(result,ensure_ascii=False,indent=2,default=encode),flush=True)

def main():
    parser=argparse.ArgumentParser(description="FORJA — sincronização e versões locais")
    sub=parser.add_subparsers(dest="action",required=True)
    for action in ("demo","status","sync"):
        p=sub.add_parser(action)
        p.add_argument("--raiz",required=True,type=Path)
        if action in ("demo","status"):
            p.add_argument("company")
        if action=="status":
            p.add_argument("--idade-maxima",type=int,default=60)
        if action=="sync":
            p.add_argument("--perfil",required=True,type=Path)
            p.add_argument("--tipo",required=True,choices=("sqlite","bundle","oracle","sqlserver","api"))
            p.add_argument("--origem",type=Path)
            p.add_argument("--conexao",type=Path)
            p.add_argument("--cadastros",type=Path)
            p.add_argument("--somente-materiais",action="store_true")
            p.add_argument("--intervalo",type=int,default=0,help="Segundos entre ciclos; 0 executa uma vez")
    args=parser.parse_args()
    try:
        if args.action=="status":
            show(Registry(args.raiz,args.company).status(args.idade_maxima))
            return
        if args.action=="demo":
            from strategy_demo import build_strategy
            require(args.company in ("empresa_a","empresa_b"),"Empresa de demonstração inválida")
            with tempfile.TemporaryDirectory() as tmp:
                db=Path(tmp)/"fixture.sqlite"
                profile=build_strategy(args.company,db)
                registry=Registry(args.raiz,args.company)
                show(registry.sync(profile,make_extractor("sqlite",profile,db)))
                show(registry.status())
            return
        require(args.intervalo==0 or args.intervalo>=60,"Intervalo mínimo de 60 segundos")
        require(args.tipo not in ("sqlite","bundle") or args.origem is not None,"Informe origem")
        require(args.tipo not in ("oracle","sqlserver","api") or args.conexao is not None,"Informe configuração de conexão")
        initial=read_json(args.perfil)
        registry=Registry(args.raiz,initial["company_id"])
        while True:
            # Re-read the profile each cycle; an administrator owns the date
            # cut. Never silently advance the date of an old ERP snapshot.
            profile=read_json(args.perfil)
            config=read_json(args.conexao) if args.conexao else None
            entries,local=local_inputs(args.cadastros,registry.company)
            result=registry.sync(profile,make_extractor(args.tipo,profile,args.origem,config),entries,local,not args.somente_materiais)
            show(result)
            if not args.intervalo:
                if result["status"]=="failed":
                    raise SystemExit(2)
                break
            time.sleep(args.intervalo)
    except KeyboardInterrupt:
        print("Sincronização encerrada.")
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError,sqlite3.Error) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
