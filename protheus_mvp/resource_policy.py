"""Opt-in daily maintenance and sequence-dependent incremental setup.

Daily mode only. Opening state is explicitly reset per day; no machine-state
carryover or optimization of sequence. Never subtract an outage twice.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from normalizer import require,qty,text
from route_sources import resources

ZERO=Decimal(0)

def parse(profile,data,first,last):
    raw=profile.get("resource_policy")
    if raw is None:
        return
    require(isinstance(raw,dict) and set(raw)=={"source","maintenance","sequence_setup"},"Política de recursos incompleta")
    require(isinstance(raw["maintenance"],list) and isinstance(raw["sequence_setup"],dict),"Política de recursos inválida")
    seen=set()
    outages=[]
    for x in raw["maintenance"]:
        require(isinstance(x,dict) and set(x)=={"id","resource","date","minutes","kind","source"},"Manutenção incompleta")
        ref=text(x["id"],"Identificador de parada")
        require(ref not in seen,"Parada duplicada")
        seen.add(ref)
        when=date.fromisoformat(x["date"]).isoformat()
        require(when==x["date"] and first<=when<=last,"Parada fora do horizonte")
        m=qty(x["minutes"],"Minutos indisponíveis")
        require(ZERO<m<=1440 and m==m.to_integral_value(),"Duração de parada inválida")
        require(x["kind"] in ("preventive","corrective","other"),"Tipo de parada inválido")
        outages.append({"id":ref,"resource":text(x["resource"],"Recurso"),"date":when,"minutes":m,"kind":x["kind"],"source":text(x["source"],"Fonte parada")})
    setup={}
    for res,x in raw["sequence_setup"].items():
        require(isinstance(x,dict) and set(x)=={"opening_group","groups_by_sku","transitions","source"},"Matriz de setup incompleta")
        require(isinstance(x["groups_by_sku"],dict) and bool(x["groups_by_sku"]) and isinstance(x["transitions"],list),"Grupos/setup inválidos")
        groups={sku:text(g,"Família de setup") for sku,g in x["groups_by_sku"].items()}
        require(set(groups)<=set(data["products"]),"SKU desconhecido na matriz")
        opening=text(x["opening_group"],"Estado inicial diário")
        states=set(groups.values())|{opening}
        transitions={}
        for a in x["transitions"]:
            require(isinstance(a,dict) and set(a)=={"from","to","minutes"},"Transição incompleta")
            old,new=a["from"],a["to"]
            require(old in states and new in set(groups.values()) and (old,new) not in transitions,"Transição inválida ou duplicada")
            m=qty(a["minutes"],"Setup adicional")
            require(m<=1440,"Setup adicional inválido")
            transitions[old,new]=m
        require(set(transitions)=={(a,b) for a in states for b in set(groups.values())},"Matriz deve cobrir todas as transições")
        setup[text(res,"Recurso")]={"opening_group":opening,"groups_by_sku":groups,
            "transitions":[{"from":a,"to":b,"minutes":v} for (a,b),v in sorted(transitions.items())],"source":text(x["source"],"Fonte setup")}
    data["resource_policy"]={"source":text(raw["source"],"Fonte política"),"maintenance":outages,"sequence_setup":setup}

def prepare(data,routes,calendar,shift_windows):
    policy=data.get("resource_policy")
    if policy is None:
        return dict(calendar),{},{}
    require(shift_windows is None,"Política diária de recursos não pode ser combinada com turnos intradiários")
    allowed=set(resources(routes))|{r for r,_ in calendar}
    unavailable=defaultdict(lambda:ZERO)
    for x in policy["maintenance"]:
        key=x["resource"],x["date"]
        require(x["resource"] in allowed and key in calendar,"Parada sem calendário correspondente")
        unavailable[key]+=x["minutes"]
    effective=dict(calendar)
    for key,v in unavailable.items():
        require(v<=effective[key],"Paradas excedem capacidade bruta: "+str(key))
        effective[key]-=v
    setup={}
    for res,x in policy["sequence_setup"].items():
        require(res in allowed,"Recurso de setup desconhecido")
        simple={sku for sku,route in routes.items() if "operations" not in route and route["resource"]==res}
        require(all("operations" not in route or res not in resources({sku:route}) for sku,route in routes.items()),"Setup sequencial exige roteiro simples no recurso")
        require(set(x["groups_by_sku"])==simple,"Matriz deve cobrir todos os SKUs roteados no recurso")
        setup[res]={**x,"matrix":{(a["from"],a["to"]):a["minutes"] for a in x["transitions"]}}
    return effective,dict(unavailable),setup

def transition(setup,last_group,resource,when,sku):
    p=setup.get(resource)
    if p is None:
        return ZERO,None
    old=last_group.get((resource,when),p["opening_group"])
    new=p["groups_by_sku"][sku]
    return p["matrix"][old,new],{"from":old,"to":new,"additional_minutes":p["matrix"][old,new],"source":p["source"]}
