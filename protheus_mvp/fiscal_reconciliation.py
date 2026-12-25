"""Reconcile normalized order balances, invoice lines and financial titles.

Amounts are BRL payable/receivable document values, not inventory valuation.
No native Protheus field assumptions, fiscal calculation or ERP postings.
"""
from collections import defaultdict
from datetime import date
from decimal import Decimal
from normalizer import require,qty,text

ZERO=Decimal(0)
CENT=Decimal(".01")
DIRECTIONS={"purchase":"out","sale":"in"}

def fields(row,names,label):
    require(isinstance(row,dict) and set(row)==set(names.split()),label+" incompleto")

def money(value,label):
    v=qty(value,label)
    require(v==v.quantize(CENT),label+": use centavos de BRL")
    return v

def iso(value):
    require(isinstance(value,str),"Data inválida")
    try:
        result=date.fromisoformat(value).isoformat()
    except ValueError:
        require(False,"Data inválida")
    require(result==value,"Use AAAA-MM-DD")
    return result

def reconcile(snapshot,raw):
    fields(raw,"company_id as_of currency source complete_scope_attested orders invoices titles","Extrato fiscal")
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"] and raw["currency"]=="BRL","Extrato fiscal de outro escopo")
    require(raw["complete_scope_attested"] is True,"Cobertura de pedidos, notas e títulos exige declaração")
    source=text(raw["source"],"Origem do extrato")
    cutoff=snapshot["snapshot_date"]
    data=snapshot["data"]
    products=data["products"]
    active={}
    for kind,rows in (("purchase",data["confirmed_receipts"]+data["pending_purchases"]),("sale",data["sales"])):
        for x in rows:
            key=(kind,x["id"])
            require(key not in active,"Pedido aberto duplicado")
            active[key]=x
    require(all(isinstance(raw[k],list) for k in ("orders","invoices","titles")),"Listas fiscais inválidas")
    orders={}
    for x in raw["orders"]:
        fields(x,"kind id sku unit ordered_quantity cancelled_quantity source","Controle de pedido")
        require(x["kind"] in DIRECTIONS,"Natureza de pedido inválida")
        key=(x["kind"],text(x["id"],"Pedido/item"))
        sku=x["sku"]
        require(key not in orders and sku in products and x["unit"]==products[sku]["unit"],"Pedido duplicado ou SKU/UM divergente")
        ordered=qty(x["ordered_quantity"],"Quantidade original",Decimal("0.000000001"))
        cancelled=qty(x["cancelled_quantity"],"Quantidade cancelada")
        require(cancelled<=ordered,"Cancelamento excede pedido")
        if key in active:
            require(active[key]["sku"]==sku,"SKU do pedido aberto divergente")
        orders[key]={"sku":sku,"unit":x["unit"],"ordered":ordered,"cancelled":cancelled,"source":text(x["source"],"Fonte pedido")}
    require(set(active)<=set(orders),"Carteira aberta sem controle documental")
    invoices={}
    billed=defaultdict(lambda:ZERO)
    seen_lines=set()
    for x in raw["invoices"]:
        fields(x,"id kind issued lines source","Nota fiscal")
        ref=text(x["id"],"Identidade fiscal completa")
        require(ref not in invoices and x["kind"] in DIRECTIONS,"Nota duplicada ou natureza inválida")
        issued=iso(x["issued"])
        require(issued<cutoff,"Nota fiscal no corte ou futuro")
        require(isinstance(x["lines"],list) and bool(x["lines"]),"Nota sem itens")
        total=ZERO
        lines=[]
        for y in x["lines"]:
            fields(y,"id sku unit quantity order_id unlinked_reason settlement_amount source","Item fiscal")
            key=(ref,text(y["id"],"Item fiscal"))
            sku=y["sku"]
            require(key not in seen_lines and sku in products and y["unit"]==products[sku]["unit"],"Item fiscal duplicado ou SKU/UM divergente")
            seen_lines.add(key)
            q=qty(y["quantity"],"Quantidade faturada",Decimal("0.000000001"))
            amount=money(y["settlement_amount"],"Valor financeiro do item")
            if y["order_id"] is None:
                text(y["unlinked_reason"],"Motivo de nota independente")
            else:
                order=(x["kind"],text(y["order_id"],"Pedido/item vinculado"))
                require(y["unlinked_reason"] is None and order in orders and orders[order]["sku"]==sku,"Vínculo fiscal desconhecido ou divergente")
                billed[order]+=q
            total+=amount
            lines.append({**y,"quantity":q,"settlement_amount":amount,"source":text(y["source"],"Fonte item fiscal")})
        invoices[ref]={"kind":x["kind"],"issued":issued,"amount":total,"lines":lines,"source":text(x["source"],"Fonte nota")}
    balances=[]
    for key,o in sorted(orders.items()):
        open_qty=active[key]["quantity"] if key in active else ZERO
        require(o["ordered"]==o["cancelled"]+billed[key]+open_qty,"Saldo não faturado diverge: "+key[0]+"/"+key[1])
        balances.append({"kind":key[0],"id":key[1],**o,"billed":billed[key],"unbilled":open_qty})
    seen=set()
    identities=set()
    allocated=defaultdict(lambda:ZERO)
    totals={d:{"face":ZERO,"paid":ZERO,"reductions":ZERO,"open":ZERO} for d in ("in","out")}
    opening=[]
    metadata={}
    for x in raw["titles"]:
        fields(x,"id invoice_id installment direction face_amount settled_amount reductions_amount expected_date source","Título")
        ref=text(x["id"],"Título")
        inv=x["invoice_id"]
        installment=text(x["installment"],"Parcela")
        require(ref not in seen and (inv,installment) not in identities and inv in invoices,"Título duplicado ou sem nota")
        seen.add(ref)
        identities.add((inv,installment))
        direction=x["direction"]
        require(direction==DIRECTIONS[invoices[inv]["kind"]],"Natureza do título divergente da nota")
        face=money(x["face_amount"],"Valor original")
        paid=money(x["settled_amount"],"Baixas até corte")
        reductions=money(x["reductions_amount"],"Abatimentos até corte")
        residual=face-paid-reductions
        require(face>ZERO and residual>=ZERO,"Saldo de título negativo ou valor original zero")
        allocated[inv]+=face
        for k,v in (("face",face),("paid",paid),("reductions",reductions),("open",residual)):
            totals[direction][k]+=v
        src=text(x["source"],"Fonte título e baixas")
        if residual:
            due=iso(x["expected_date"])
            require(due>=cutoff,"Título vencido exige nova data esperada")
            opening.append({"id":ref,"due":due,"direction":direction,"amount":residual,"source":src})
            metadata[ref]={"document":inv,"installment":installment,"issued":invoices[inv]["issued"],"source":src}
        else:
            require(x["expected_date"] is None,"Título quitado não gera data de caixa")
    for ref,x in invoices.items():
        require(allocated[ref]==x["amount"],"Valor da nota não concilia com parcelas: "+ref)
    return {"company_id":snapshot["company_id"],"as_of":cutoff,"source":source,"status":"normalized_extract_reconciled",
            "orders":balances,"invoices":len(invoices),"title_count":len(seen),"totals":totals,
            "opening_events":sorted(opening,key=lambda x:x["id"]),"opening_titles":metadata,
            "limitations":["Conciliação aritmética do extrato normalizado declarado completo; não comprova completude do ERP.",
                           "Notas e títulos devem refletir valores financeiros, não custo capitalizável. Baixas e abatimentos líquidos até corte exigem evidência.",
                           "Sem devolução fiscal, estorno, retenção tributária, adiantamento, multi-moeda, parcelamento entre notas ou NF sem SKU cadastrado. Não escrever ERP."]}

def verify_opening(report,cash,metadata):
    expected={x["id"]:(x["due"],x["direction"],x["amount"]) for x in report["opening_events"]}
    actual={x["id"]:(x["date"],x["direction"],x["amount"]) for x in cash["opening_events"]}
    require(len(actual)==len(cash["opening_events"]) and len(expected)==len(report["opening_events"]),"Identidade de título de abertura duplicada")
    require(expected==actual,"Títulos de abertura não conciliam com extrato fiscal")
    def identities(rows):
        return {k:(v["document"],v["installment"],v["issued"]) for k,v in rows.items()}
    require(identities(report["opening_titles"])==identities(metadata),"Identidade dos títulos de abertura divergente")
