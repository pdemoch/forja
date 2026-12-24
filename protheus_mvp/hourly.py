"""Finite-capacity sequencing within explicit local wall-clock windows.

Integer minutes, non-preemptive operations, no implicit working hours.
An entire route is accepted or rejected atomically. Not a global optimizer.
"""
import re
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal,ROUND_CEILING
from normalizer import qty,require,text
from routing import validate_route
from route_sources import operations,resources

ZERO=Decimal(0)
ONE=timedelta(days=1)

def minute(value,end=False):
    require(isinstance(value,str) and re.fullmatch(r"[0-9]{2}:[0-9]{2}",value) is not None,"Horário inválido; use HH:MM")
    h,m=map(int,value.split(":"))
    require((0<=h<24 and 0<=m<60) or (end and h==24 and m==0),"Horário fora do dia")
    return h*60+m

def clock(n):
    return f"{n//60:02d}:{n%60:02d}"

def prepare(rows,daily,routes,first,last):
    """Validate dated shift records; explicit empty intervals mean closed.

    If a daily ceiling exists, detailed windows cannot exceed it. An absent
    daily ceiling may be supplied by an explicit dated shift record.
    """
    require(isinstance(rows,list),"Informe uma lista de calendários por recurso e dia")
    allowed=set(resources(routes))|{r for r,_ in daily}
    windows={}
    effective={}
    for row in rows:
        require(isinstance(row,dict) and set(row)=={"resource","date","intervals"},"Registro de turno inválido")
        resource=text(row["resource"],"Recurso")
        require(resource in allowed,"Recurso de turno não cadastrado: "+resource)
        day=date.fromisoformat(row["date"]).isoformat()
        require(day==row["date"] and first<=day<=last,"Data de turno fora do horizonte")
        key=(resource,day)
        require(key not in windows,"Turnos duplicados: "+resource+"/"+day)
        require(isinstance(row["intervals"],list),"Intervalos inválidos")
        raw=[]
        for interval in row["intervals"]:
            require(isinstance(interval,dict) and set(interval)=={"start","end"},"Intervalo inválido")
            a,b=minute(interval["start"]),minute(interval["end"],True)
            require(a<b,"Fim deve ser posterior ao início; divida turnos à meia-noite")
            raw.append((a,b))
        merged=[]
        for a,b in sorted(raw):
            require(not merged or a>=merged[-1][1],"Intervalos sobrepostos: "+resource+"/"+day)
            if merged and a==merged[-1][1]:
                merged[-1]=(merged[-1][0],b)
            else:
                merged.append((a,b))
        total=Decimal(sum(b-a for a,b in merged))
        require(key not in daily or total<=qty(daily[key],"Capacidade diária"),"Turnos excedem a capacidade diária: "+resource+"/"+day)
        windows[key]=merged
        effective[key]=total
    return windows,effective

def duration(alternative,quantity):
    required=qty(alternative["setup_minutes"],"Preparação")+qty(alternative["minutes_per_unit"],"Tempo unitário",Decimal("0.000000001"))*qty(quantity,"Quantidade",Decimal("0.000000001"))
    return int(required.to_integral_value(rounding=ROUND_CEILING))

def first_gap(windows,booked,earliest,length):
    """Find first contiguous interval; no splitting across breaks."""
    for a,b in windows:
        cursor=max(a,earliest)
        if cursor+length>b:
            continue
        for x,y in sorted(booked):
            if y<=cursor:
                continue
            if x>=b or cursor+length<=x:
                break
            cursor=max(cursor,y)
            if cursor+length>b:
                break
        if cursor+length<=b:
            return cursor,cursor+length
    return None

def allocate(route,quantity,start,finish,windows,booked):
    """First operation starts on target start day, finish date is exclusive.

    Later operations may share that day or use later days. Earliest feasible
    start wins; resource preference breaks ties. No mutation of booked.
    """
    ops=validate_route({"operations":operations(route)})
    start_day=date.fromisoformat(start)
    end=date.fromisoformat(finish)
    cursor_day,cursor_minute=start_day,0
    tentative=defaultdict(list)
    assignments=[]
    for i,op in enumerate(ops):
        d=cursor_day
        choice=None
        while d<end and (i>0 or d==start_day):
            options=[]
            iso=d.isoformat()
            earliest=cursor_minute if d==cursor_day else 0
            for priority,a in enumerate(op["alternatives"]):
                key=(a["resource"],iso)
                length=duration(a,quantity)
                slot=first_gap(windows.get(key,[]),list(booked.get(key,[]))+tentative[key],earliest,length)
                if slot is not None:
                    options.append((slot[0],priority,slot[1],key))
            if options:
                choice=min(options)
                break
            d+=ONE
        if choice is None:
            return [],[{"type":"hourly_window_unavailable","operation":op["id"]}]
        a,_,b,key=choice
        tentative[key].append((a,b))
        assignments.append({"operation":op["id"],"resource":key[0],"date":key[1],"start_time":clock(a),"end_time":clock(b),"minutes":Decimal(b-a)})
        cursor_day,cursor_minute=d,b
        if b==1440:
            cursor_day,cursor_minute=d+ONE,0
    return assignments,[]

def reserve(assignments,booked,used):
    for op in assignments:
        key=(op["resource"],op["date"])
        booked[key].append((minute(op["start_time"]),minute(op["end_time"],True)))
        used[key]+=op["minutes"]
