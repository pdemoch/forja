"""Economic replay of quarantine recovery with explicit separate cash events."""
import copy
from datetime import date,timedelta
from decimal import Decimal
from normalizer import require,text,qty
import financial
import cashflow
import financial_advanced
from manufacturing_costing import money
from economic_portfolio import clean_policy,financial_axes,dominates
from quality_recovery import clean,alter,SCREENS
from supply_scenarios import evaluate as replay
from reschedule import no_worse

ZERO=Decimal(0)

def value(actions,lot_policy,payments):
    rows=[]
    events=[]
    for x in actions:
        p=lot_policy["opening"].get((x["sku"],x["lot"]))
        require(p is not None,"Custo do lote em quarentena ausente: "+x["lot"])
        require(x["sku"] in payments,"Condição de desembolso de recuperação ausente")
        terms=payments[x["sku"]]
        initial=money(x["input_quantity"]*p["rate"])
        conversion=money(x["conversion_cost"])
        disposal=money(x["disposal_cost"])
        # Explicit valuation assumption: split original lot value by physical
        # output; capitalize conversion on recovered units, or expense if none.
        good=money(initial*x["quantity"]/x["input_quantity"])
        recovered=good+conversion if x["quantity"] else ZERO
        scrap=initial+conversion-recovered
        require(initial+conversion==recovered+scrap,"Balanço de recuperação inválido")
        src=p["source"]+" | "+x["source"]+" | "+terms["source"]
        rows.append({**x,"source_rate":p["rate"],"input_value":initial,"conversion":conversion,"disposal":disposal,
                     "recovered_value":recovered,"scrap_value":scrap,"source":src})
        for kind,amount,when,lag,q in (("recovery_conversion",conversion,x["start"],terms["conversion_days"],x["input_quantity"]),
                                        ("recovery_disposal",disposal,x["due"],terms["disposal_days"],x["scrap"])):
            if amount:
                events.append({"id":x["id"]+"/"+kind,"sku":x["sku"],"kind":kind,"date":(date.fromisoformat(when)+timedelta(days=lag)).isoformat(),
                               "operational_date":when,"direction":"out","quantity":q,"amount":amount,"source":src})
    return {"actions":copy.deepcopy(actions),"rows":rows,"cash_events":events,
            **{k:sum((x[k] for x in rows),ZERO) for k in ("input_value","conversion","disposal","recovered_value","scrap_value")}}

def evaluate(data,recovery_raw,finance,policy_raw,payment_raw):
    s=data["snapshot"]
    source,_,cases=clean(data,recovery_raw)
    require(isinstance(payment_raw,dict) and set(payment_raw)=={"source","all_incremental_costs_cash_attested","items"} and payment_raw["all_incremental_costs_cash_attested"] is True,"Premissas de desembolso de recuperação obrigatórias")
    text(payment_raw["source"],"Fonte financeira")
    payments={}
    require(isinstance(payment_raw["items"],dict),"Condições de pagamento inválidas")
    for sku,x in payment_raw["items"].items():
        require(sku in s["data"]["products"] and isinstance(x,dict) and set(x)=={"unit","conversion_days","disposal_days","source"} and x["unit"]==s["data"]["products"][sku]["unit"],"SKU/UM de recuperação inválido")
        payments[sku]={"conversion_days":cashflow.term(x["conversion_days"],"Prazo conversão"),"disposal_days":cashflow.term(x["disposal_days"],"Prazo descarte"),"source":text(x["source"],"Fonte")}
    params=financial.validate_inputs(finance,s)["items"]
    cash=cashflow.inputs(finance.get("cashflow"),s)
    advanced=financial_advanced.assumptions(finance.get("advanced"),s)
    require(cash is not None and advanced is not None,"Caixa/armazenagem ausentes")
    policy=clean_policy(s,policy_raw,cash)
    require(policy["manufacturing_costing"] is not None and policy["document_finance"] is not None and not policy["terms"],"Exige custeio, financeiro por documento e sem cotações nesta comparação isolada")
    require(len(cases)*len(SCREENS)<=policy["limit"],"Limite de candidatos excedido")
    candidates=[]
    reference={}
    for key,actions in cases:
        valuation=value(actions,policy["lot_costing"],payments)
        altered,calendar=alter(s,data["calendar"],actions)
        altered["data"]["manufacturing_cost_trace"]=True
        a=replay(altered,data["profile"]["planning_schedule"]["day_basis"],data["routes"],calendar)
        for name in SCREENS:
            sc=a["screens"][name]
            m=financial_axes(altered,sc,params,cash,advanced,policy,{}, {},valuation)
            if key=="no_recovery":
                reference[name]=sc
            else:
                base=reference[name]
                fixed=lambda row:{x["id"] for x in row["orders"] if x["origin"]!="proposed" and x["status"]=="passes_fixed_date_screen"}
                if not no_worse(base,sc) or not fixed(base)<=fixed(sc):
                    m["reasons"].append({"type":"recovery_service_or_fixed_order_deterioration"})
                    m["eligible"]=False
            candidates.append({"id":len(candidates),"recovery":key,"scenario":name,"metrics":m})
    eligible=[x for x in candidates if x["metrics"]["eligible"]]
    frontier=[x["id"] for x in eligible if not any(y["id"]!=x["id"] and dominates(y["metrics"],x["metrics"]) for y in eligible)]
    return {"company":s["company_id"],"as_of":s["snapshot_date"],"source":source,"candidates":candidates,"frontier":frontier,
            "limitations":["Custo original dividido proporcionalmente entre recuperado/refugo; conversão adicional capitalizada no recuperado, ou integralmente perdida se saída zero. Hipótese gerencial, não norma contábil.",
                           "Descarte adicional é despesa separada; desembolso integral dos custos incrementais conforme declaração. Sem componentes adicionais, sem revalidação.",
                           "Saldo em quarentena não processado segue excluído do balanço elegível; sua perda futura não é simulada. Não confundir recuperação com ganho realizado.",
                           "Comparação isolada sem combinar fornecedores/transferências, sem escrita ERP."]}

def show(r):
    from financial import money
    print("FORJA | RECUPERAÇÃO ECONÔMICA |",r["company"],r["as_of"])
    for c in r["candidates"]:
        m=c["metrics"]
        print(c["id"],c["recovery"],c["scenario"],"| elegível",m["eligible"],"| margem firme",money(m["axes"]["firm_gross_margin"]),"| refugo",money(m["axes"]["recovery_scrap_value"]),"| caixa mínimo",money(m["min_cash"]),"| compras",money(m["axes"]["purchase_commitment"]))
    print("FRONTEIRA:",r["frontier"])
