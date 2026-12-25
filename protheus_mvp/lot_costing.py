"""Projected valuation of the finite screen's FEFO movement trace.

Not an accounting ledger or full manufacturing cost roll-up. Monetary
rates are frozen at lot entry, never inferred from a later supplier quote.
"""
from decimal import Decimal
from normalizer import require,qty,text

ZERO=Decimal(0)
TOTALS=("opening","receipts","consumed","expired","ending")

def clean(snapshot,raw):
    if raw is None:
        return None
    require(isinstance(raw,dict) and set(raw)=={"source","opening_lots","production"},"Política de custeio por lote inválida")
    data=snapshot["data"]
    control=data.get("lot_control",{})
    tracked=control.get("policy",{})
    require(bool(tracked),"Custeio por lote exige controle de lotes")
    require(isinstance(raw["opening_lots"],dict) and isinstance(raw["production"],dict),"Cadastros de custo inválidos")
    known={(sku,x["id"]) for sku,rows in control["opening"].items() for x in rows}
    known.update((x["sku"],x["id"]) for x in control["exclusions"])
    def rate(sku,x):
        require(sku in tracked and isinstance(x,dict) and set(x)=={"unit","unit_cost","source"},"Custo de lote inválido: "+sku)
        require(x["unit"]==data["products"][sku]["unit"],"Unidade de custo divergente: "+sku)
        return {"rate":qty(x["unit_cost"],"Custo por unidade base"),"source":text(x["source"],"Origem do custo")}
    opening={}
    for sku,rows in raw["opening_lots"].items():
        require(sku in tracked and isinstance(rows,dict),"Custos de abertura inválidos")
        for ref,x in rows.items():
            require((sku,ref) in known,"Custo referencia lote desconhecido: "+sku+"/"+ref)
            opening[sku,ref]=rate(sku,x)
    prod={}
    for sku,x in raw["production"].items():
        require(sku in tracked and data["products"][sku]["kind"] in ("finished","intermediate"),"Custo de produção exige SKU fabricado e rastreado")
        prod[sku]=rate(sku,x)
    return {"source":text(raw["source"],"Fonte da política"),"opening":opening,"production":prod}

def value(snapshot,screen,params,policy,new_terms,document_terms=None,recovery=None):
    require(not screen.get("recovery_actions") or recovery is not None,"Recuperação de qualidade exige valoração financeira específica")
    data=snapshot["data"]
    tracked=data["lot_control"]["policy"]
    first,last=snapshot["snapshot_date"],snapshot["horizon_end"]
    require(set(screen.get("lot_events",{}))==set(tracked) and set(screen.get("lot_ending",{}))==set(tracked),"Trilha de lotes incompleta")
    expected={}
    def add(sku,origin,ref,q,when,price):
        if sku not in tracked or not first<=when<=last:
            return
        key=(sku,origin+"/"+ref)
        require(key not in expected,"Entrada de lote duplicada: "+str(key))
        expected[key]={"quantity":q,"date":when,"origin":origin,"price":price}
    def purchase_rate(sku):
        p=params.get(sku,{})
        return {"rate":p["purchase_unit_cost"],"source":p["source"]+" | referência da carteira"} if "purchase_unit_cost" in p else None
    def existing_rate(x):
        if document_terms is None:
            return purchase_rate(x["sku"])
        from document_finance import purchase
        return purchase(document_terms,x)
    for x in data["confirmed_receipts"]:
        add(x["sku"],"confirmed_receipts",x["id"],x["quantity"],x["due"],existing_rate(x))
    for x in screen["conditional_receipts"]:
        add(x["sku"],"conditional_receipts",x["id"],x["quantity"],x["due"],existing_rate(x))
    require(screen.get("transfer_receipts",[])==data.get("transfer_receipts",[]),"Transferência divergente no custeio")
    for x in screen.get("transfer_receipts",[]):
        add(x["sku"],"transfer_receipts",x["id"],x["quantity"],x["due"],policy.get("transfer_rates",{}).get(x["id"],policy["opening"].get((x["sku"],x["source_lot"]))))
    if recovery is not None:
        require(recovery["actions"]==screen.get("recovery_actions",[]),"Recuperação divergente no lote")
        # Reference ledger preserves the old material rate only. Full conversion
        # and cent-exact allocation belong to the industrial cost ledger.
        for x in recovery["rows"]:
            if x["quantity"]:
                add(x["sku"],"recovery_receipts",x["id"],x["quantity"],x["due"],{"rate":x["source_rate"],"source":x["source"]})
    for x in screen["purchase_scenario"]:
        if x["included"]:
            sku=x["sku"]
            t=new_terms.get(sku)
            rate={"rate":t["unit_cost"],"source":t["source"]+" | nova cotação"} if t is not None else purchase_rate(sku)
            add(sku,"new_purchase",x["id"],x["quantity"],x["conditional_arrival"],rate)
    for x in screen["orders"]:
        if x["status"]=="passes_fixed_date_screen":
            add(x["sku"],"production",x["id"],x["quantity"],x["finish"],policy["production"].get(x["sku"]))
    total={k:ZERO for k in TOTALS}
    missing=[]
    by_sku={}
    all_rows=[]
    seen_receipts=set()
    for sku in sorted(tracked):
        lots={}
        rows=[]
        amounts={k:ZERO for k in TOTALS}
        incomplete=set()
        def movement(kind,lot,q,when,ref=None):
            price=lot["price"]
            if price is None:
                if q:
                    incomplete.add(kind)
                    missing.append({"sku":sku,"lot":lot["lot"],"origin":lot["origin"],"type":kind,"quantity":q,"date":when})
                val=None
            else:
                val=q*price["rate"]
                amounts[kind]+=val
            rows.append({"type":kind,"sku":sku,"lot":lot["lot"],"origin":lot["origin"],"date":when,"ref":ref,
                         "quantity":q,"unit_cost":None if price is None else price["rate"],"value":val,
                         "source":None if price is None else price["source"]})
        for x in data["lot_control"]["opening"][sku]:
            ref=x["id"]
            require(ref not in lots,"Lote inicial duplicado")
            lot={"lot":ref,"origin":"opening","remaining":x["quantity"],"price":policy["opening"].get((sku,ref))}
            lots[ref]=lot
            movement("opening",lot,x["quantity"],first)
        previous=first
        for e in screen["lot_events"][sku]:
            q=e["quantity"]
            ref=e["lot"]
            when=e["date"]
            require(e["sku"]==sku and previous<=when<=last and q>ZERO,"Movimento de lote inválido")
            previous=when
            if e["type"]=="receipt":
                key=(sku,ref)
                x=expected.get(key)
                require(x is not None and ref not in lots and key not in seen_receipts and x["quantity"]==q and x["date"]==when and x["origin"]==e["origin"],"Recebimento não conciliado: "+str(key))
                seen_receipts.add(key)
                lot={"lot":ref,"origin":e["origin"],"remaining":q,"price":x["price"]}
                lots[ref]=lot
                movement("receipts",lot,q,when)
            else:
                require(e["type"] in ("consume","expiry") and ref in lots,"Saída de lote desconhecida")
                lot=lots[ref]
                require(lot["origin"]==e["origin"] and lot["remaining"]>=q,"Saída superior ao saldo ou origem divergente: "+ref)
                lot["remaining"]-=q
                movement("consumed" if e["type"]=="consume" else "expired",lot,q,when,e.get("ref"))
        ending={x["id"]:x["remaining"] for x in screen["lot_ending"][sku]}
        require(len(ending)==len(screen["lot_ending"][sku]) and ending=={k:x["remaining"] for k,x in lots.items() if x["remaining"]},"Saldo final por lote não conciliado: "+sku)
        require(sum(ending.values(),ZERO)==screen["inventory"][-1]["stock"][sku],"Saldo final agregado não conciliado: "+sku)
        for k,q in sorted(ending.items()):
            movement("ending",lots[k],q,last)
        # Known subset is conserved even if some lot prices were not supplied.
        require(amounts["opening"]+amounts["receipts"]==amounts["consumed"]+amounts["expired"]+amounts["ending"],"Conservação monetária falhou: "+sku)
        for k,v in amounts.items():
            total[k]+=v
        by_sku[sku]={"known_subtotal":amounts,"values":{k:None if k in incomplete else v for k,v in amounts.items()},"complete":not incomplete}
        all_rows.extend(rows)
    require(seen_receipts==set(expected),"Recebimentos esperados ausentes na trilha")
    unknown={x["type"] for x in missing}
    return {"source":policy["source"],"complete":not missing,"values":{k:None if k in unknown else v for k,v in total.items()},
            "known_subtotal":total,"by_sku":by_sku,"missing":missing,"movements":all_rows,
            "limitations":["Somente SKUs rastreados; valor de referência projetado, não contabilização.",
                           "Custo do PC existente por referência de SKU, não por nota fiscal/item; produção por custo explícito da saída boa, sem roll-up de materiais/WIP.",
                           "Transferência mantém valor de origem; transporte e descarte são despesas separadas, sem capitalização.",
                           "Consumo inclui OP e atendimento comercial; não é CMV e não pode ser somado à contribuição ou aos custos de compra."]}

