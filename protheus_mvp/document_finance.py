"""Explicit projected financial conditions by original document/item.

Existing open purchase balances are unbilled quantities; opening titles are
already invoiced residuals. This distinction requires customer attestation.
No native field assumptions or actual invoice creation.
"""
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal,ROUND_HALF_UP
from normalizer import require,qty,text

ZERO=Decimal(0)
CENT=Decimal(".01")

def money(x):
    return x.quantize(CENT,rounding=ROUND_HALF_UP)

def installments(rows):
    require(isinstance(rows,list) and 1<=len(rows)<=60,"Parcelas inválidas")
    result=[]
    seen=set()
    for x in rows:
        require(isinstance(x,dict) and set(x)=={"days","basis_points"},"Parcela incompleta")
        days,bp=x["days"],x["basis_points"]
        require(type(days) is int and 0<=days<=3650 and days not in seen and type(bp) is int and 1<=bp<=10000,"Prazo ou percentual de parcela inválido")
        seen.add(days)
        result.append((days,bp))
    require(sum(bp for _,bp in result)==10000,"Parcelas devem somar 100%")
    return sorted(result)

def clean(snapshot,raw,manufacturing,cash):
    mapped=snapshot["data"].get("mapped_fiscal_status")
    if mapped is not None:
        require(mapped=="reconciled" and raw is not None,"Extração fiscal mapeada bloqueada ou financeiro por documento ausente")
        require("fiscal_reconciliation" not in raw,"Não misture extrato fiscal mapeado com extrato avulso")
    if raw is None:
        return None
    require(manufacturing is not None and cash is not None,"Financeiro por documento exige custeio industrial e caixa")
    require(isinstance(raw,dict) and {"company_id","as_of","currency","source","purchases","sales","opening_titles","unbilled_balances_attested"}<=set(raw)<={"company_id","as_of","currency","source","purchases","sales","opening_titles","unbilled_balances_attested","fiscal_reconciliation"},"Contrato financeiro por documento incompleto")
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"] and raw["currency"]=="BRL","Empresa/corte/moeda divergente")
    require(raw["unbilled_balances_attested"] is True,"Concilie saldos não faturados com títulos de abertura")
    data=snapshot["data"]
    purchases={x["id"]:x for x in data["confirmed_receipts"]+data["pending_purchases"]}
    sales={x["id"]:x for x in data["sales"]}
    require(len(purchases)==len(data["confirmed_receipts"])+len(data["pending_purchases"]) and len(sales)==len(data["sales"]),"Chave de documento ambígua")
    require(isinstance(raw["purchases"],dict) and set(raw["purchases"])==set(purchases),"Condições de PC devem cobrir a carteira aberta")
    require(isinstance(raw["sales"],dict) and set(raw["sales"])==set(sales) and set(manufacturing["prices"])==set(sales),"Condições e preços de PV devem cobrir a carteira aberta")
    pc={}
    pv={}
    for ref,x in raw["purchases"].items():
        row=purchases[ref]
        require(isinstance(x,dict) and {"sku","unit","unit_cost","installments","source"}<=set(x)<={"sku","unit","unit_cost","installments","source","payable_unit_amount"} and x["sku"]==row["sku"] and x["unit"]==data["products"][row["sku"]]["unit"],"PC/UM divergente: "+ref)
        rate=qty(x["unit_cost"],"Custo de aquisição por UM do PC")
        payable=qty(x["payable_unit_amount"],"Valor a pagar por UM do PC") if "payable_unit_amount" in x else rate
        pc[ref]={"sku":row["sku"],"quantity":row["quantity"],"rate":rate,"payable_rate":payable,"installments":installments(x["installments"]),"source":text(x["source"],"Fonte PC")}
    for ref,x in raw["sales"].items():
        row=sales[ref]
        require(isinstance(x,dict) and set(x)=={"sku","unit","installments","source"} and x["sku"]==row["sku"] and x["unit"]==data["products"][row["sku"]]["unit"],"PV/UM divergente: "+ref)
        p=manufacturing["prices"][ref]
        pv[ref]={"sku":row["sku"],"quantity":row["quantity"],"rate":p["rate"],"installments":installments(x["installments"]),"source":p["source"]+" | "+text(x["source"],"Fonte condição PV")}
    opening=cash["opening_events"]
    require(opening is not None and isinstance(raw["opening_titles"],dict) and set(raw["opening_titles"])=={x["id"] for x in opening},"Títulos de abertura sem conciliação documental")
    seen=set()
    for ref,x in raw["opening_titles"].items():
        require(isinstance(x,dict) and set(x)=={"document","installment","issued","source"},"Identidade de título incompleta")
        key=(text(x["document"],"Documento fiscal"),text(x["installment"],"Parcela"))
        require(key not in seen,"Parcela de abertura duplicada")
        seen.add(key)
        require(date.fromisoformat(x["issued"]).isoformat()<snapshot["snapshot_date"],"Título de abertura precisa preceder corte")
        text(x["source"],"Evidência título")
    fiscal=None
    if mapped is not None or "fiscal_reconciliation" in raw:
        from fiscal_reconciliation import reconcile,verify_opening
        fiscal=reconcile(snapshot,snapshot["data"]["mapped_fiscal_extract"] if mapped is not None else raw["fiscal_reconciliation"])
        verify_opening(fiscal,cash,raw["opening_titles"])
    return {"source":text(raw["source"],"Fonte conciliação"),"purchases":pc,"sales":pv,"opening_titles":raw["opening_titles"],"fiscal_reconciliation":fiscal}

def purchase(terms,row):
    ref=row.get("order_id",row["id"])
    p=terms["purchases"].get(ref)
    require(p is not None and p["sku"]==row["sku"] and ZERO<row["quantity"]<=p["quantity"],"PC sem condição ou saldo divergente: "+ref)
    return p

def sale(terms,row):
    p=terms["sales"].get(row["order_id"])
    require(p is not None and p["sku"]==row["sku"] and ZERO<row["quantity"]<=p["quantity"],"PV sem condição ou saldo divergente")
    return p

def validate_allocations(terms,rows):
    allocated=defaultdict(lambda:ZERO)
    seen=set()
    for x in rows:
        p=purchase(terms,x)
        require(x["id"] not in seen,"Alocação de PC duplicada")
        seen.add(x["id"])
        ref=x.get("order_id",x["id"])
        allocated[ref]+=x["quantity"]
        require(allocated[ref]<=p["quantity"],"Alocação excede saldo documental: "+ref)

def events(kind,row,p,when,direction):
    amount=money(row["quantity"]*(p.get("payable_rate",p["rate"]) if direction=="out" else p["rate"]))
    remaining=amount
    result=[]
    # Allocate by cumulative percentages to conserve cents and never generate
    # a negative final installment on tiny amounts.
    cumulative=0
    for i,(days,bp) in enumerate(p["installments"],1):
        cumulative+=bp
        target=money(amount*Decimal(cumulative)/10000)
        value=target-(amount-remaining)
        remaining-=value
        if value:
            result.append({"id":kind+"/"+row["id"]+"/"+when+"/installment/"+str(i),"document_id":row.get("order_id",row["id"]),"sku":row["sku"],"kind":kind,
                           "date":(date.fromisoformat(when)+timedelta(days=days)).isoformat(),"operational_date":when,"direction":direction,
                           "quantity":row["quantity"],"amount":value,"source":p["source"],"installment":i})
    require(remaining==ZERO,"Parcelas não conciliadas")
    return result
