"""Opt-in reconciled lot inventory for daily MRP and finite capacity.

FEFO with explicit release and expiry. No changes to source stock.
"""
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from normalizer import day,qty,text,require

ZERO=Decimal(0)
FIELDS=("B8_PRODUTO","B8_LOCAL","B8_LOTECTL","B8_SALDO","B8_DTVALID","MVP_QUALITY")

def iso(value):
    parsed=date.fromisoformat(value)
    require(parsed.isoformat()==value,"Data ISO inválida")
    return value

def days(value,label):
    require(type(value) is int and 0<=value<=3650,label+": dias inválidos")
    return value

def normalize_lots(profile,reader,data,stock_rows,location,first):
    raw=profile.get("lot_control")
    if raw is None:
        return
    require(isinstance(raw,dict) and set(raw)=={"items","quality_released","quality_blocked"},"Contrato de lotes inválido")
    require(isinstance(raw["items"],dict) and bool(raw["items"]),"Informe SKUs controlados por lote")
    released,blocked=(raw[k] for k in ("quality_released","quality_blocked"))
    require(isinstance(released,list) and isinstance(blocked,list),"Mapeamento de qualidade inválido")
    released,blocked=({text(x,"Código qualidade") for x in a} for a in (released,blocked))
    require(bool(released) and bool(blocked) and not released&blocked,"Mapeamento de qualidade conflitante")
    products=data["products"]
    policy={}
    for sku,p in raw["items"].items():
        require(sku in products,"SKU de lote não cadastrado: "+sku)
        require(isinstance(p,dict) and set(p)=={"unit","new_shelf_days","commercial_min_days","receipt_expiry","source"},"Política de lote incompleta: "+sku)
        require(p["unit"]==products[sku]["unit"],"Unidade divergente: "+sku)
        require(isinstance(p["receipt_expiry"],dict),"Validades de PC inválidas")
        expiry={text(k,"PC/item"):iso(v) for k,v in p["receipt_expiry"].items()}
        require(products[sku]["kind"]=="raw" or not expiry,"Validade de PC só para insumo comprado nesta versão")
        policy[sku]={"new_shelf_days":days(p["new_shelf_days"],"Validade futura"),
                     "commercial_min_days":days(p["commercial_min_days"],"Validade residual"),
                     "receipt_expiry":expiry,"source":text(p["source"],"Origem da política")}
    expected={(x["B2_COD"].strip(),x["B2_LOCAL"].strip()):qty(x["B2_QATU"],"SB2 saldo") for x in stock_rows if x["B2_COD"].strip() in policy}
    actual=defaultdict(lambda:ZERO)
    seen=set()
    opening={k:[] for k in policy}
    exclusions=[]
    for x in reader.rows("SB8",FIELDS):
        sku=text(x["B8_PRODUTO"],"SKU SB8")
        if sku not in policy:
            continue
        loc=text(x["B8_LOCAL"],"Local SB8")
        role=location(sku,loc)
        lot=text(x["B8_LOTECTL"],"Lote")
        key=(sku,loc,lot)
        require(key not in seen,"Lote duplicado: "+str(key))
        seen.add(key)
        q=qty(x["B8_SALDO"],"Saldo do lote")
        require((sku,loc) in expected,"SB8 sem saldo SB2 correspondente: "+sku+"/"+loc)
        actual[sku,loc]+=q
        expiry=day(x["B8_DTVALID"],"Validade SB8").isoformat()
        quality=text(x["MVP_QUALITY"],"Qualidade")
        require(quality in released|blocked,"Qualidade não mapeada: "+quality)
        if not q:
            continue
        reason="excluded_location" if role=="excluded" else "quality_blocked" if quality in blocked else "expired_at_opening" if expiry<first else None
        rec={"id":loc+"/"+lot,"sku":sku,"location":loc,"quantity":q,"expiry":expiry}
        if reason is None:
            opening[sku].append(rec)
        else:
            exclusions.append({**rec,"reason":reason,"quality":"released" if quality in released else "blocked"})
            if role!="excluded":
                data["stock"][sku]["physical"]-=q
                data["stock"][sku]["excluded"]+=q
    for key,q in expected.items():
        require(actual[key]==q,"SB8 e SB2 não conciliam: "+"/".join(key))
    for sku in policy:
        require(sum((x["quantity"] for x in opening[sku]),ZERO)==data["stock"][sku]["physical"],"Saldo inicial de lote divergente: "+sku)
    for x in data["confirmed_receipts"]+data["pending_purchases"]:
        if x["sku"] in policy:
            require(x["id"] in policy[x["sku"]]["receipt_expiry"],"Validade de PC ausente: "+x["id"])
    data["lot_control"]={"policy":policy,"opening":{k:sorted(v,key=lambda x:(x["expiry"],x["id"])) for k,v in opening.items()},
                         "exclusions":sorted(exclusions,key=lambda x:(x["sku"],x["id"])),
                         "excluded_locations":[{"sku":x["B2_COD"].strip(),"location":x["B2_LOCAL"].strip(),"quantity":qty(x["B2_QATU"],"SB2 saldo"),"commitment":qty(x["B2_QEMP"],"Empenho origem"),"reserve":qty(x["B2_RESERVA"],"Reserva origem")} for x in stock_rows if x["B2_COD"].strip() in policy and location(x["B2_COD"].strip(),x["B2_LOCAL"])=="excluded"]}

class Pool:
    def __init__(self,data,sku):
        self.sku=sku
        c=data["lot_control"]
        self.policy=c["policy"][sku]
        self.transfer_expiry={r["id"]:r["expiry"] for r in data.get("transfer_receipts",[]) if r["sku"]==sku}
        self.recovery_expiry={r["id"]:r["expiry"] for r in data.get("recovery_receipts",[]) if r["sku"]==sku}
        self.lots=[{**x,"remaining":x["quantity"],"origin":"opening"} for x in c["opening"][sku]]
        require(self.stock()==data["stock"][sku]["physical"],"Saldo agregado alterado sem lote: "+sku)
        self.events=[]
        self.pending=[]
        self.ids={x["id"] for x in self.lots}
    def stock(self):
        return sum((x["remaining"] for x in self.lots),ZERO)
    def expire(self,when):
        for x in self.lots:
            if x["remaining"] and x["expiry"]<when:
                self.events.append({"type":"expiry","sku":self.sku,"lot":x["id"],"date":when,"quantity":x["remaining"],"origin":x["origin"]})
                x["remaining"]=ZERO
    def shelf(self,origin,ref,when,order_id=None):
        if origin=="recovery_receipts":
            require(ref in self.recovery_expiry,"Validade da recuperação ausente: "+ref)
            return self.recovery_expiry[ref]
        if origin=="transfer_receipts":
            require(ref in self.transfer_expiry,"Validade da transferência ausente: "+ref)
            return self.transfer_expiry[ref]
        if origin in ("confirmed_receipts","conditional_receipts"):
            key=order_id if origin=="conditional_receipts" else ref
            require(key in self.policy["receipt_expiry"],"Validade de PC ausente: "+str(key))
            return self.policy["receipt_expiry"][key]
        return (date.fromisoformat(when)+timedelta(days=self.policy["new_shelf_days"])).isoformat()
    def receive(self,origin,ref,q,when,order_id=None,expiry_base=None):
        if not q:
            return
        expiry=self.shelf(origin,ref,expiry_base or when,order_id)
        key=origin+"/"+ref
        require(key not in self.ids,"Recebimento de lote duplicado: "+key)
        self.ids.add(key)
        self.lots.append({"id":key,"quantity":q,"remaining":q,"expiry":expiry,"origin":origin})
        self.events.append({"type":"receipt","sku":self.sku,"lot":key,"date":when,"quantity":q,"expiry":expiry,"origin":origin})
        self.expire(when)
    def available(self,when,min_days=0):
        cutoff=(date.fromisoformat(when)+timedelta(days=min_days)).isoformat()
        return sum((x["remaining"] for x in self.lots if x["expiry"]>=cutoff),ZERO)
    def take(self,q,when,ref,min_days=0,reserved=None):
        reserved=reserved or {}
        cutoff=(date.fromisoformat(when)+timedelta(days=min_days)).isoformat()
        left=q
        for x in sorted(self.lots,key=lambda x:(x["expiry"],x["id"])):
            if left<=ZERO:
                break
            if x["expiry"]<cutoff or not x["remaining"]:
                continue
            free=x["remaining"]-reserved.get(x["id"],ZERO)
            require(free>=ZERO,"Reserva de lote excede saldo")
            amount=min(left,free)
            if not amount:
                continue
            x["remaining"]-=amount
            left-=amount
            self.events.append({"type":"consume","sku":self.sku,"lot":x["id"],"date":when,"quantity":amount,"ref":ref,"origin":x["origin"]})
        return q-left
    def enqueue(self,events):
        for e in events:
            self.pending.append({**e,"remaining":e["quantity"],"min_days":self.policy["commercial_min_days"] if e["origin"]=="commercial" else 0})
    def serve(self,when):
        for e in self.pending:
            e["remaining"]-=self.take(e["remaining"],when,e["ref"],e["min_days"])
        self.pending=[e for e in self.pending if e["remaining"]]
    def backlog(self):
        return sum((e["remaining"] for e in self.pending),ZERO)
    def net(self):
        # Incompatible shelf stock cannot offset unserved demand.
        return -self.backlog() if self.backlog() else self.stock()
    def step(self,when,receipts,events):
        self.expire(when)
        for e in receipts:
            self.receive(e["origin"],e["ref"],e["quantity"],when,e.get("order_id"),e.get("expiry_base"))
        self.enqueue(events)
        self.serve(when)
        return self.net()
    def detail(self):
        return {"available":self.stock(),"unserved":self.backlog(),"expired":sum((x["quantity"] for x in self.events if x["type"]=="expiry"),ZERO)}
    def assert_conservation(self):
        opening=sum((x["quantity"] for x in self.lots if x["origin"]=="opening"),ZERO)
        receipt=sum((e["quantity"] for e in self.events if e["type"]=="receipt"),ZERO)
        consumed=sum((e["quantity"] for e in self.events if e["type"]=="consume"),ZERO)
        expired=sum((e["quantity"] for e in self.events if e["type"]=="expiry"),ZERO)
        require(opening+receipt==consumed+expired+self.stock(),"Conservação por lote falhou: "+self.sku)

def pools(data):
    return {sku:Pool(data,sku) for sku in data.get("lot_control",{}).get("policy",{})}
