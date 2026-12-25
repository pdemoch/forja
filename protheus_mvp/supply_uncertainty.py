"""Explicit empirical lead-time samples and weighted frozen-plan stress."""
from datetime import date
from decimal import Decimal
from normalizer import require, qty, text
from demand_forecast import iso
from stress_testing import evaluate as stress_evaluate, clean as clean_stress, SCENARIOS

ZERO=Decimal(0)
ONE=Decimal(1)

def lead_times(snapshot, raw):
    require(isinstance(raw,dict) and set(raw)=={"company_id","as_of","profile_hash","source","cohort_complete_attested","rows"},
            "Contrato de prazos incompleto")
    require(all(raw[k]==snapshot[k] for k in ("company_id","profile_hash")) and raw["as_of"]==snapshot["snapshot_date"],
            "Escopo do histórico de prazos divergente")
    require(raw["cohort_complete_attested"] is True,"Cobertura da coorte deve ser declarada")
    source=text(raw["source"],"Fonte dos prazos")
    cutoff=iso(raw["as_of"])
    require(isinstance(raw["rows"],list) and 1<=len(raw["rows"])<=50000,"Histórico de prazos inválido")
    products=snapshot["data"]["products"]
    groups={}; seen=set()
    for r in raw["rows"]:
        require(isinstance(r,dict) and set(r)=={"id","sku","supplier","dispatched","received","promised_days"},
                "Linha de prazo incompleta")
        key=text(r["id"],"Identidade do recebimento")
        require(key not in seen,"Recebimento duplicado")
        seen.add(key)
        sku=r["sku"]
        require(sku in products and products[sku]["kind"]=="raw","SKU de compra inválido")
        supplier=text(r["supplier"],"Fornecedor/loja")
        start=iso(r["dispatched"]); end=iso(r["received"])
        require(start<=end<cutoff,"Datas de trânsito inválidas ou ainda abertas")
        promised=r["promised_days"]
        require(type(promised) is int and 0<=promised<=3650,"Prazo prometido inválido")
        actual=(end-start).days
        groups.setdefault((sku,supplier),[]).append((actual,max(0,actual-promised)))
    rows=[]
    for (sku,supplier),v in sorted(groups.items()):
        n=len(v); actual=sorted(x[0] for x in v); delay=sorted(x[1] for x in v)
        # No extrapolation or reliable tail estimation for small samples.
        rank=(90*n+99)//100
        rows.append({"sku":sku,"supplier":supplier,"sample_count":n,"mean_days":Decimal(sum(actual))/n,
                     "late_count":sum(x>0 for x in delay),"observed_late_fraction":Decimal(sum(x>0 for x in delay))/n,
                     "p90_transit_days":actual[rank-1] if n>=10 else None,
                     "p90_positive_delay_days":delay[rank-1] if n>=10 else None})
    return {"company_id":raw["company_id"],"as_of":raw["as_of"],"profile_hash":raw["profile_hash"],"source":source,"groups":rows,
            "limitations":["Dias corridos entre expedição e recebimento completo; não é lead total SC→PC→entrega.",
                           "Apenas coorte declarada de recebimentos encerrados; atrasos ainda abertos não estão representados.",
                           "Frequências descritivas e P90 empírico, não previsão calibrada de atraso."]}

def weighted_risk(data, stress_raw, weights):
    require(isinstance(weights,dict) and set(weights)=={"source","probabilities"},"Contrato de pesos incompleto")
    source=text(weights["source"],"Origem dos pesos")
    require(isinstance(weights["probabilities"],dict),"Pesos inválidos")
    probabilities={k:qty(v,"Probabilidade hipotética") for k,v in weights["probabilities"].items()}
    _,shocks=clean_stress(data,stress_raw)
    ids=[x["id"] for x in shocks]
    require(len(ids)==len(set(ids)) and set(ids)==set(probabilities),"Pesos devem cobrir exatamente os cenários")
    require(sum(probabilities.values(),ZERO)==ONE and all(v>ZERO for v in probabilities.values()),"Pesos positivos devem somar 1")
    report=stress_evaluate(data,stress_raw)
    summary={}
    for name in SCENARIOS:
        cases=[(probabilities[x["id"]],x["screens"][name]) for x in report["cases"]]
        skus=sorted(cases[0][1]["backlog"])
        summary[name]={"by_sku":{sku:{
            "probability_end_backlog":sum((p for p,c in cases if c["backlog"][sku]["end_backlog"]>ZERO),ZERO),
            "expected_end_backlog":sum((p*c["backlog"][sku]["end_backlog"] for p,c in cases),ZERO),
            "expected_backlog_quantity_days":sum((p*c["backlog"][sku]["backlog_quantity_days"] for p,c in cases),ZERO),
            "unit":data["snapshot"]["data"]["products"][sku]["unit"]} for sku in skus},
            "probability_any_lost_passing_order":sum((p for p,c in cases if c["lost_passing_orders"]),ZERO),
            "probability_mandatory_violation":None if any(c["mandatory_service_eligible"] is None for _,c in cases) else
                sum((p for p,c in cases if not c["mandatory_service_eligible"]),ZERO)}
    return {"company_id":report["company"],"as_of":report["as_of"],"profile_hash":data["snapshot"]["profile_hash"],"source":source,
            "probabilities":probabilities,"scenarios":summary,"status":"conditional_assumptions",
            "limitations":["Probabilidades fornecidas pelo responsável para cenários mutuamente exclusivos e exaustivos; não estimadas pelo Forja.",
                           "Plano congelado; sem reotimização ou inferência de independência.",
                           "Risco condicional às hipóteses, não garantia, frequência futura ou perda financeira."]}
