"""Cadastros locais: nunca escreve no ERP nem no banco de origem."""
import copy
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from normalizer import require, qty
import local_routing

ZERO=Decimal(0)

class Store:
    def __init__(self,path):
        self.path=Path(path)
        with closing(sqlite3.connect(self.path)) as db,db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS complement (
                company TEXT NOT NULL, kind TEXT NOT NULL, item TEXT NOT NULL,
                day TEXT NOT NULL, value TEXT NOT NULL, reason TEXT NOT NULL,
                updated_at TEXT NOT NULL, PRIMARY KEY(company,kind,item,day));
            CREATE TABLE IF NOT EXISTS complement_audit (
                id INTEGER PRIMARY KEY, company TEXT NOT NULL, kind TEXT NOT NULL,
                item TEXT NOT NULL, day TEXT NOT NULL, old_value TEXT, new_value TEXT,
                reason TEXT NOT NULL, updated_at TEXT NOT NULL);
            """)

            local_routing.init(db)

    def read_routing(self,company):
        with closing(sqlite3.connect(self.path)) as db:
            return local_routing.read(db,company)

    def save_routing(self,company,change):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            local_routing.save(db,company,change)

    def routing_audit(self,company):
        with closing(sqlite3.connect(self.path)) as db:
            return list(db.execute("SELECT kind,item,old_payload,new_payload,reason,updated_at FROM local_routing_audit WHERE company=? ORDER BY id DESC LIMIT 100",(company,)))

    def read(self,company):
        with closing(sqlite3.connect(self.path)) as db:
            return [{"kind":k,"item":i,"day":d,"value":Decimal(v),"reason":r,"updated_at":t}
                    for k,i,d,v,r,t in db.execute("SELECT kind,item,day,value,reason,updated_at FROM complement WHERE company=? ORDER BY kind,item,day",(company,))]

    def audit(self,company):
        with closing(sqlite3.connect(self.path)) as db:
            return list(db.execute("SELECT kind,item,day,old_value,new_value,reason,updated_at FROM complement_audit WHERE company=? ORDER BY id DESC LIMIT 100",(company,)))

    def save(self,company,changes):
        stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute("BEGIN IMMEDIATE")
            for r in changes:
                key=(company,r["kind"],r["item"],r["day"])
                old=db.execute("SELECT value FROM complement WHERE company=? AND kind=? AND item=? AND day=?",key).fetchone()
                val=None if r["value"] is None else str(r["value"])
                if val is None:
                    db.execute("DELETE FROM complement WHERE company=? AND kind=? AND item=? AND day=?",key)
                else:
                    db.execute("INSERT INTO complement VALUES (?,?,?,?,?,?,?) ON CONFLICT(company,kind,item,day) DO UPDATE SET value=excluded.value,reason=excluded.reason,updated_at=excluded.updated_at",key+(val,r["reason"],stamp))
                db.execute("INSERT INTO complement_audit(company,kind,item,day,old_value,new_value,reason,updated_at) VALUES (?,?,?,?,?,?,?,?)",key+(old[0] if old else None,val,r["reason"],stamp))

def changes_from_form(data,kind,item,start,end,value,reason,operation):
    require(kind in ("calendar","forecast") and operation in ("save","restore"),"Cadastro ou ação inválida.")
    require(isinstance(reason,str) and 1<=len(reason.strip())<=300,"Informe o motivo (até 300 caracteres).")
    snap=data["snapshot"]
    if kind=="calendar":
        require(item in data["resources"],"Máquina não cadastrada.")
    else:
        p=snap["data"]["products"].get(item,{})
        require(p.get("kind")=="finished" and p.get("planning_enabled"),"Escolha um produto acabado que participa do planejamento.")
    a,b=date.fromisoformat(start),date.fromisoformat(end or start)
    require(snap["snapshot_date"]<=a.isoformat()<=b.isoformat()<=snap["horizon_end"],"Escolha datas dentro do horizonte.")
    require(kind=="calendar" or a==b,"Previsão deve ser cadastrada por dia.")
    amount=None if operation=="restore" else qty(value.replace(",","."),"Quantidade")
    if amount is not None:
        require(amount<=(1440 if kind=="calendar" else Decimal("1000000000")),"Valor acima do limite.")
        require(kind!="calendar" or amount==amount.to_integral_value(),"Informe minutos inteiros.")
    return [{"kind":kind,"item":item,"day":(a+timedelta(days=i)).isoformat(),"value":amount,"reason":reason.strip()} for i in range((b-a).days+1)]

def merge(current,changes):
    result={(r["kind"],r["item"],r["day"]):dict(r) for r in current}
    for r in changes:
        key=(r["kind"],r["item"],r["day"])
        if r["value"] is None:
            result.pop(key,None)
        else:
            result[key]=dict(r)
    return [result[k] for k in sorted(result)]

def apply(snapshot,calendar,entries,resources):
    s=copy.deepcopy(snapshot)
    effective=dict(calendar)
    original=defaultdict(lambda:ZERO)
    for r in s["data"]["forecast"]:
        original[r["sku"],r["due"]]+=r["quantity"]
    forecast=dict(original)
    active=[]
    for r in entries:
        kind,item,d=r["kind"],r["item"],r["day"]
        if not s["snapshot_date"]<=d<=s["horizon_end"]:
            continue
        require(kind in ("calendar","forecast"),"Cadastro complementar inválido.")
        value=qty(r["value"],"Cadastro complementar")
        if kind=="calendar":
            require(item in resources and value<=1440 and value==value.to_integral_value(),"Calendário complementar inválido.")
            effective[item,d]=value
        else:
            p=s["data"]["products"].get(item,{})
            require(p.get("kind")=="finished" and p.get("planning_enabled"),"Previsão complementar inválida.")
            forecast[item,d]=value
        active.append(r)
    if any(r["kind"]=="forecast" for r in active):
        s["data"]["forecast"]=[{"sku":k[0],"due":k[1],"quantity":v} for k,v in sorted(forecast.items())]
        demand=defaultdict(lambda:{"orders":ZERO,"forecast":ZERO})
        for name,rows in (("orders",s["data"]["sales"]),("forecast",s["data"]["forecast"])):
            for r in rows:
                demand[r["sku"],r["due"]][name]+=r["quantity"]
        mto=s["planning_strategy"]=="MTO"
        s["data"]["demand"]=[{"sku":k[0],"due":k[1],**v,"quantity":v["orders"] if mto else max(v.values())}
                              for k,v in sorted(demand.items()) if not mto or v["orders"]>0]
    return s,effective,dict(original),forecast,active
