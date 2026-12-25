"""Projected operating cash flows and historical cash conversion cycle.

Receipts of materials are not payments; fulfilled demand is not invoicing.
Explicit terms and reference amounts create dated, conditional cash events.
Historical accounting metrics are independent of the projected planning ledger.
"""
from collections import defaultdict,deque
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text

ZERO=Decimal(0)
ONE=timedelta(days=1)
METRICS={"PME":"Prazo médio de estoque","PMP":"Prazo médio de pagamento","PMR":"Prazo médio de recebimento","CCC":"Ciclo de conversão de caixa"}

def term(value,label):
    require(type(value) is int and 0<=value<=3650,label+": prazo em dias corridos inválido")
    return value

def inputs(raw,snapshot):
    if raw is None:
        return None
    require(isinstance(raw,dict) and set(raw)<= {"items","opening_events","opening_cash","source","historical"},"Premissas de caixa inválidas")
    source=text(raw["source"],"Origem de caixa")
    products=snapshot["data"]["products"]
    result={}
    require(isinstance(raw["items"],dict),"Condições por SKU inválidas")
    for sku,r in raw["items"].items():
        require(sku in products,"Produto de caixa desconhecido: "+sku)
        require(set(r)<= {"unit","purchase_days","receipt_days","conversion_unit_cash_cost","conversion_payment_days","source"},"Condição de caixa desconhecida")
        require(r["unit"]==products[sku]["unit"],"Unidade de caixa divergente: "+sku)
        p={"source":text(r["source"],"Origem da condição")}
        for k in ("purchase_days","receipt_days","conversion_payment_days"):
            if r.get(k) is not None:
                p[k]=term(r[k],sku+"/"+k)
        if r.get("conversion_unit_cash_cost") is not None:
            p["conversion_unit_cash_cost"]=qty(r["conversion_unit_cash_cost"],sku+"/custo desembolsável de conversão")
        result[sku]=p
    opening=raw.get("opening_events")
    if opening is not None:
        require(isinstance(opening,list),"Títulos de abertura inválidos")
        seen=set()
        clean=[]
        for r in opening:
            key=text(r["id"],"Título")
            require(key not in seen,"Título duplicado: "+key)
            seen.add(key)
            require(r["direction"] in ("in","out"),"Direção de título inválida")
            due=date.fromisoformat(r["due"]).isoformat()
            require(due>=snapshot["snapshot_date"],"Título vencido exige data esperada homologada")
            clean.append({"id":key,"date":due,"direction":r["direction"],"kind":"opening_title","amount":qty(r["amount"],"Saldo do título",Decimal(".01")),"source":text(r["source"],"Origem do título")})
        opening=clean
    opening_cash=None if raw.get("opening_cash") is None else qty(raw["opening_cash"],"Caixa de abertura")
    return {"items":result,"opening_events":opening,"opening_cash":opening_cash,"source":source,
            "historical":historical(raw.get("historical"),snapshot["snapshot_date"])}

def historical(raw,as_of):
    if raw is None:
        return None
    require(isinstance(raw,dict) and set(raw)<= {"period_start","period_end","average_inventory","average_receivables","average_payables","cogs","net_credit_sales","credit_purchases","source"},"Dados históricos inválidos")
    start,end=date.fromisoformat(raw["period_start"]),date.fromisoformat(raw["period_end"])
    require(start<=end<date.fromisoformat(as_of),"Período histórico deve preceder a data-base")
    days=(end-start).days+1
    fields=("average_inventory","average_receivables","average_payables","cogs","net_credit_sales","credit_purchases")
    v={k:qty(raw[k],k) for k in fields if raw.get(k) is not None}
    missing={}
    def ratio(name,num,den):
        absent=[k for k in (num,den) if k not in v]
        if absent or v[den]==ZERO:
            missing[name]=absent or [den+" = 0"]
            return None
        return v[num]/v[den]*Decimal(days)
    pme=ratio("PME","average_inventory","cogs")
    pmp=ratio("PMP","average_payables","credit_purchases")
    pmr=ratio("PMR","average_receivables","net_credit_sales")
    if any(x is None for x in (pme,pmp,pmr)):
        ccc=None
        missing["CCC"]=[k for k,x in (("PME",pme),("PMP",pmp),("PMR",pmr)) if x is None]
    else:
        ccc=pme+pmr-pmp
    return {"period_start":start.isoformat(),"period_end":end.isoformat(),"days":days,"values":{"PME":pme,"PMP":pmp,"PMR":pmr,"CCC":ccc},"missing":missing,"source":text(raw["source"],"Origem contábil"),"inputs":v}

def fulfillments(snapshot,screen):
    """Recover daily fulfilled effective demand by backlog conservation.

    Queue by original due date; within a due date firm orders precede
    forecast-only demand. No assertion about actual customer allocation.
    """
    if "commercial_service" in snapshot["data"]:
        require("commercial_service" in screen,"Atendimento por pedido ausente no cenário")
        from commercial_service import requirements
        expected={r["id"]:r for r in requirements(snapshot)}
        events=screen["commercial_service"]["events"]
        consumed=defaultdict(lambda:ZERO)
        fulfilled_by_day=defaultdict(lambda:ZERO)
        seen=set()
        for r in events:
            require(r["id"] in expected,"Atendimento de pedido desconhecido")
            key=(r["id"],r["date"])
            require(key not in seen,"Atendimento por item/dia duplicado")
            seen.add(key)
            x=expected[r["id"]]
            require(r["sku"]==x["sku"] and r["kind"]==x["kind"] and r["original_due"]==x["due"] and r["order_id"]==x["order_id"] and x["active_date"]<=r["date"]<=snapshot["horizon_end"] and r["quantity"]>ZERO,"Atendimento por pedido divergente")
            consumed[r["id"]]+=r["quantity"]
            fulfilled_by_day[r["date"],r["sku"]]+=r["quantity"]
            require(consumed[r["id"]]<=x["quantity"],"Pedido atendido em excesso")
        first=date.fromisoformat(snapshot["snapshot_date"])
        last=date.fromisoformat(snapshot["horizon_end"])
        added=defaultdict(lambda:ZERO)
        for r in expected.values():
            added[r["active_date"],r["sku"]]+=r["quantity"]
        previous={k:ZERO for k in snapshot["data"]["products"]}
        require(len(screen["inventory"])==(last-first).days+1,"Horizonte de atendimento incompleto")
        for i,row in enumerate(screen["inventory"]):
            d=(first+timedelta(days=i)).isoformat()
            closing=row["commercial_backlog"]
            require(row["date"]==d and set(closing)==set(previous),"Horizonte comercial divergente")
            for sku,q in closing.items():
                require(q>=ZERO and previous[sku]+added[d,sku]-fulfilled_by_day[d,sku]==q,"Trilha de atendimento não concilia com saldo diário: "+sku+"/"+d)
            previous=closing
        return list(events)
    first=snapshot["snapshot_date"]
    last=snapshot["horizon_end"]
    events=defaultdict(list)
    for r in snapshot["data"]["demand"]:
        if r["due"]<=last:
            amount=r["quantity"]
            firm=min(amount,r["orders"])
            require(ZERO<=firm<=amount,"Demanda inválida")
            events[max(first,r["due"])].append((r["due"],r["sku"],firm,amount-firm))
    queues=defaultdict(deque)
    prev={k:ZERO for k in snapshot["data"]["products"]}
    output=[]
    expected=date.fromisoformat(first)
    for day in screen["inventory"]:
        d=day["date"]
        require(date.fromisoformat(d)==expected,"Horizonte de atendimento divergente")
        expected+=ONE
        added=defaultdict(lambda:ZERO)
        for original,sku,firm,forecast in sorted(events[d]):
            for kind,amount in (("firm_sales",firm),("forecast_sales",forecast)):
                if amount:
                    queues[sku].append([original,kind,amount])
                    added[sku]+=amount
        closing=day["commercial_backlog"]
        require(set(closing)==set(prev),"Produtos da demanda divergentes")
        for sku in sorted(prev):
            served=prev[sku]+added[sku]-closing[sku]
            require(ZERO<=served<=prev[sku]+added[sku] and closing[sku]>=ZERO,"Saldo de atendimento inconsistente")
            while served:
                require(bool(queues[sku]),"Atendimento sem demanda")
                item=queues[sku][0]
                take=min(served,item[2])
                output.append({"sku":sku,"kind":item[1],"quantity":take,"date":d,"original_due":item[0]})
                item[2]-=take
                served-=take
                if item[2]==ZERO:
                    queues[sku].popleft()
            require(sum((x[2] for x in queues[sku]),ZERO)==closing[sku],"Fila de atendimento não reconciliada")
        prev=dict(closing)
    require(expected==date.fromisoformat(last)+ONE,"Horizonte incompleto")
    return output

def cash_scenario(snapshot,screen,params,policy,new_purchase_terms=None,extra_outflows=(),document_terms=None,recovery=None):
    require(not screen.get("recovery_actions") or recovery is not None,"Recuperação de qualidade exige valoração financeira específica")
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    events=[]
    missing=[]
    def event(kind,ref,sku,amount,when,direction,rate_field,term_field,rate_from_policy=False):
        if not amount:
            return
        p=policy["items"].get(sku,{})
        rates=p if rate_from_policy else params.get(sku,{})
        if rate_field=="purchase_unit_cost" and "purchase_payable_unit_amount" in rates:
            rate_field="purchase_payable_unit_amount"
        absent=[]
        if rate_field not in rates:
            absent.append(rate_field)
        if term_field not in p:
            absent.append(term_field)
        if absent:
            missing.append({"kind":kind,"ref":ref,"sku":sku,"quantity":amount,"fields":absent})
            return
        due=(date.fromisoformat(when)+timedelta(days=p[term_field])).isoformat()
        events.append({"id":ref,"sku":sku,"kind":kind,"date":due,"operational_date":when,"direction":direction,
                       "quantity":amount,"amount":amount*rates[rate_field],"source":rates["source"]+" | "+p["source"]})
    if document_terms is not None:
        import document_finance as docs
        docs.validate_allocations(document_terms,snapshot["data"]["confirmed_receipts"]+screen["conditional_receipts"])
    for r in snapshot["data"]["confirmed_receipts"]:
        if first<=r["due"]<=last:
            if document_terms is not None:
                events.extend(docs.events("confirmed_purchase",r,docs.purchase(document_terms,r),r["due"],"out"))
            else:
                event("confirmed_purchase",r["id"],r["sku"],r["quantity"],r["due"],"out","purchase_unit_cost","purchase_days")
        elif r["due"]<first and r["quantity"]:
            missing.append({"kind":"confirmed_purchase","ref":r["id"],"sku":r["sku"],"quantity":r["quantity"],"fields":["revised_receipt_date"]})
    for r in screen["conditional_receipts"]:
        if first<=r["due"]<=last:
            if document_terms is not None:
                events.extend(docs.events("negotiated_purchase",r,docs.purchase(document_terms,r),r["due"],"out"))
            else:
                event("negotiated_purchase",r["id"],r["sku"],r["quantity"],r["due"],"out","purchase_unit_cost","purchase_days")
    for r in screen.get("transfer_receipts",[]):
        require(r["cost"]>=ZERO and r["payment_date"]>=first,"Custo/pagamento de transferência inválido")
        if r["cost"]:
            events.append({"id":r["id"],"sku":r["sku"],"kind":"internal_transfer","date":r["payment_date"],"operational_date":first,"direction":"out","quantity":r["quantity"],"amount":r["cost"],"source":r["source"]})
    for r in screen["purchase_scenario"]:
        if r["included"]:
            override=(new_purchase_terms or {}).get(r["sku"])
            if override is None:
                event("new_purchase",r["id"],r["sku"],r["quantity"],r["conditional_arrival"],"out","purchase_unit_cost","purchase_days")
            else:
                due=(date.fromisoformat(r["conditional_arrival"])+timedelta(days=term(override["purchase_days"],"Prazo da cotação"))).isoformat()
                events.append({"id":r["id"],"sku":r["sku"],"kind":"new_purchase","date":due,"operational_date":r["conditional_arrival"],"direction":"out",
                               "quantity":r["quantity"],"amount":r["quantity"]*qty(override.get("payable_unit_amount",override["unit_cost"]),"Valor financeiro da cotação"),"source":text(override["source"],"Cotação")})
    if recovery is not None:
        require(recovery["actions"]==screen.get("recovery_actions",[]),"Recuperação divergente no caixa")
        events.extend(recovery["cash_events"])
    seen_extra=set()
    for r in extra_outflows:
        require(set(r)=={"id","sku","kind","date","operational_date","direction","quantity","amount","source"} and r["kind"]=="expiry_disposal" and r["direction"]=="out","Despesa incremental inválida")
        require(r["id"] not in seen_extra and first<=r["operational_date"]<=last and r["date"]>=r["operational_date"],"Despesa incremental duplicada ou fora do corte")
        seen_extra.add(r["id"])
        require(r["quantity"]>ZERO and r["amount"]>=ZERO,"Quantidade/custo incremental inválido")
        events.append(dict(r))
    for r in fulfillments(snapshot,screen):
        if document_terms is not None and r["kind"]=="firm_sales":
            events.extend(docs.events("firm_sales",r,docs.sale(document_terms,r),r["date"],"in"))
        else:
            event(r["kind"],r.get("id",r["original_due"]),r["sku"],r["quantity"],r["date"],"in","sale_net_price","receipt_days")
    for r in screen["orders"]:
        if r["status"]=="passes_fixed_date_screen" and first<=r["start"]<=last:
            # Conversion excludes purchased materials and non-cash allocations.
            # Model an expense on the start date + agreed payment lag.
            event("conversion",r["id"],r["sku"],r["quantity"],r["start"],"out","conversion_unit_cash_cost","conversion_payment_days",True)
    if policy["opening_events"] is None:
        missing.append({"kind":"opening_title","ref":None,"sku":None,"quantity":None,"fields":["opening_events"]})
    else:
        for row in policy["opening_events"]:
            if document_terms is not None:
                title=document_terms["opening_titles"][row["id"]]
                events.append({**row,"document_id":title["document"],"installment":title["installment"],"source":row["source"]+" | "+title["source"]})
            else:
                events.append(row)
    # Forecast receipts are separate; primary balance excludes them.
    # The second sensitivity includes them, never treats them as firm cash.
    by_day=defaultdict(lambda:defaultdict(lambda:ZERO))
    tails=defaultdict(lambda:ZERO)
    for r in events:
        key="forecast_in" if r["kind"]=="forecast_sales" else "firm_in" if r["direction"]=="in" else "out"
        if r["date"]>last:
            tails[key]+=r["amount"]
        else:
            require(r["date"]>=first,"Evento de caixa antes da data-base")
            by_day[r["date"]][key]+=r["amount"]
    missing_primary=[r for r in missing if r["kind"]!="forecast_sales"]
    opening=policy["opening_cash"]
    firm_balance=ZERO
    all_balance=ZERO
    min_firm=ZERO
    min_all=ZERO
    daily=[]
    d=date.fromisoformat(first)
    while d<=date.fromisoformat(last):
        k=d.isoformat()
        vals=by_day[k]
        firm_balance+=vals["firm_in"]-vals["out"]
        all_balance+=vals["firm_in"]+vals["forecast_in"]-vals["out"]
        min_firm=min(min_firm,firm_balance)
        min_all=min(min_all,all_balance)
        daily.append({"date":k,"firm_in":vals["firm_in"],"forecast_in":vals["forecast_in"],"out":vals["out"],
                      "known_net_firm":firm_balance,"known_net_with_forecast":all_balance,
                      "firm_cash_balance":opening+firm_balance if opening is not None and not missing_primary else None,
                      "cash_balance_with_forecast":opening+all_balance if opening is not None and not missing else None})
        d+=ONE
    return {"events":sorted(events,key=lambda r:(r["date"],r["kind"],r["id"])),"daily":daily,"missing":missing,
            "primary_complete":not missing_primary,"forecast_complete":not missing,
            "firm_receipts":sum((r["firm_in"] for r in daily),ZERO) if not missing_primary else None,
            "forecast_receipts":sum((r["forecast_in"] for r in daily),ZERO) if not missing else None,
            "payments":sum((r["out"] for r in daily),ZERO) if not missing_primary else None,
            "net_firm":firm_balance if not missing_primary else None,
            "net_with_forecast":all_balance if not missing else None,
            "minimum_opening_funding_firm":-min_firm if not missing_primary else None,
            "additional_funding_firm":max(ZERO,-min_firm-opening) if opening is not None and not missing_primary else None,
            "after_horizon":{"firm_in":tails["firm_in"] if not missing_primary else None,"forecast_in":tails["forecast_in"] if not missing else None,"out":tails["out"] if not missing_primary else None}}

def evaluate(data,params,raw):
    policy=inputs(raw,data["snapshot"])
    if policy is None:
        return None
    cases={k:cash_scenario(data["snapshot"],v,params,policy) for k,v in data["analysis"]["screens"].items()}
    a,b=cases["new_purchases_only"],cases["negotiation_and_residual_new"]
    delta={k:None if a[k] is None or b[k] is None else b[k]-a[k] for k in ("net_firm","net_with_forecast","payments","minimum_opening_funding_firm")}
    return {"source":policy["source"],"opening_cash":policy["opening_cash"],"historical":policy["historical"],"scenarios":cases,"change_vs_buy_only":delta,
            "limitations":["Fluxo operacional parcial e hipotético, não é saldo bancário ou orçamento de tesouraria completo.",
                           "Recebimentos de compra + prazo por SKU e atendimento de demanda + prazo por SKU; não são datas reais de nota/título.",
                           "Pedidos firmes e previsão separados; atendimento FIFO por vencimento, pedido antes de previsão na mesma data original.",
                           "Conversão desembolsável por unidade no início de OP + prazo, excluindo materiais comprados e custos não caixa.",
                           "Títulos de abertura precisam ser conciliados e não duplicar compras/vendas ainda não faturadas; demais fluxos corporativos não modelados.",
                           "Sem impostos, parcelamento, inadimplência, feriados bancários, frete específico, investimentos ou financiamento.",
                           "CCC histórico usa médias contábeis e fluxos do mesmo período; não inferido de saldos projetados ou prazo cadastral."] }
