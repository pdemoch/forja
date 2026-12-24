"""Canonical routing and conservative daily finite-capacity allocation.

Source-neutral: ERP adapters and FORJA inputs must normalize to this contract.
Operations are sequential, on distinct days; no shift-level assumptions.
"""
from datetime import date,timedelta
from decimal import Decimal
from collections import defaultdict
from normalizer import require,qty,text

ZERO=Decimal(0)

def validate_route(route):
    ops=route["operations"]
    require(isinstance(ops,list) and bool(ops),"Roteiro sem operações")
    seen=set()
    for op in ops:
        code=text(op["id"],"Operação")
        require(code not in seen,"Operação duplicada: "+code)
        seen.add(code)
        alternatives=op["alternatives"]
        require(isinstance(alternatives,list) and bool(alternatives),"Operação sem recurso: "+code)
        resources=set()
        for a in alternatives:
            r=text(a["resource"],"Recurso")
            require(r not in resources,"Recurso duplicado na operação: "+r)
            resources.add(r)
            qty(a["minutes_per_unit"],"Minutos por unidade",Decimal("0.000000001"))
            qty(a["setup_minutes"],"Preparação")
    return ops

def allocate(route,quantity,start,finish,calendar,used):
    """Find a complete sequence within [start,finish); no mutation on failure.

    At most one operation per order/day. First operation must start on the
    planned start day. Later operations may use later days. Alternatives are
    explicitly authorized, in preference order. Choose earliest day then
    preferred resource. Reserve all operations atomically, or none.
    """
    ops=validate_route(route)
    amount=qty(quantity,"Quantidade OP",Decimal("0.000000001"))
    cursor=date.fromisoformat(start)
    end=date.fromisoformat(finish)
    tentative=defaultdict(lambda:ZERO)
    assignments=[]
    for i,op in enumerate(ops):
        selected=None
        d=cursor
        missing=False
        while d<end and (i>0 or d==cursor):
            for a in op["alternatives"]:
                key=(a["resource"],d.isoformat())
                if key not in calendar:
                    missing=True
                    continue
                minutes=qty(a["setup_minutes"],"Preparação")+amount*qty(a["minutes_per_unit"],"Minutos por unidade")
                if minutes<=qty(calendar[key],"Capacidade")-used.get(key,ZERO)-tentative[key]:
                    selected=(key,minutes)
                    break
            if selected:
                break
            d+=timedelta(days=1)
        if selected is None:
            return [],[{"type":"routing_window_unavailable","operation":op["id"],"missing_calendar_seen":missing}]
        key,minutes=selected
        tentative[key]+=minutes
        assignments.append({"operation":op["id"],"resource":key[0],"date":key[1],"minutes":minutes})
        cursor=d+timedelta(days=1)
    return assignments,[]

def preferred_targets(route,quantity,start,finish):
    """Illustrative preferred load, not a schedule; may exceed availability."""
    ops=validate_route(route)
    d=date.fromisoformat(start)
    end=date.fromisoformat(finish)
    result=[]
    for op in ops:
        if d>=end:
            break
        a=op["alternatives"][0]
        result.append((a["resource"],d.isoformat(),qty(a["setup_minutes"],"Preparação")+qty(quantity,"Quantidade")*qty(a["minutes_per_unit"],"Tempo")))
        d+=timedelta(days=1)
    return result
