"""Read mapped fiscal projections from the same operational snapshot.

Logical views intentionally encode already-homologated semantics; they are
not assumed to be native Protheus tables or universal physical joins.
"""
import sqlite3
from contextlib import closing
from pathlib import Path
from normalizer import Reader,require,text,day
from fiscal_reconciliation import reconcile,iso

FIELDS={
    "MVP_FISCAL_ORDER":("KIND","ORDER_ID","SKU","UNIT","ORDERED_QTY","CANCELLED_QTY","SOURCE"),
    "MVP_FISCAL_LINE":("INVOICE_ID","KIND","ISSUED","INVOICE_SOURCE","LINE_ID","SKU","UNIT","QUANTITY","ORDER_ID","UNLINKED_REASON","SETTLEMENT_AMOUNT","SOURCE"),
    "MVP_FISCAL_TITLE":("TITLE_ID","INVOICE_ID","INSTALLMENT","DIRECTION","FACE_AMOUNT","SETTLED_AMOUNT","REDUCTIONS_AMOUNT","EXPECTED_DATE","SOURCE")
}

def config(profile):
    raw=profile.get("fiscal_extract")
    if raw is None:
        return None
    require(isinstance(raw,dict) and set(raw)=={"source","complete_scope_attested","date_format"},"Política de extração fiscal incompleta")
    require(raw["complete_scope_attested"] is True and raw["date_format"] in ("ISO","YYYYMMDD"),"Cobertura fiscal ou formato de data não homologado")
    return {"source":text(raw["source"],"Fonte das projeções fiscais"),"date_format":raw["date_format"]}

def requirements(profile):
    return {k:set(v) for k,v in FIELDS.items()} if config(profile) is not None else {}

def read(profile,database,snapshot):
    cfg=config(profile)
    require(cfg is not None,"Extração fiscal não habilitada")
    path=Path(database).resolve()
    require(path.is_file(),"Banco de origem inexistente")
    require(profile["company_id"]==snapshot["company_id"] and profile["snapshot_date"]==snapshot["snapshot_date"],"Escopo fiscal divergente")
    def nullable(v):
        require(isinstance(v,str),"Campo fiscal opcional deve ser texto ou branco")
        return v.strip() or None
    def date_value(v,optional=False):
        if optional and nullable(v) is None:
            return None
        return day(v,"Data fiscal").isoformat() if cfg["date_format"]=="YYYYMMDD" else iso(v)
    with closing(sqlite3.connect(path.as_uri()+"?mode=ro",uri=True)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        reader=Reader(db,profile)
        require(not (set(FIELDS)&set(reader.converter.tables)),"Projeções fiscais já devem fornecer unidade canônica")
        rows={k:reader.rows(k,v) for k,v in FIELDS.items()}
        audit=dict(reader.audit)
    orders=[]
    for x in rows["MVP_FISCAL_ORDER"]:
        orders.append({"kind":text(x["KIND"],"Natureza"),"id":text(x["ORDER_ID"],"Pedido/item"),"sku":text(x["SKU"],"SKU"),"unit":text(x["UNIT"],"UM"),
                       "ordered_quantity":str(x["ORDERED_QTY"]),"cancelled_quantity":str(x["CANCELLED_QTY"]),"source":text(x["SOURCE"],"Fonte")})
    invoices={}
    for x in rows["MVP_FISCAL_LINE"]:
        ref=text(x["INVOICE_ID"],"Identidade fiscal")
        header={"id":ref,"kind":text(x["KIND"],"Natureza"),"issued":date_value(x["ISSUED"]),"source":text(x["INVOICE_SOURCE"],"Fonte nota")}
        if ref not in invoices:
            invoices[ref]={**header,"lines":[]}
        else:
            require(all(invoices[ref][k]==v for k,v in header.items()),"Cabeçalho fiscal divergente entre itens: "+ref)
        invoices[ref]["lines"].append({"id":text(x["LINE_ID"],"Item"),"sku":text(x["SKU"],"SKU"),"unit":text(x["UNIT"],"UM"),
                                      "quantity":str(x["QUANTITY"]),"order_id":nullable(x["ORDER_ID"]),"unlinked_reason":nullable(x["UNLINKED_REASON"]),
                                      "settlement_amount":str(x["SETTLEMENT_AMOUNT"]),"source":text(x["SOURCE"],"Fonte item")})
    titles=[]
    for x in rows["MVP_FISCAL_TITLE"]:
        titles.append({"id":text(x["TITLE_ID"],"Título"),"invoice_id":text(x["INVOICE_ID"],"Nota"),"installment":text(x["INSTALLMENT"],"Parcela"),
                       "direction":text(x["DIRECTION"],"Sentido"),"face_amount":str(x["FACE_AMOUNT"]),"settled_amount":str(x["SETTLED_AMOUNT"]),
                       "reductions_amount":str(x["REDUCTIONS_AMOUNT"]),"expected_date":date_value(x["EXPECTED_DATE"],True),"source":text(x["SOURCE"],"Fonte título")})
    for invoice in invoices.values():
        invoice["lines"].sort(key=lambda x:x["id"])
    raw={"company_id":snapshot["company_id"],"as_of":snapshot["snapshot_date"],"currency":"BRL","source":cfg["source"],"complete_scope_attested":True,
         "orders":sorted(orders,key=lambda x:(x["kind"],x["id"])),"invoices":[invoices[k] for k in sorted(invoices)],"titles":sorted(titles,key=lambda x:x["id"])}
    report=reconcile(snapshot,raw)
    return raw,report,audit
