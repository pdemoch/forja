"""Daily statistical demand proposals with temporal holdout and explicit coverage.

Read-only. No automatic update of forecast, safety stock or firm orders.
"""
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,qty,text

ZERO=Decimal(0)
ONE=timedelta(days=1)
METHODS=("naive","seasonal_7","mean_7","mean_28")

def iso(x):
    require(isinstance(x,str),"Data de demanda inválida")
    try:
        d=date.fromisoformat(x)
    except ValueError:
        require(False,"Data de demanda inválida")
    require(d.isoformat()==x,"Use AAAA-MM-DD")
    return d

def predict(history,method,horizon):
    require(method in METHODS and len(history)>=28 and type(horizon) is int and 1<=horizon<=90,"Modelo ou janela inválida")
    h=list(history)
    out=[]
    for _ in range(horizon):
        if method=="naive":
            value=h[-1]
        elif method=="seasonal_7":
            value=h[-7]
        else:
            n=7 if method=="mean_7" else 28
            value=sum(h[-n:],ZERO)/n
        out.append(value)
        h.append(value)
    return out

def metrics(actual,forecast):
    require(len(actual)==len(forecast) and bool(actual),"Séries incompatíveis")
    total=sum(actual,ZERO)
    error=sum((f-a for a,f in zip(actual,forecast)),ZERO)
    absolute=sum((abs(f-a) for a,f in zip(actual,forecast)),ZERO)
    return {"actual":total,"forecast":sum(forecast,ZERO),"absolute_error":absolute,"mae":absolute/len(actual),
            "wmape":None if not total else absolute/total,"bias":None if not total else error/total,"signed_error":error}

def score(values,horizon,windows,method):
    # All origins are strictly earlier than the respective evaluation target.
    # The last horizon is held out and never used in model selection.
    actual=[];forecast=[]
    for end in range(len(values)-windows*horizon,len(values),horizon):
        actual.extend(values[end:end+horizon])
        forecast.extend(predict(values[:end],method,horizon))
    return metrics(actual,forecast)

def evaluate(snapshot,raw):
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","source","history_complete_attested","demand_basis","horizon_days","calibration_windows","items"},"Contrato de demanda incompleto")
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"],"Escopo da demanda divergente")
    require(raw["history_complete_attested"] is True,"Declare cobertura dos dias, inclusive zeros")
    require(raw["demand_basis"]=="unconstrained_demand","Não trate faturamento limitado por ruptura como demanda irrestrita")
    source=text(raw["source"],"Fonte histórica")
    first=iso(snapshot["snapshot_date"]);last=iso(snapshot["horizon_end"])
    h=raw["horizon_days"];w=raw["calibration_windows"]
    require(type(h) is int and 1<=h<=min(90,(last-first).days+1) and type(w) is int and 2<=w<=12,"Horizonte ou janelas inválidos")
    require(isinstance(raw["items"],dict) and 1<=len(raw["items"])<=10000,"Escopo de SKUs inválido")
    products=snapshot["data"]["products"]
    rows={}
    for sku,item in sorted(raw["items"].items()):
        require(sku in products and products[sku]["kind"]=="finished" and products[sku]["planning_enabled"],"SKU não elegível para previsão: "+sku)
        require(isinstance(item,dict) and set(item)=={"unit","history","source"} and item["unit"]==products[sku]["unit"],"Histórico/UM inválido: "+sku)
        origin=text(item["source"],"Fonte SKU")
        series=item["history"]
        require(isinstance(series,list) and 28+(w+1)*h<=len(series)<=3650,"Histórico insuficiente ou excede limite: "+sku)
        actual={}
        for x in series:
            require(isinstance(x,dict) and set(x)=={"date","quantity"},"Observação incompleta")
            d=iso(x["date"])
            require(d<first and d not in actual,"Histórico futuro ou duplicado: "+sku)
            actual[d]=qty(x["quantity"],"Demanda observada")
        dates=sorted(actual)
        require(dates[-1]==first-ONE and all(b-a==ONE for a,b in zip(dates,dates[1:])),"Histórico deve ser diário, contínuo e fechar na véspera: "+sku)
        v=[actual[d] for d in dates]
        training=v[:-h]
        calibration={m:score(training,h,w,m) for m in METHODS}
        selected=min(METHODS,key=lambda m:(calibration[m]["mae"],METHODS.index(m)))
        baseline=metrics(v[-h:],predict(training,"naive",h))
        holdout=metrics(v[-h:],predict(training,selected,h))
        forecast=predict(v,selected,h)
        # FVA percentage points in WMAPE, positive means error reduction.
        fva=None if baseline["wmape"] is None else (baseline["wmape"]-holdout["wmape"])*100
        rows[sku]={"unit":item["unit"],"source":origin,"history_days":len(v),"history_start":dates[0].isoformat(),"history_end":dates[-1].isoformat(),
                   "selected_method":selected,"calibration":calibration,"holdout_start":dates[-h].isoformat(),"holdout_end":dates[-1].isoformat(),
                   "holdout":holdout,"baseline_holdout":baseline,"fva_wmape_pp":fva,
                   "forecast":[{"sku":sku,"due":(first+i*ONE).isoformat(),"quantity":q} for i,q in enumerate(forecast)]}
    return {"company_id":snapshot["company_id"],"as_of":snapshot["snapshot_date"],"horizon_end":snapshot["horizon_end"],
            "profile_hash":snapshot["profile_hash"],"source":source,"strategy":snapshot["planning_strategy"],"items":rows,
            "limitations":["Demanda histórica irrestrita declarada; não extrai vendas ou estima demanda perdida automaticamente.",
                           "Quatro modelos simples; calibração temporal e teste final separado; FVA contra naive, não contra plano comercial.",
                           "WMAPE e BIAS indefinidos quando demanda observada soma zero; nenhum total entre UMs diferentes.",
                           "Previsões são propostas não aprovadas; não substituem pedido firme, não geram OP ou PC no ERP."]}

def preview_entries(snapshot,report,reason):
    """Explicit local complement preview for a freshly calculated report."""
    require(all(report[k]==snapshot[k] for k in ("company_id","profile_hash")) and report["as_of"]==snapshot["snapshot_date"] and report["horizon_end"]==snapshot["horizon_end"] and report["strategy"]==snapshot["planning_strategy"],"Relatório de demanda de outro contexto")
    reason=text(reason,"Motivo da prévia")
    require(len(reason)<=300,"Motivo excede limite")
    out=[]
    for sku,item in sorted(report["items"].items()):
        require(sku in snapshot["data"]["products"] and item["unit"]==snapshot["data"]["products"][sku]["unit"],"SKU/UM de previsão divergente")
        seen=set()
        for x in item["forecast"]:
            d=iso(x["due"]).isoformat()
            require(x["sku"]==sku and snapshot["snapshot_date"]<=d<=snapshot["horizon_end"] and d not in seen,"Linha de previsão inválida")
            seen.add(d)
            out.append({"kind":"forecast","item":sku,"day":d,"value":qty(x["quantity"],"Previsão"),"reason":reason})
    return out
