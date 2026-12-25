"""Projected material genealogy and order gross margin from finite screen.

All monetary balances use cents; splitting a layer assigns the final
remainder to the last consumption. No actual accounting postings.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from normalizer import require,qty,text
from cashflow import fulfillments

ZERO=Decimal(0)
CENT=Decimal(".01")

def money(v):
    return v.quantize(CENT,rounding=ROUND_HALF_UP)

def clean(snapshot,raw,lot_policy):
    if raw is None:
        return None
    require(lot_policy is not None and "commercial_service" in snapshot["data"],"Custeio industrial exige política de lotes e atendimento por item")
    require(isinstance(raw,dict) and set(raw)=={"source","conversion","opening_wip","order_prices"},"Política de custeio industrial incompleta")
    data=snapshot["data"]
    products=data["products"]
    require(all(isinstance(raw[k],dict) for k in ("conversion","opening_wip","order_prices")),"Cadastros de custeio inválidos")
    conversion={}
    for sku,x in raw["conversion"].items():
        require(sku in products and products[sku]["kind"] in ("finished","intermediate"),"Conversão exige SKU fabricado")
        require(isinstance(x,dict) and set(x)=={"unit","per_started_unit","fixed_per_op","source"} and x["unit"]==products[sku]["unit"],"Conversão/UM inválida")
        conversion[sku]={"rate":qty(x["per_started_unit"],"Conversão por unidade iniciada"),"fixed":qty(x["fixed_per_op"],"Conversão fixa restante"),"source":text(x["source"],"Fonte conversão")}
    wip={}
    ids={"existing/"+x["id"] for x in data["production"]}
    for ref,x in raw["opening_wip"].items():
        require(ref in ids and isinstance(x,dict) and set(x)=={"amount","source"},"WIP inicial inválido: "+ref)
        wip[ref]={"amount":money(qty(x["amount"],"WIP inicial")),"source":text(x["source"],"Fonte WIP")}
    prices={}
    ids={x["id"]:x["sku"] for x in data["sales"]}
    for ref,x in raw["order_prices"].items():
        require(ref in ids and isinstance(x,dict) and set(x)=={"unit","net_price","source"} and x["unit"]==products[ids[ref]]["unit"],"Preço por pedido inválido: "+ref)
        prices[ref]={"rate":qty(x["net_price"],"Preço líquido por item"),"source":text(x["source"],"Fonte preço")}
    return {"source":text(raw["source"],"Fonte custeio"),"conversion":conversion,"wip":wip,"prices":prices}

class LayerBook:
    def __init__(self):
        self.layers=defaultdict(dict)
        self.moves=[]
    def add(self,sku,ref,q,value,origin,when,source):
        require(q>ZERO and ref not in self.layers[sku],"Camada duplicada ou inválida: "+sku+"/"+ref)
        self.layers[sku][ref]={"quantity":q,"value":value,"origin":origin,"date":when,"source":source}
        self.moves.append({"type":"opening" if origin=="opening" else "receipt","sku":sku,"lot":ref,"quantity":q,"value":value,"date":when,"origin":origin,"source":source})
    def take(self,sku,ref,q,when,target,kind):
        x=self.layers[sku].get(ref)
        require(x is not None and ZERO<q<=x["quantity"],"Consumo sem saldo: "+sku+"/"+ref)
        val=None if x["value"] is None else x["value"] if q==x["quantity"] else money(x["value"]*q/x["quantity"])
        x["quantity"]-=q
        if val is not None:
            x["value"]-=val
        self.moves.append({"type":kind,"sku":sku,"lot":ref,"quantity":q,"value":val,"date":when,"ref":target,"origin":x["origin"],"source":x["source"]})
        return val
    def fifo(self,sku,q,when,target):
        values=[]
        for ref,x in sorted(self.layers[sku].items(),key=lambda row:(row[1]["date"],row[0])):
            take=min(q,x["quantity"])
            if take:
                values.append(self.take(sku,ref,take,when,target,"consume"))
                q-=take
            if not q:
                break
        require(q==ZERO,"FIFO sem saldo: "+sku)
        return combine(values)

def combine(values):
    values=list(values)
    return None if any(x is None for x in values) else sum(values,ZERO)

def evaluate(snapshot,screen,params,policy,lot_policy,terms,document_terms=None,recovery=None):
    require(not screen.get("recovery_actions") or recovery is not None,"Recuperação de qualidade exige valoração financeira específica")
    data=snapshot["data"]
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    require("material_issues" in screen and "commercial_service" in screen,"Trilha de custeio ausente")
    book=LayerBook()
    tracked=data["lot_control"]["policy"]
    missing=[]
    def rate(sku,field):
        x=params.get(sku,{})
        return (x.get(field),x.get("source"))
    def entry(sku,ref,q,price,origin,when,source):
        if price is None:
            missing.append({"sku":sku,"ref":ref,"type":"entry_cost"})
        book.add(sku,ref,q,None if price is None else money(q*price),origin,when,source)
    for sku,x in data["stock"].items():
        if sku in tracked:
            for l in data["lot_control"]["opening"][sku]:
                p=lot_policy["opening"].get((sku,l["id"]),{})
                entry(sku,l["id"],l["quantity"],p.get("rate"),"opening",first,p.get("source"))
        elif x["physical"]:
            p,src=rate(sku,"stock_unit_cost")
            entry(sku,"opening/"+sku,x["physical"],p,"opening",first,src)
    receipts=defaultdict(list)
    expected={}
    def schedule(sku,origin,ref,q,when,p,src):
        if not first<=when<=last:
            return
        key=sku,origin+"/"+ref
        require(key not in expected,"Recebimento duplicado")
        expected[key]=(q,when,origin)
        receipts[when].append((sku,key[1],q,p,origin,src))
    for origin,rows in (("confirmed_receipts",data["confirmed_receipts"]),("conditional_receipts",screen["conditional_receipts"])):
        for x in rows:
            if document_terms is not None:
                from document_finance import purchase
                doc=purchase(document_terms,x)
                p,src=doc["rate"],doc["source"]
            else:
                p,src=rate(x["sku"],"purchase_unit_cost")
            schedule(x["sku"],origin,x["id"],x["quantity"],x["due"],p,src)
    for x in screen.get("transfer_receipts",[]):
        p=lot_policy.get("transfer_rates",{}).get(x["id"],lot_policy["opening"].get((x["sku"],x["source_lot"]),{}))
        schedule(x["sku"],"transfer_receipts",x["id"],x["quantity"],x["due"],p.get("rate"),p.get("source"))
    recovery_layers={}
    if recovery is not None:
        require(recovery["actions"]==screen.get("recovery_actions",[]),"Recuperação divergente no custeio")
        for x in recovery["rows"]:
            if x["quantity"]:
                ref="recovery_receipts/"+x["id"]
                recovery_layers[x["sku"],ref]=x["recovered_value"]
                schedule(x["sku"],"recovery_receipts",x["id"],x["quantity"],x["due"],ZERO,x["source"])
    for x in screen["purchase_scenario"]:
        if x["included"]:
            p,src=rate(x["sku"],"purchase_unit_cost")
            if x["sku"] in terms:
                p,src=terms[x["sku"]]["unit_cost"],terms[x["sku"]]["source"]
            schedule(x["sku"],"new_purchase",x["id"],x["quantity"],x["conditional_arrival"],p,src)
    jobs={x["id"]:x for x in screen["orders"] if x["status"]=="passes_fixed_date_screen"}
    starting=defaultdict(list)
    finishing=defaultdict(list)
    for key,x in jobs.items():
        starting[x["start"]].append(key)
        if x["finish"]<=last:
            finishing[x["finish"]].append(key)
            expected[x["sku"],"production/"+key]=(x["quantity"],x["finish"],"production")
    issues=defaultdict(list)
    issue_keys=set()
    for x in screen["material_issues"]:
        key=x["op"],x["sku"]
        require(key not in issue_keys and x["op"] in jobs and x["date"]==jobs[x["op"]]["start"] and x["quantity"]>ZERO,"Trilha de consumo de OP inválida")
        issue_keys.add(key)
        issues[x["op"]].append(x)
    require(set(issues)==set(jobs),"OP sem evidência de consumo")
    # Exact FEFO allocations keyed by SKU/day/consumer. Untracked SKU uses
    # FIFO for valuation only, without changing aggregate physical service.
    lot_issues=defaultdict(list)
    expires=defaultdict(list)
    actual_receipts={}
    for sku,rows in screen["lot_events"].items():
        for e in rows:
            if e["type"]=="receipt":
                key=sku,e["lot"]
                require(key not in actual_receipts,"Entrada FEFO duplicada")
                actual_receipts[key]=(e["quantity"],e["date"],e["origin"])
            elif e["type"]=="consume":
                lot_issues[sku,e["date"],e["ref"]].append(e)
            elif e["type"]=="expiry":
                expires[e["date"]].append(e)
            else:
                require(False,"Movimento FEFO desconhecido")
    require(actual_receipts=={k:v for k,v in expected.items() if k[0] in tracked},"Entradas FEFO não conciliadas")
    def consume(sku,q,when,ref):
        if sku not in tracked:
            return book.fifo(sku,q,when,ref)
        rows=lot_issues.pop((sku,when,ref),[])
        require(sum((e["quantity"] for e in rows),ZERO)==q,"Consumo FEFO não conciliado: "+ref)
        return combine(book.take(sku,e["lot"],e["quantity"],when,ref,"consume") for e in rows)
    sales=defaultdict(list)
    for x in fulfillments(snapshot,screen):
        sales[x["date"]].append(x)
    production={}
    sales_rows=[]
    expiry_values=[]
    for day in screen["inventory"]:
        d=day["date"]
        for sku,ref,q,p,origin,src in receipts[d]:
            if (sku,ref) in recovery_layers:
                book.add(sku,ref,q,recovery_layers[sku,ref],origin,d,src)
            else:
                entry(sku,ref,q,p,origin,d,src)
        for ref in finishing[d]:
            x=jobs[ref]
            require(ref in production,"Recebimento de OP sem custeio anterior")
            val=production[ref]["total"]
            book.add(x["sku"],"production/"+ref,x["quantity"],val,"production",d,policy["source"])
        # Expiry can occur either before or immediately after a receipt;
        # no expired quantity may be consumed by the physical screen.
        for e in expires[d]:
            expiry_values.append(book.take(e["sku"],e["lot"],e["quantity"],d,None,"expiry"))
        for x in sales[d]:
            cost=consume(x["sku"],x["quantity"],d,x["id"])
            if x["kind"]=="firm_sales":
                price=policy["prices"].get(x["order_id"],{})
                p,src=price.get("rate"),price.get("source")
            else:
                p,src=rate(x["sku"],"sale_net_price")
            revenue=None if p is None else money(p*x["quantity"])
            if revenue is None:
                missing.append({"type":"sale_price","ref":x["id"],"sku":x["sku"]})
            sales_rows.append({**x,"revenue":revenue,"cost":cost,"gross_margin":None if revenue is None or cost is None else revenue-cost,"price_source":src})
        # Preserve the exact OP start ordering from the physical issue trace.
        ordered=list(dict.fromkeys(x["op"] for x in screen["material_issues"] if x["date"]==d))
        require(set(ordered)==set(starting[d]),"Ordem de consumo divergente")
        for ref in ordered:
            x=jobs[ref]
            components=[]
            for i in issues[ref]:
                v=consume(i["sku"],i["quantity"],d,ref)
                components.append({**i,"value":v})
            material=combine(i["value"] for i in components)
            conv=policy["conversion"].get(x["sku"])
            conversion=None if conv is None else money(conv["rate"]*x.get("process_quantity",x["quantity"])+conv["fixed"])
            wip=policy["wip"].get(ref,{}).get("amount") if x["origin"]=="existing" else ZERO
            if conversion is None or wip is None:
                missing.append({"type":"conversion_or_wip","ref":ref,"sku":x["sku"]})
            total=combine((material,conversion,wip))
            production[ref]={"id":ref,"sku":x["sku"],"quantity":x["quantity"],"components":components,"material":material,"conversion":conversion,"opening_wip":wip,"total":total,
                             "finish":x["finish"],"status":"ending_wip" if x["finish"]>last else "completed"}
        for sku,q in day["stock"].items():
            require(sum((x["quantity"] for x in book.layers[sku].values()),ZERO)==q,"Saldo diário não conciliado: "+sku+"/"+d)
    require(not lot_issues,"Consumos FEFO não atribuídos")
    for sku,rows in screen["lot_ending"].items():
        require({x["id"]:x["remaining"] for x in rows}=={k:x["quantity"] for k,x in book.layers[sku].items() if x["quantity"]},"Saldo final FEFO divergente")
    ending=combine(x["value"] for rows in book.layers.values() for x in rows.values() if x["quantity"])
    opening=combine(x["value"] for x in book.moves if x["type"]=="opening")
    external=combine(x["value"] for x in book.moves if x["type"]=="receipt" and x["origin"] not in ("production","recovery_receipts"))
    conversion=combine(x["conversion"] for x in production.values())
    wip=combine(x["opening_wip"] for x in production.values())
    ending_wip=combine(x["total"] for x in production.values() if x["status"]=="ending_wip")
    cogs=combine(x["cost"] for x in sales_rows)
    expiry=combine(expiry_values)
    recovery_input=ZERO if recovery is None else recovery["input_value"]
    recovery_conversion=ZERO if recovery is None else recovery["conversion"]
    recovery_scrap=ZERO if recovery is None else recovery["scrap_value"]
    left=combine((opening,external,conversion,wip,recovery_input,recovery_conversion))
    right=combine((cogs,expiry,ending,ending_wip,recovery_scrap))
    if left is not None and right is not None:
        require(left==right,"Conservação industrial monetária falhou")
    summaries={}
    for kind in ("firm_sales","forecast_sales"):
        rows=[x for x in sales_rows if x["kind"]==kind]
        summaries[kind]={k:combine(x[k] for x in rows) for k in ("revenue","cost","gross_margin")}
    complete=not missing and left is not None and right is not None and all(x["gross_margin"] is not None for x in sales_rows)
    return {"complete":complete,"missing":missing,"orders":list(production.values()),"sales":sales_rows,"summary":summaries,"moves":book.moves,
            "values":{"opening":opening,"external_receipts":external,"conversion":conversion,"opening_wip_executed":wip,"ending_wip":ending_wip,"cogs":cogs,"expiry":expiry,"ending_stock":ending,"left":left,"right":right,**({"recovery_input":recovery_input,"recovery_conversion":recovery_conversion,"recovery_scrap":recovery_scrap} if recovery is not None else {})},
            "limitations":["Valoração projetada FEFO/FIFO; custo de PC existente por SKU, não documento. Conversão restante por unidade iniciada + fixo por OP, sem overhead real.",
                           "WIP inicial somente OPs simuladas que passam; OP bloqueada não valorizada neste balanço. Frete/descarte separados. Margem bruta projetada, não lucro ou faturamento.",
                           "Preço líquido por item para pedidos firmes; previsão usa referência SKU. Não altera caixa, que ainda usa preço/termo por SKU."]}

