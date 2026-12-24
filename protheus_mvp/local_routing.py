"""Explicit complementary resources and complete routes, stored only in FORJA."""
import copy
import json
import csv
import io
from decimal import Decimal
from datetime import datetime,timezone
from normalizer import require,text,qty
from route_sources import from_rows,resources,positive_integer

def empty():
    return {"resources":{},"routes":{}}

def code(value,label):
    value=text(value,label)
    require(len(value)<=60 and not any(c in value for c in "\r\n;"),label+": código inválido")
    return value

def reason_text(value):
    value=text(value,"Motivo")
    require(len(value)<=300,"Motivo acima de 300 caracteres")
    return value

def parse_lines(value):
    require(isinstance(value,str) and len(value)<=12000,"Roteiro muito longo")
    lines=[]
    for row in csv.reader(io.StringIO(value),delimiter=";",strict=True):
        if not row or all(not x.strip() for x in row):
            continue
        require(len(row)==6,"Informe seis valores por linha: sequência;operação;preferência;recurso;minutos por unidade;preparação")
        seq,op,priority,res,unit,setup=row
        lines.append({"sequence":positive_integer(seq.strip(),"Sequência"),"operation":code(op,"Operação"),
                      "priority":positive_integer(priority.strip(),"Preferência"),"resource":code(res,"Recurso"),
                      "minutes_per_unit":str(qty(unit.strip().replace(",","."),"Minutos por unidade",Decimal("0.000000001"))),
                      "setup_minutes":str(qty(setup.strip().replace(",","."),"Preparação"))})
    require(0<len(lines)<=100,"Informe de 1 a 100 linhas de roteiro")
    return lines

def serialize_lines(rows):
    return "\n".join(";".join(str(r[k]) for k in ("sequence","operation","priority","resource","minutes_per_unit","setup_minutes")) for r in rows)

def resolve(products,base_routes,base_resources,state):
    """Each local route replaces the entire selected route for one product."""
    require(isinstance(state,dict) and set(state)=={"resources","routes"},"Cadastro de roteiro inválido")
    allowed=set(base_resources)|set(resources(base_routes))
    for k,name in state["resources"].items():
        require(code(k,"Recurso")==k and len(text(name,"Nome do recurso"))<=120,"Recurso local inválido")
        allowed.add(k)
    routes=copy.deepcopy(base_routes)
    origins={k:"SG2 · base fictícia" for k in routes}
    for sku,rows in state["routes"].items():
        p=products.get(sku,{})
        require(p.get("kind") in ("finished","intermediate") and p.get("planning_enabled"),"Produto não fabricado ou fora do planejamento: "+sku)
        require(isinstance(rows,list) and 0<len(rows)<=100,"Roteiro local vazio ou inválido")
        mapped=[]
        for r in rows:
            require(r["resource"] in allowed,"Recurso não cadastrado: "+r["resource"])
            mapped.append({"G2_PRODUTO":sku,"G2_OPERAC":r["operation"],"G2_RECURSO":r["resource"],
                           "MVP_SEQUENCE":r["sequence"],"MVP_PRIORITY":r["priority"],
                           "MVP_MIN_PER_UNIT":r["minutes_per_unit"],"MVP_SETUP_MIN":r["setup_minutes"]})
        routes.update(from_rows(mapped,products,"ordered_operations"))
        origins[sku]="Cadastro FORJA"
    return routes,origins,sorted(allowed)

def candidate(data,current,kind,item,value,action,reason):
    require(kind in ("resource","route"),"Tipo de cadastro inválido")
    require(action in ("save","restore"),"Ação inválida")
    reason=reason_text(reason)
    item=code(item,"Código")
    state=copy.deepcopy(current)
    group="resources" if kind=="resource" else "routes"
    if action=="restore":
        require(kind=="route","Exclusão de recurso ainda não suportada")
        state[group].pop(item,None)
    elif kind=="resource":
        name=text(value,"Nome do recurso")
        require(len(name)<=120,"Nome acima de 120 caracteres")
        state[group][item]=name
    else:
        try:
            state[group][item]=parse_lines(value)
        except csv.Error as exc:
            raise ValueError("Formato de roteiro inválido: "+str(exc)) from None
    resolve(data["snapshot"]["data"]["products"],data["base_routes"],data["base_resources"],state)
    return state,{"kind":kind,"item":item,"value":state[group].get(item),"reason":reason}

def init(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS local_routing (
        company TEXT NOT NULL, kind TEXT NOT NULL, item TEXT NOT NULL,
        payload TEXT NOT NULL, reason TEXT NOT NULL, updated_at TEXT NOT NULL,
        PRIMARY KEY(company,kind,item));
    CREATE TABLE IF NOT EXISTS local_routing_audit (
        id INTEGER PRIMARY KEY, company TEXT NOT NULL, kind TEXT NOT NULL,
        item TEXT NOT NULL, old_payload TEXT,new_payload TEXT,
        reason TEXT NOT NULL, updated_at TEXT NOT NULL);
    """)

def read(db,company):
    result=empty()
    for kind,item,payload in db.execute("SELECT kind,item,payload FROM local_routing WHERE company=? ORDER BY kind,item",(company,)):
        require(kind in ("resource","route"),"Tipo de cadastro armazenado inválido")
        result["resources" if kind=="resource" else "routes"][item]=json.loads(payload)
    return result

def save(db,company,change):
    key=(company,change["kind"],change["item"])
    old=db.execute("SELECT payload FROM local_routing WHERE company=? AND kind=? AND item=?",key).fetchone()
    payload=None if change["value"] is None else json.dumps(change["value"],ensure_ascii=False,sort_keys=True)
    stamp=datetime.now(timezone.utc).isoformat(timespec="seconds")
    if payload is None:
        db.execute("DELETE FROM local_routing WHERE company=? AND kind=? AND item=?",key)
    else:
        db.execute("INSERT INTO local_routing VALUES (?,?,?,?,?,?) ON CONFLICT(company,kind,item) DO UPDATE SET payload=excluded.payload,reason=excluded.reason,updated_at=excluded.updated_at",key+(payload,change["reason"],stamp))
    db.execute("INSERT INTO local_routing_audit(company,kind,item,old_payload,new_payload,reason,updated_at) VALUES (?,?,?,?,?,?,?)",key+(old[0] if old else None,payload,change["reason"],stamp))
