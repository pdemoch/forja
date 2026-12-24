"""Independent lot-level economic scenario laboratory. No ERP writes."""
import argparse
import json
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal
from pathlib import Path
from normalizer import ConfigurationError,require,qty,text
from procurement import lot_quantity

ZERO=Decimal(0)
ONE=timedelta(days=1)

def day(value):
    d=date.fromisoformat(value)
    require(d.isoformat()==value,"Data deve estar em ISO AAAA-MM-DD")
    return d

def fields(row,names,label):
    require(isinstance(row,dict) and set(row)==set(names.split()),label+": contrato incompleto ou campo desconhecido")

def positive(x,label):
    return qty(x,label,Decimal("0.000000001"))

def clean(raw):
    fields(raw,"id company sku unit as_of end source opening_lots demands options holding_unit_day","Estudo")
    first,last=day(raw["as_of"]),day(raw["end"])
    require(0<=(last-first).days<=365,"Horizonte inválido")
    c={k:text(raw[k],k) for k in ("id","company","sku","unit","source")}
    c.update(first=first,last=last,holding=qty(raw["holding_unit_day"],"Armazenagem por unidade/dia"))
    require(all(isinstance(raw[k],list) for k in ("opening_lots","demands","options")),"Listas inválidas")
    lots=[]
    seen=set()
    for x in raw["opening_lots"]:
        fields(x,"id quantity expiry unit_cost disposal_unit_cost quality","Lote inicial")
        ref=text(x["id"],"Lote")
        require(ref not in seen,"Lote inicial duplicado")
        seen.add(ref)
        require(x["quality"] in ("released","blocked"),"Qualidade não homologada")
        lots.append({"id":ref,"quantity":positive(x["quantity"],"Saldo"),"expiry":day(x["expiry"]),
                     "unit_cost":qty(x["unit_cost"],"Custo"),"disposal":qty(x["disposal_unit_cost"],"Descarte"),"quality":x["quality"]})
    demands=[]
    seen_d=set()
    for x in raw["demands"]:
        fields(x,"id due quantity kind must_serve min_remaining_days contribution_before_item_unit unserved_penalty_unit","Demanda")
        ref=text(x["id"],"Demanda")
        require(ref not in seen_d,"Demanda duplicada")
        seen_d.add(ref)
        due=day(x["due"])
        require(first<=due<=last,"Demanda fora do horizonte")
        require(x["kind"] in ("firm","forecast") and type(x["must_serve"]) is bool,"Tipo de demanda inválido")
        require(not x["must_serve"] or x["kind"]=="firm","Previsão não é compromisso obrigatório")
        shelf=x["min_remaining_days"]
        require(type(shelf) is int and 0<=shelf<=3650,"Validade residual inválida")
        penalty=qty(x["unserved_penalty_unit"],"Penalidade")
        require(x["kind"]=="firm" or penalty==ZERO,"Não presumir multa sobre previsão")
        demands.append({"id":ref,"due":due,"quantity":positive(x["quantity"],"Demanda"),"kind":x["kind"],"must_serve":x["must_serve"],
                        "shelf":shelf,"contribution":qty(x["contribution_before_item_unit"],"Contribuição antes do item"),"penalty":penalty})
    options=[]
    ids={"no_action"}
    for x in raw["options"]:
        fields(x,"id kind supplier_or_resource minimum_lot lot_multiple max_quantity fixed_cost deliveries source","Alternativa")
        ref=text(x["id"],"Alternativa")
        require(ref not in ids,"Alternativa duplicada")
        ids.add(ref)
        require(x["kind"] in ("purchase","manufacture"),"Tipo de alternativa inválido")
        minimum=qty(x["minimum_lot"],"Lote mínimo")
        multiple=positive(x["lot_multiple"],"Múltiplo")
        capacity=positive(x["max_quantity"],"Limite disponível")
        require(isinstance(x["deliveries"],list) and bool(x["deliveries"]),"Entregas ausentes")
        deliveries=[]
        lot_ids=set(seen)
        for y in x["deliveries"]:
            fields(y,"id quantity release arrival earliest_arrival expiry unit_cost disposal_unit_cost","Entrega")
            lot_id=text(y["id"],"Lote novo")
            require(lot_id not in lot_ids,"Lote duplicado")
            lot_ids.add(lot_id)
            q=positive(y["quantity"],"Quantidade")
            require(q==lot_quantity(q,{"minimum_lot":minimum,"lot_multiple":multiple}),"Entrega viola lote mínimo ou múltiplo")
            release,arrival,earliest,expiry=(day(y[k]) for k in ("release","arrival","earliest_arrival","expiry"))
            require(first<=release<=earliest<=arrival<=last and expiry>=arrival,"Datas incompatíveis com corte, prazo ou validade")
            deliveries.append({"id":lot_id,"quantity":q,"release":release,"arrival":arrival,"expiry":expiry,
                               "unit_cost":qty(y["unit_cost"],"Custo total unitário do item"),"disposal":qty(y["disposal_unit_cost"],"Custo de descarte"),"quality":"released"})
        require(sum((y["quantity"] for y in deliveries),ZERO)<=capacity,"Alternativa excede limite disponível")
        options.append({"id":ref,"kind":x["kind"],"supplier_or_resource":text(x["supplier_or_resource"],"Fornecedor/recurso"),
                        "fixed_cost":qty(x["fixed_cost"],"Custo fixo incremental"),"deliveries":deliveries,
                        "minimum_lot":minimum,"lot_multiple":multiple,"source":text(x["source"],"Fonte")})
    c.update(lots=lots,demands=demands,options=[{"id":"no_action","kind":"none","supplier_or_resource":"—","fixed_cost":ZERO,"deliveries":[],"source":"Não contratar novo lote"}]+options)
    return c

def simulate(c,option,include_forecast):
    lots=[{**x,"remaining":x["quantity"],"origin":"opening"} for x in c["lots"] if x["quality"]=="released"]
    blocked=sum((x["quantity"] for x in c["lots"] if x["quality"]=="blocked"),ZERO)
    arrivals=defaultdict(list)
    for x in option["deliveries"]:
        arrivals[x["arrival"]].append({**x,"remaining":x["quantity"],"origin":"new"})
    demand=defaultdict(list)
    for x in c["demands"]:
        if include_forecast or x["kind"]=="firm":
            demand[x["due"]].append(x)
    served=defaultdict(lambda:ZERO)
    unserved=defaultdict(lambda:ZERO)
    expired=defaultdict(lambda:ZERO)
    consumed_cost=expiry_cost=disposal_cost=contribution=penalty=holding=mandatory=ZERO
    consumption=[]
    writeoffs=[]
    shortages=[]
    daily=[]
    d=c["first"]
    while d<=c["last"]:
        lots.extend(arrivals[d])
        for lot in lots:
            if lot["expiry"]<d and lot["remaining"]:
                q=lot["remaining"]
                expired[lot["origin"]]+=q
                expiry_cost+=q*lot["unit_cost"]
                disposal_cost+=q*lot["disposal"]
                writeoffs.append({"lot":lot["id"],"date":d.isoformat(),"quantity":q,"book_cost":q*lot["unit_cost"],"disposal_cost":q*lot["disposal"],"origin":lot["origin"]})
                lot["remaining"]=ZERO
        for req in sorted(demand[d],key=lambda x:(not x["must_serve"],x["kind"]!="firm",-x["shelf"],x["id"])):
            left=req["quantity"]
            for lot in sorted(lots,key=lambda x:(x["expiry"],x["id"])):
                if not left:
                    break
                if not lot["remaining"] or (lot["expiry"]-d).days<req["shelf"]:
                    continue
                q=min(left,lot["remaining"])
                lot["remaining"]-=q
                left-=q
                consumed_cost+=q*lot["unit_cost"]
                consumption.append({"demand":req["id"],"lot":lot["id"],"date":d.isoformat(),"quantity":q,"origin":lot["origin"]})
            used=req["quantity"]-left
            served[req["kind"]]+=used
            unserved[req["kind"]]+=left
            contribution+=used*req["contribution"]
            penalty+=left*req["penalty"]
            if left:
                shortages.append({"id":req["id"],"kind":req["kind"],"date":d.isoformat(),"quantity":left,"must_serve":req["must_serve"]})
                if req["must_serve"]:
                    mandatory+=left
        balance=sum((x["remaining"] for x in lots),ZERO)
        holding+=balance*c["holding"]
        daily.append({"date":d.isoformat(),"eligible_stock":balance,"blocked_stock":blocked})
        d+=ONE
    received=sum((x["quantity"] for x in option["deliveries"]),ZERO)
    new_spend=sum((x["quantity"]*x["unit_cost"] for x in option["deliveries"]),ZERO)+option["fixed_cost"]
    end_qty=sum((x["remaining"] for x in lots),ZERO)
    end_value=sum((x["remaining"]*x["unit_cost"] for x in lots),ZERO)
    opening=sum((x["quantity"] for x in c["lots"] if x["quality"]=="released"),ZERO)
    require(opening+received==sum(served.values(),ZERO)+sum(expired.values(),ZERO)+end_qty,"Falha na conservação física")
    result=contribution-consumed_cost-expiry_cost-disposal_cost-penalty-holding-option["fixed_cost"]
    return {"id":option["id"],"kind":option["kind"],"supplier_or_resource":option["supplier_or_resource"],"source":option["source"],
            "received":received,"served_firm":served["firm"],"served_forecast":served["forecast"],"unserved_firm":unserved["firm"],"unserved_forecast":unserved["forecast"],
            "mandatory_unserved":mandatory,"eligible":mandatory==ZERO,"expired_opening":expired["opening"],"expired_new":expired["new"],
            "contribution_before_item":contribution,"consumed_cost":consumed_cost,"expiry_book_cost":expiry_cost,"disposal_cost":disposal_cost,
            "penalty":penalty,"holding_cost":holding,"fixed_cost":option["fixed_cost"],"new_commitment_reference":new_spend,
            "ending_qty":end_qty,"ending_book_value":end_value,"blocked_qty":blocked,"economic_result":result,
            "ending_lots":[{"lot":x["id"],"quantity":x["remaining"],"expiry":x["expiry"].isoformat(),"book_value":x["remaining"]*x["unit_cost"]} for x in lots if x["remaining"]],
            "daily":daily,"consumption":consumption,"writeoffs":writeoffs,"shortages":shortages}

def evaluate(raw):
    c=clean(raw)
    views={}
    for name,forecast in (("firm_only",False),("with_forecast",True)):
        rows=[simulate(c,o,forecast) for o in c["options"]]
        baseline=rows[0]["economic_result"]
        for r in rows:
            r["delta_vs_no_action"]=r["economic_result"]-baseline
        eligible=[r for r in rows if r["eligible"]]
        best=max((r["economic_result"] for r in eligible),default=None)
        views[name]={"alternatives":rows,"best_ids":[r["id"] for r in eligible if r["economic_result"]==best],
                     "status":"comparison_available" if eligible else "no_option_meets_mandatory_service"}
    return {"id":c["id"],"company":c["company"],"sku":c["sku"],"unit":c["unit"],"source":c["source"],
            "as_of":c["first"].isoformat(),"end":c["last"].isoformat(),"views":views,
            "limitations":["Estudo isolado de um SKU; não é autorização de compra, produção, descarte ou violação de contrato.",
                           "FEFO entre lotes liberados elegíveis; demanda não atendida no dia não é reprogramada. Previsão é sensibilidade.",
                           "Contribuição antes do item exclui seu custo e inclui os demais custos; para insumo, atribuição incremental homologada, sem duplicar níveis.",
                           "Resultado = contribuição atendida menos consumo, vencimento, descarte, armazenagem, multa independente e custo fixo.",
                           "Saldo final permanece ativo de referência; compromisso novo não é pagamento nem dedução adicional do resultado.",
                           "MOQ por entrega; datas e capacidade são premissas, não verificadas contra MRP/APS. Sem otimização global ou retorno real."]}

def show(r):
    from financial import money
    print("\nFORJA | TRADE-OFF DE LOTES |",r["company"],"|",r["sku"],"|",r["id"],"|",r["as_of"],"a",r["end"])
    print("Fonte:",r["source"])
    for name,v in r["views"].items():
        print(name,"| melhores resultados condicionais:",", ".join(v["best_ids"]) or "Nenhuma alternativa atende compromisso obrigatório")
        for x in v["alternatives"]:
            print(x["id"],"| novo:",x["received"],r["unit"],"| falta firme:",x["unserved_firm"],"| falta previsão:",x["unserved_forecast"],
                  "| vencido:",x["expired_new"]+x["expired_opening"],"| baixa:",money(x["expiry_book_cost"]),"| descarte:",money(x["disposal_cost"]),
                  "| compromisso novo:",money(x["new_commitment_reference"]),"| saldo final:",x["ending_qty"],"| resultado:",money(x["economic_result"]),
                  "| vs não agir:",money(x["delta_vs_no_action"]),"| serviço obrigatório:", "OK" if x["eligible"] else "NÃO ATENDE")
    for line in r["limitations"]:
        print("-",line)

def main():
    p=argparse.ArgumentParser(description="FORJA — laboratório de lote mínimo e descarte")
    sub=p.add_subparsers(dest="mode",required=True)
    demo=sub.add_parser("demo")
    demo.add_argument("--caso")
    real=sub.add_parser("avaliar")
    real.add_argument("--dados",type=Path,required=True)
    a=p.parse_args()
    try:
        if a.mode=="demo":
            from industrial_cases import cases
            selected=[x for x in cases() if a.caso is None or x["id"]==a.caso]
            require(bool(selected),"Caso desconhecido")
            for x in selected:
                show(evaluate(x))
        else:
            show(evaluate(json.loads(a.dados.read_text(encoding="utf-8"))))
    except (ConfigurationError,ValueError,TypeError,KeyError,OSError) as exc:
        p.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
