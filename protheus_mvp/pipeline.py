"""Independent calculation stages and read-only source checks.

Only synthetic SQLite sources are supported here. A successful structural
check is not proof of semantics, operational completeness or real ERP access.
"""
import sqlite3
from contextlib import closing
from pathlib import Path

from normalizer import REQUIRED, Reader, ConfigurationError, normalize, require
from constraints import read_routes, read_calendar
from datetime import date,timedelta
from local_routing import empty as empty_routing, resolve as resolve_routing
from route_sources import routing_fields, resources as route_resources
from supply_scenarios import evaluate_materials, evaluate_capacity
from complements import apply
from history import reconcile
from order_review import lifecycle, review

EXPECTED=(ConfigurationError,ValueError,KeyError,TypeError,sqlite3.Error,OSError)
STAGE_NAMES={
    "source":"Preparação da base",
    "normalization":"Dados de planejamento",
    "materials":"Necessidades de materiais",
    "capacity":"Verificação de capacidade",
    "history":"Histórico de compras e produção",
    "orders":"Revisão da carteira de ordens",
}

def requirements(profile):
    roles=profile["roles"]
    result={k:set(v) for k,v in REQUIRED.items()}
    result["SB1"].add(roles["planning_eligibility"]["field"])
    source=roles["product_parameters_source"]
    result[source].update(roles["parameters"].values())
    if source!="SBZ":
        result.pop("SBZ",None)
    result["SC7"].add("C7_EMISSAO")
    result.update({
        "SG2":set(routing_fields(profile)),
        "MVP_CALENDAR":{"DAY","RESOURCE","AVAILABLE_MIN"},
        "SA2":{"A2_COD","A2_LOJA","A2_NOME"},
        "SA5":{"A5_PRODUTO","A5_FORNECE","A5_LOJA","MVP_LEAD_DAYS"},
        "SD1":{"D1_DOC","D1_ITEM","D1_COD","D1_LOCAL","D1_QUANT","D1_DTDIGIT","D1_PEDIDO","D1_ITEMPC"},
        "SD3":{"D3_DOC","D3_COD","D3_LOCAL","D3_QUANT","D3_EMISSAO","D3_TM","D3_OP"},
    })
    if profile.get("lot_control") is not None:
        from lot_inventory import FIELDS
        result["SB8"]=set(FIELDS)
    if profile.get("purchase_cycle_history"):
        from procurement import HISTORY_SC1,HISTORY_SC7
        result["SC1"].update(HISTORY_SC1)
        result["SC7"].update(HISTORY_SC7)
    from fiscal_sources import requirements as fiscal_requirements
    result.update(fiscal_requirements(profile))
    from unit_conversion import Converter,extra_fields
    conversion=Converter(profile)
    require(set(conversion.tables)<=set(result),"Fonte de conversão não habilitada no pipeline")
    for alias,fields in extra_fields(profile).items():
        result[alias].update(fields)
    return result

def inspect_sources(profile,database):
    """Report each expected table independently; never create a missing DB."""
    path=Path(database).resolve()
    require(path.is_file(),"Banco de origem não encontrado.")
    rows=[]
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader=Reader(db,profile)
        for alias,fields in sorted(requirements(profile).items()):
            source=profile.get("tables",{}).get(alias,{}).get("source","Sem mapeamento")
            try:
                data=reader.rows(alias,tuple(sorted(fields)))
                audit=reader.audit[alias]
                rows.append({"alias":alias,"source":source,"status":"readable","active":len(data),"deleted":audit["deleted"],"detail":"Leitura concluída; conteúdo e regras ainda precisam de validação."})
            except EXPECTED as exc:
                rows.append({"alias":alias,"source":source,"status":"blocked","active":None,"deleted":None,"detail":str(exc)})
    return rows

def unavailable(company,detail,profile=None):
    return {"company":company,"profile":profile,"snapshot":None,"analysis":None,"history":None,"orders":None,
            "resources":[],"routes":{},"base_routes":{},"base_resources":[],"route_origins":{},"local_routing":empty_routing(),"local_routing_valid":False,"calendar":{},"base_calendar":{},"base_forecast":{},"forecast":{},"complements":[],
            "sources":[],"stages":{k:{"status":"blocked" if k=="source" else "not_run","detail":detail if k=="source" else "Depende da base de origem."} for k in STAGE_NAMES}}

def run_pipeline(profile,database,entries=(),local=None):
    company=profile.get("company_id","desconhecida")
    out=unavailable(company,"",profile)
    stages=out["stages"]
    def stage(key,fn):
        try:
            value=fn()
            stages[key]={"status":"calculated","detail":"Etapa concluída na cópia de trabalho; regras da instalação precisam ser homologadas."}
            return value
        except EXPECTED as exc:
            stages[key]={"status":"blocked","detail":str(exc)}
            return None
    def skipped(key,detail):
        stages[key]={"status":"not_run","detail":detail}

    sources=stage("source",lambda:inspect_sources(profile,database))
    if sources is not None:
        out["sources"]=sources
        if any(r["status"]=="blocked" for r in sources):
            stages["source"]={"status":"partial","detail":"Há tabelas ou campos com falha de leitura. Veja a lista; os módulos independentes serão avaliados."}
    snap=stage("normalization",lambda:normalize(profile,database))
    if snap is None:
        for k in ("materials","capacity","history","orders"):
            skipped(k,"A normalização obrigatória falhou.")
        return out
    out["snapshot"]=snap
    if profile.get("fiscal_extract") is not None:
        # Fiscal reconciliation is independent: preserve the operational plan
        # on missing/invalid fiscal data, but block document-based economics.
        try:
            from fiscal_sources import read as read_fiscal
            raw,report,audit=read_fiscal(profile,database,snap)
            snap["data"]["mapped_fiscal_extract"]=raw
            snap["data"]["mapped_fiscal_status"]="reconciled"
            out["fiscal_extract"]={"status":"reconciled","orders":len(report["orders"]),"invoices":report["invoices"],"titles":report["title_count"],"sources":audit}
        except EXPECTED as exc:
            snap["data"]["mapped_fiscal_status"]="blocked"
            out["fiscal_extract"]={"status":"blocked","detail":str(exc)}
    local=empty_routing() if local is None else local
    out["local_routing"]=local
    # Forecast and resource data are separate. A calendar failure must not
    # prevent a valid forecast from reaching MRP.
    entries=list(entries)
    bad=[r for r in entries if r.get("kind") not in ("forecast","calendar")]
    def materials():
        require(not bad,"Cadastro complementar desconhecido.")
        s,_,base_f,forecast,active=apply(snap,{},[r for r in entries if r["kind"]=="forecast"],[])
        result=evaluate_materials(s,profile["planning_schedule"]["day_basis"])
        return s,base_f,forecast,active,result
    material=stage("materials",materials)
    if material is not None:
        s,base_f,forecast,active,result=material
        out.update(snapshot=s,base_forecast=base_f,forecast=forecast,complements=active,analysis=result)
    # History can be analyzed even if MRP or capacity is blocked, provided
    # the mandatory normalized snapshot exists.
    out["history"]=stage("history",lambda:reconcile(profile,database,snap))

    def capacity():
        errors={}
        try:
            base_routes=read_routes(profile,database,snap)
        except EXPECTED as exc:
            base_routes={}
            errors["routes"]=str(exc)
        try:
            base_calendar=read_calendar(profile,database)
        except EXPECTED as exc:
            base_calendar={}
            errors["calendar"]=str(exc)
        base_resources=sorted(set(route_resources(base_routes))|{r for r,_ in base_calendar})
        out.update(base_routes=base_routes,base_resources=base_resources,base_calendar=base_calendar)
        routes,origins,resources=resolve_routing(snap["data"]["products"],base_routes,base_resources,local)
        out.update(routes=routes,route_origins=origins,resources=resources,local_routing_valid=True)
        _,calendar,_,_,active=apply(out["snapshot"],base_calendar,[r for r in entries if r["kind"]=="calendar"],resources)
        out["calendar"]=calendar
        out["complements"]+=active
        if "routes" in errors:
            needed={k for k,p in snap["data"]["products"].items() if p["kind"] in ("finished","intermediate") and p["planning_enabled"]}
            missing=sorted(needed-set(routes))
            require(not missing,"Fonte de roteiro indisponível: "+errors["routes"]+"; cadastre os roteiros faltantes: "+", ".join(missing))
        if "calendar" in errors:
            first=date.fromisoformat(snap["snapshot_date"])
            last=date.fromisoformat(snap["horizon_end"])
            days=[(first+timedelta(days=i)).isoformat() for i in range((last-first).days+1)]
            missing=[(r,d) for r in route_resources(routes) for d in days if (r,d) not in calendar]
            require(not missing,"Fonte de calendário indisponível: "+errors["calendar"]+"; faltam "+str(len(missing))+" dias/recurso.")
        if errors:
            # Keep source diagnosis visible, even if local data covers the gap.
            out["capacity_source_notes"]=errors
        if material is None:
            return None
        return evaluate_capacity(out["snapshot"],out["analysis"],routes,calendar)
    screens=stage("capacity",capacity)
    if screens is not None:
        out["analysis"]["screens"]=screens
    elif material is None and stages["capacity"]["status"]=="calculated":
        skipped("capacity","Cadastros lidos, mas não há MRP válido para verificar.")
    if material is not None:
        out["orders"]=stage("orders",lambda:review(out["snapshot"],out["analysis"]["original_plan"],lifecycle(profile,database),screens["confirmed_only"] if screens is not None else None))
        if out["orders"] is not None and screens is None:
            stages["orders"]={"status":"partial","detail":"Alternativas de estoque avaliadas sem verificação de capacidade."}
    else:
        skipped("orders","Depende do cálculo de materiais.")
    return out

def complete(data):
    return all(data["stages"][k]["status"]=="calculated" for k in STAGE_NAMES)
