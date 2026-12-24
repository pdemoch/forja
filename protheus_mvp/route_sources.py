"""Read-only mapped routing adapter for a single, preselected route per SKU.

Ordered mode requires explicit sequence and preference columns. These are
logical adapter fields, NOT assertions about the native Protheus dictionary.
The adapter must resolve route version, validity and authorization upstream.
"""
from collections import defaultdict
from decimal import Decimal
from normalizer import qty,require,text
from routing import validate_route

BASE_FIELDS=("G2_PRODUTO","G2_OPERAC","G2_RECURSO","MVP_MIN_PER_UNIT","MVP_SETUP_MIN")
ORDER_FIELDS=("MVP_SEQUENCE","MVP_PRIORITY")

def routing_mode(profile):
    mode=profile.get("routing_policy",{"mode":"single_operation"})
    require(isinstance(mode,dict) and set(mode)=={"mode"} and mode["mode"] in ("single_operation","ordered_operations"),"Política de roteiro inválida")
    return mode["mode"]

def routing_fields(profile):
    return BASE_FIELDS+ORDER_FIELDS if routing_mode(profile)=="ordered_operations" else BASE_FIELDS

def positive_integer(value,label):
    number=qty(value,label,Decimal(1))
    require(number==number.to_integral_value() and number<=1000000,label+": inteiro positivo esperado")
    return int(number)

def from_rows(rows,products,mode):
    """Normalize already selected and authorized rows; preserve simple mode."""
    require(mode in ("single_operation","ordered_operations"),"Modo de roteiro inválido")
    simple={}
    grouped=defaultdict(dict)
    for r in rows:
        sku=text(r["G2_PRODUTO"],"Produto do roteiro")
        require(sku in products,"Roteiro sem produto cadastrado: "+sku)
        op=text(r["G2_OPERAC"],"Operação")
        resource=text(r["G2_RECURSO"],"Recurso")
        alt={"resource":resource,"minutes_per_unit":qty(r["MVP_MIN_PER_UNIT"],"Minutos por unidade",Decimal("0.000000001")),
             "setup_minutes":qty(r["MVP_SETUP_MIN"],"Preparação")}
        if mode=="single_operation":
            require(sku not in simple,"Mais de uma linha de roteiro sem política explícita: "+sku)
            simple[sku]={"operation":op,**alt}
            continue
        seq=positive_integer(r["MVP_SEQUENCE"],"Sequência")
        priority=positive_integer(r["MVP_PRIORITY"],"Preferência")
        operation=grouped[sku].setdefault(seq,{"id":op,"alternatives":{}})
        require(operation["id"]==op,"Operações diferentes na mesma sequência: "+sku)
        require(priority not in operation["alternatives"],"Preferência repetida: "+sku+"/"+op)
        operation["alternatives"][priority]=alt
    if mode=="single_operation":
        return simple
    result={}
    for sku,ops in sorted(grouped.items()):
        route={"operations":[{"id":op["id"],"alternatives":[a for _,a in sorted(op["alternatives"].items())]}
                              for _,op in sorted(ops.items())]}
        validate_route(route)
        result[sku]=route
    return result

def operations(route):
    if "operations" in route:
        return route["operations"]
    return [{"id":route["operation"],"alternatives":[{k:route[k] for k in ("resource","minutes_per_unit","setup_minutes")}]}]

def resources(routes):
    return sorted({a["resource"] for route in routes.values() for op in operations(route) for a in op["alternatives"]})

def describe(routes):
    for sku,route in sorted(routes.items()):
        for i,op in enumerate(operations(route),1):
            for priority,a in enumerate(op["alternatives"],1):
                yield sku,i,op["id"],priority,a["resource"],a["minutes_per_unit"],a["setup_minutes"]
