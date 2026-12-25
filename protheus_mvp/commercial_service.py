"""Opt-in order-item service constraints in the finite materials/capacity screen.

The MRP still calculates aggregate effective demand. Never cancel orders or
invent early shipments. Firm demand is served before residual forecast.
"""
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,text

ZERO=Decimal(0)

def parse_policy(profile,data):
    raw=profile.get("commercial_service")
    if raw is None:
        return
    require(isinstance(raw,dict) and {"default","orders","source"}<=set(raw)<={"default","orders","source","reserve_future_mandatory"},"Política comercial inválida")
    require(isinstance(raw["orders"],dict),"Política por pedido inválida")
    require(type(raw.get("reserve_future_mandatory",False)) is bool,"Reserva futura inválida")
    def rule(x):
        require(isinstance(x,dict) and set(x)=={"priority","mandatory","max_late_days","min_remaining_days"},"Regra comercial incompleta")
        require(type(x["mandatory"]) is bool,"Obrigatoriedade inválida")
        for k in ("priority","max_late_days","min_remaining_days"):
            require(type(x[k]) is int and 0<=x[k]<=3650,"Regra comercial inválida: "+k)
        return dict(x)
    default=rule(raw["default"])
    ids={x["id"]:x["sku"] for x in data["sales"]}
    require(set(raw["orders"])<=set(ids),"Política referencia pedido/item sem saldo aberto")
    overrides={k:rule(v) for k,v in raw["orders"].items()}
    tracked=data.get("lot_control",{}).get("policy",{})
    for key,sku in ids.items():
        require(not overrides.get(key,default)["min_remaining_days"] or sku in tracked,"Shelf por pedido exige controle de lote: "+key)
    data["commercial_service"]={"default":default,"orders":overrides,"source":text(raw["source"],"Fonte da política comercial"),**({"reserve_future_mandatory":True} if raw.get("reserve_future_mandatory") else {})}

def requirements(snapshot):
    data=snapshot["data"]
    policy=data["commercial_service"]
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    tracked=data.get("lot_control",{}).get("policy",{})
    result=[]
    firm=defaultdict(lambda:ZERO)
    for s in data["sales"]:
        if s["due"]>last:
            continue
        p=policy["orders"].get(s["id"],policy["default"])
        minimum=max(p["min_remaining_days"],tracked.get(s["sku"],{}).get("commercial_min_days",0))
        deadline=(date.fromisoformat(s["due"])+timedelta(days=p["max_late_days"])).isoformat()
        result.append({**s,**p,"id":"firm/"+s["id"],"order_id":s["id"],"kind":"firm_sales","min_remaining_days":minimum,
                       "deadline":deadline,"active_date":max(first,s["due"])})
        firm[s["sku"],s["due"]]+=s["quantity"]
    expected=defaultdict(lambda:ZERO)
    for r in data["demand"]:
        if r["due"]>last:
            continue
        key=r["sku"],r["due"]
        require(r["orders"]==firm[key] and r["quantity"]>=r["orders"],"Demanda agregada não concilia com pedidos")
        expected[key]+=r["quantity"]
        extra=r["quantity"]-r["orders"]
        if extra:
            result.append({"id":"forecast/"+r["sku"]+"/"+r["due"],"order_id":None,"kind":"forecast_sales","sku":r["sku"],"due":r["due"],
                           "quantity":extra,"priority":3650,"mandatory":False,"min_remaining_days":tracked.get(r["sku"],{}).get("commercial_min_days",0),
                           "deadline":None,"active_date":max(first,r["due"])})
    actual=defaultdict(lambda:ZERO)
    for r in result:
        actual[r["sku"],r["due"]]+=r["quantity"]
    require(dict(actual)=={k:v for k,v in expected.items() if v},"Demanda detalhada divergente")
    require(len({r["id"] for r in result})==len(result),"Identificador de demanda duplicado")
    return sorted(result,key=lambda x:x["id"])

class Queue:
    def __init__(self,snapshot):
        self.rows=[{**r,"remaining":r["quantity"],"on_time":ZERO,"missed_deadline":None} for r in requirements(snapshot)]
        self.last=snapshot["horizon_end"]
        self.first=snapshot["snapshot_date"]
        self.events=[]
        self.daily=[]
        self.reserve_future=snapshot["data"]["commercial_service"].get("reserve_future_mandatory",False)
        self.reserved={}
        self.reserved_lots={}
        self.reservation_trace=[]
    def reserve(self,when,stock,pools):
        """Protect currently available supply for future mandatory items.

        No future receipts are credited. This is intentionally conservative,
        and no stock is moved or shipped before the order becomes active.
        """
        self.reserved={}
        self.reserved_lots={}
        if not self.reserve_future:
            return
        future=[r for r in self.rows if r["mandatory"] and r["active_date"]>when and r["remaining"]]
        trace=[]
        for r in sorted(future,key=lambda x:(x["priority"],x["deadline"],x["active_date"],-x["min_remaining_days"],x["id"])):
            sku=r["sku"]
            needed=r["remaining"]
            total=ZERO
            allocations=[]
            if sku in pools:
                cutoff=(date.fromisoformat(r["active_date"])+timedelta(days=r["min_remaining_days"])).isoformat()
                held=self.reserved_lots.setdefault(sku,{})
                for lot in sorted(pools[sku].lots,key=lambda x:(x["expiry"],x["id"])):
                    if lot["expiry"]<cutoff:
                        continue
                    amount=min(needed-total,lot["remaining"]-held.get(lot["id"],ZERO))
                    if amount>ZERO:
                        held[lot["id"]]=held.get(lot["id"],ZERO)+amount
                        allocations.append({"lot":lot["id"],"quantity":amount})
                        total+=amount
                    if total==needed:
                        break
            else:
                total=min(needed,stock[sku]-self.reserved.get(sku,ZERO))
            self.reserved[sku]=self.reserved.get(sku,ZERO)+total
            trace.append({"id":r["id"],"sku":sku,"due":r["due"],"quantity":total,"uncovered_current_stock":needed-total,"lots":allocations})
        self.reservation_trace.append({"date":when,"items":trace})
    def available_for_production(self,sku,stock):
        return stock[sku]-self.reserved.get(sku,ZERO)
    def day(self,when,stock,pools):
        active=[r for r in self.rows if r["active_date"]<=when]
        # A balance already past its deadline at the cutoff is already late;
        # serving it today cannot retroactively satisfy the commitment.
        for r in active:
            if r["deadline"] is not None and r["deadline"]<when and r["missed_deadline"] is None:
                r["missed_deadline"]=r["remaining"]
        self.reserved={}
        self.reserved_lots={}
        reserved_today=False
        for r in sorted(active,key=lambda x:(x["kind"]!="firm_sales",not x["mandatory"],x["priority"],x["deadline"] or x["due"],x["due"],-x["min_remaining_days"],x["id"])):
            if self.reserve_future and not r["mandatory"] and not reserved_today:
                self.reserve(when,stock,pools)
                reserved_today=True
            if not r["remaining"]:
                continue
            sku=r["sku"]
            if sku in pools:
                pool=pools[sku]
                used=pool.take(r["remaining"],when,r["id"],r["min_remaining_days"],reserved=self.reserved_lots.get(sku,{}))
                stock[sku]=pool.stock()
            else:
                used=min(self.available_for_production(sku,stock),r["remaining"])
                stock[sku]-=used
            if used:
                r["remaining"]-=used
                if r["deadline"] is not None and when<=r["deadline"]:
                    r["on_time"]+=used
                self.events.append({"id":r["id"],"order_id":r["order_id"],"kind":r["kind"],"sku":sku,"quantity":used,"date":when,"original_due":r["due"]})
        if self.reserve_future and not reserved_today:
            self.reserve(when,stock,pools)
        for r in active:
            if r["deadline"]==when and r["missed_deadline"] is None:
                r["missed_deadline"]=r["remaining"]
        backlog={sku:ZERO for sku in stock}
        for r in active:
            backlog[r["sku"]]+=r["remaining"]
        self.daily.append({"date":when,"firm_remaining":{r["id"]:r["remaining"] for r in active if r["kind"]=="firm_sales"}})
        return backlog
    def report(self):
        rows=[]
        for r in self.rows:
            received=r["quantity"]-r["remaining"]
            missed=r["missed_deadline"]
            if r["deadline"] is not None and r["deadline"]<=self.last:
                require(missed is not None and missed==r["quantity"]-r["on_time"],"Prazo comercial não reconciliado")
            rows.append({**r,"served":received,"deadline_status":"not_applicable" if r["deadline"] is None else ("met" if not r["remaining"] else "not_evaluated") if missed is None else "missed" if missed else "met"})
        violations=[{"id":r["id"],"sku":r["sku"],"deadline":r["deadline"],"quantity":r["missed_deadline"]} for r in rows if r["mandatory"] and r["missed_deadline"]]
        pending=[r["id"] for r in rows if r["mandatory"] and r["deadline_status"]=="not_evaluated" and r["remaining"]]
        return {"orders":rows,"events":self.events,"daily":self.daily,"mandatory_violations":violations,"mandatory_pending_beyond_horizon":pending,
                "eligible":not violations and not pending,**({"future_reservations":self.reservation_trace,"reservation_policy":"current_stock_only"} if self.reserve_future else {})}

def no_worse(before,after):
    a,b=before.get("commercial_service"),after.get("commercial_service")
    if a is None and b is None:
        return True
    require(a is not None and b is not None,"Políticas comerciais incompatíveis")
    require(len(a["daily"])==len(b["daily"]),"Horizontes comerciais incompatíveis")
    for x,y in zip(a["daily"],b["daily"]):
        require(x["date"]==y["date"] and set(x["firm_remaining"])==set(y["firm_remaining"]),"Carteiras comerciais incompatíveis")
        if any(y["firm_remaining"][k]>v for k,v in x["firm_remaining"].items()):
            return False
    return True

def eligible(screen):
    return screen.get("commercial_service",{}).get("eligible",True)
