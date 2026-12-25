"""Bounded joint supplier / transfer / purchase-policy economic replay.

No scalar profit objective: standard contribution, purchase commitments,
projected expiry, operating cash and service are separate comparable axes.
"""
import copy
import itertools
from collections import defaultdict
from datetime import date,timedelta
from decimal import Decimal

import cashflow
import financial
import financial_advanced
import lot_costing
import manufacturing_costing
import document_finance as docs
import supplier_portfolio as supplier
import transfer_portfolio as transfer
from normalizer import require,qty,text
from pipeline import run_pipeline,complete
from supply_scenarios import evaluate as replay
from reschedule import no_worse
from commercial_service import eligible as service_eligible

ZERO=Decimal(0)
SCREENS=("confirmed_only","new_purchases_only","negotiation_only","negotiation_and_residual_new")
MAX_CANDIDATES=64
MINIMIZE=("purchase_commitment","transfer_cost","expiry_reference","disposal_cost","storage_cost","capital_cost",
          "minimum_opening_funding","tail_payments")
MAXIMIZE=("firm_contribution","forecast_contribution","net_cash_firm")

def clean_policy(snapshot,raw,cash_policy=None):
    require(isinstance(raw,dict) and {"source","minimum_cash","max_candidates","disposal","supplier_payment_days"}<=set(raw)<={"source","minimum_cash","max_candidates","disposal","supplier_payment_days","lot_costing","manufacturing_costing","document_finance","supplier_payable_unit_amounts"},"Política econômica incompleta")
    source=text(raw["source"],"Origem da política econômica")
    limit=raw["max_candidates"]
    require(type(limit) is int and 4<=limit<=MAX_CANDIDATES,"Limite de candidatos inválido")
    floor=qty(raw["minimum_cash"],"Caixa mínimo diário")
    require(isinstance(raw["disposal"],dict) and isinstance(raw["supplier_payment_days"],dict),"Custos ou condições inválidos")
    disposal={}
    tracked=snapshot["data"].get("lot_control",{}).get("policy",{})
    for sku,x in raw["disposal"].items():
        require(sku in tracked and isinstance(x,dict) and set(x)=={"unit","unit_cost","payment_days","source"},"Política de descarte inválida: "+sku)
        require(x["unit"]==snapshot["data"]["products"][sku]["unit"],"Unidade de descarte divergente")
        disposal[sku]={"unit_cost":qty(x["unit_cost"],"Custo de descarte"),"payment_days":cashflow.term(x["payment_days"],"Prazo de descarte"),"source":text(x["source"],"Origem descarte")}
    terms={}
    for sku,rows in raw["supplier_payment_days"].items():
        require(isinstance(rows,dict),"Condições de fornecedor inválidas")
        terms[sku]={k:cashflow.term(v,"Prazo cotação") for k,v in rows.items()}
    payable_quotes={}
    if "supplier_payable_unit_amounts" in raw:
        v=raw["supplier_payable_unit_amounts"]
        require(isinstance(v,dict) and set(v)==set(terms),"Valores a pagar devem cobrir todas as cotações")
        for sku,rows in v.items():
            require(isinstance(rows,dict) and set(rows)==set(terms[sku]),"Valor a pagar por cotação incompleto")
            payable_quotes[sku]={k:qty(amount,"Valor a pagar por UM da cotação") for k,amount in rows.items()}
    lots=lot_costing.clean(snapshot,raw.get("lot_costing"))
    manufacturing=manufacturing_costing.clean(snapshot,raw.get("manufacturing_costing"),lots)
    return {"source":source,"limit":limit,"floor":floor,"disposal":disposal,"terms":terms,"payable_quotes":payable_quotes,"lot_costing":lots,"manufacturing_costing":manufacturing,"document_finance":docs.clean(snapshot,raw.get("document_finance"),manufacturing,cash_policy)}

def disposal_events(screen,policy):
    events=[]
    missing=set()
    for sku,rows in sorted(screen.get("lot_events",{}).items()):
        for i,e in enumerate(rows):
            if e["type"]!="expiry" or not e["quantity"]:
                continue
            p=policy.get(sku)
            if p is None:
                missing.add(sku)
                continue
            due=(date.fromisoformat(e["date"])+timedelta(days=p["payment_days"])).isoformat()
            events.append({"id":"disposal/"+sku+"/"+str(i),"sku":sku,"kind":"expiry_disposal","date":due,
                           "operational_date":e["date"],"direction":"out","quantity":e["quantity"],"amount":e["quantity"]*p["unit_cost"],"source":p["source"]})
    return events,sorted(missing)

def financial_axes(snapshot,screen,params,cash_policy,advanced,policy,choices,terms,recovery=None):
    metrics=financial.scenario_metrics(screen,screen["conditional_receipts"],params,recovery)
    fulfilled=cashflow.fulfillments(snapshot,screen)
    contribution={}
    for name in ("firm_sales","forecast_sales"):
        contribution[name]=financial.value_amounts(financial.amounts(x for x in fulfilled if x["kind"]==name),params,("sale_net_price","variable_unit_cost"))
    expiry={sku:sum((e["quantity"] for e in events if e["type"]=="expiry"),ZERO) for sku,events in screen.get("lot_events",{}).items()}
    book=financial.value_amounts(expiry,params,("stock_unit_cost",))
    outflows,missing_disposal=disposal_events(screen,policy["disposal"])
    document_terms=policy.get("document_finance")
    cash=cashflow.cash_scenario(snapshot,screen,params,cash_policy,new_purchase_terms=terms,extra_outflows=outflows,document_terms=document_terms,recovery=recovery)
    carry=financial_advanced.evaluate_screen(screen,params,advanced)
    new=ZERO
    acquisition=ZERO
    missing_new=[]
    missing_acquisition=[]
    for x in screen["purchase_scenario"]:
        if not x["included"]:
            continue
        sku=x["sku"]
        p=params.get(sku,{})
        quote=terms.get(sku)
        price=quote["unit_cost"] if quote is not None else p.get("purchase_unit_cost")
        payable=quote.get("payable_unit_amount",price) if quote is not None else p.get("purchase_payable_unit_amount",price)
        if price is None:
            missing_acquisition.append(sku)
        else:
            acquisition+=x["quantity"]*price
        if payable is None:
            missing_new.append(sku)
        else:
            new+=x["quantity"]*payable
    negotiated_acquisition=metrics["negotiated_purchase"]["value"] if document_terms is None else sum((docs.money(x["quantity"]*docs.purchase(document_terms,x)["rate"]) for x in screen["conditional_receipts"]),ZERO)
    if document_terms is None:
        pay_params={sku:{**p,**({"purchase_unit_cost":p["purchase_payable_unit_amount"]} if "purchase_payable_unit_amount" in p else {})} for sku,p in params.items()}
        negotiated=financial.value_amounts(financial.amounts(screen["conditional_receipts"]),pay_params,("purchase_unit_cost",))["value"]
    else:
        negotiated=sum((docs.money(x["quantity"]*docs.purchase(document_terms,x)["payable_rate"]) for x in screen["conditional_receipts"]),ZERO)
    # Confirmed orders are identical in all candidates and stay in cash;
    # procurement axis is the incremental included new + negotiated balance.
    vals={"purchase_commitment":None if missing_new or negotiated is None else new+negotiated,
          "transfer_cost":sum((x["cost"] for x in screen.get("transfer_receipts",[])),ZERO),
          "expiry_reference":book["value"],"disposal_cost":None if missing_disposal else sum((x["amount"] for x in outflows),ZERO),
          "storage_cost":carry["storage_cost"]["value"],"capital_cost":carry["capital_cost"]["value"],
          "firm_contribution":contribution["firm_sales"]["value"],"forecast_contribution":contribution["forecast_sales"]["value"],
          "minimum_opening_funding":cash["minimum_opening_funding_firm"],"tail_payments":cash["after_horizon"]["out"],"net_cash_firm":cash["net_firm"]}
    reasons=[]
    lot_values=None
    if policy.get("lot_costing") is not None:
        lot_values=lot_costing.value(snapshot,screen,params,policy["lot_costing"],terms,document_terms,recovery)
        vals["expiry_lot_value"]=lot_values["values"]["expired"]
        if not lot_values["complete"]:
            reasons.append({"type":"lot_cost_incomplete","missing":lot_values["missing"]})
    manufacturing=None
    if policy.get("manufacturing_costing") is not None:
        manufacturing=manufacturing_costing.evaluate(snapshot,screen,params,policy["manufacturing_costing"],policy["lot_costing"],terms,document_terms,recovery)
        vals["expiry_manufacturing_value"]=manufacturing["values"]["expiry"]
        if document_terms is not None:
            require(sum((x["amount"] for x in cash["events"] if x["kind"]=="firm_sales"),ZERO)==manufacturing["summary"]["firm_sales"]["revenue"],"Receita firme não concilia com parcelas de caixa")
        vals["firm_gross_margin"]=manufacturing["summary"]["firm_sales"]["gross_margin"]
        vals["forecast_gross_margin"]=manufacturing["summary"]["forecast_sales"]["gross_margin"]
        if not manufacturing["complete"]:
            reasons.append({"type":"manufacturing_cost_incomplete","missing":manufacturing["missing"]})
    if recovery is not None:
        require(manufacturing is not None,"Recuperação econômica exige custeio industrial")
        vals["recovery_scrap_value"]=recovery["scrap_value"]
        vals["recovery_disposal_cost"]=recovery["disposal"]
        # Conversion is already in recovered value or scrap, and in cash.
        # Do not add it again to a loss metric.
    if missing_acquisition or negotiated_acquisition is None:
        reasons.append({"type":"purchase_acquisition_value_missing","skus":sorted(set(missing_acquisition))})
    if missing_disposal:
        reasons.append({"type":"missing_disposal_cost","skus":missing_disposal})
    if not cash["primary_complete"] or cash_policy["opening_cash"] is None:
        reasons.append({"type":"cash_incomplete","missing":cash["missing"]})
    if any(v is None for v in vals.values()):
        reasons.append({"type":"economic_axis_missing","axes":[k for k,v in vals.items() if v is None]})
    minimum=None
    if cash["primary_complete"] and cash_policy["opening_cash"] is not None and not missing_disposal:
        minimum=min([cash_policy["opening_cash"]]+[d["firm_cash_balance"] for d in cash["daily"]])
        if minimum<policy["floor"]:
            reasons.append({"type":"cash_floor","minimum":minimum,"required":policy["floor"]})
    if not service_eligible(screen):
        reasons.append({"type":"mandatory_service"})
    target=defaultdict(lambda:ZERO)
    for x in screen["purchase_scenario"]:
        target[x["sku"]]+=x["quantity"]
    for sku,x in choices.items():
        if target[sku]>x["capacity"]:
            reasons.append({"type":"supplier_capacity","sku":sku,"required":target[sku],"maximum":x["capacity"]})
    return {"axes":vals,"eligible":not reasons,"reasons":reasons,"min_cash":minimum,
            "cash":cash,"new_purchase_commitment":None if missing_new else new,"negotiated_commitment":negotiated,
            "purchase_acquisition_bridge":{"new_acquisition":None if missing_acquisition else acquisition,"new_payable":None if missing_new else new,
                "new_difference":None if missing_new or missing_acquisition else new-acquisition,"negotiated_acquisition":negotiated_acquisition,"negotiated_payable":negotiated,
                "negotiated_difference":None if negotiated is None or negotiated_acquisition is None else negotiated-negotiated_acquisition},
            "expiry_by_sku":expiry,"disposal_events":outflows,"missing_disposal":missing_disposal,
            "ending_stock_value":metrics["ending_stock"]["value"],"ending_backlog":screen["inventory"][-1]["commercial_backlog"],
            "blocked_fixed":sorted(x["id"] for x in screen["orders"] if x["origin"]!="proposed" and x["status"]=="blocked"),
            "screen":screen,**({"recovery_finance":recovery} if recovery is not None else {}),**({"lot_costing":lot_values} if lot_values is not None else {}),**({"manufacturing_costing":manufacturing} if manufacturing is not None else {})}

def dominates(a,b):
    if not a["eligible"] or not b["eligible"]:
        return False
    if not set(a["blocked_fixed"])<=set(b["blocked_fixed"]) or not no_worse(b["screen"],a["screen"]):
        return False
    traced="expiry_lot_value" in a["axes"]
    require(traced==("expiry_lot_value" in b["axes"]),"Bases de custeio incompatíveis")
    full="expiry_manufacturing_value" in a["axes"]
    require(full==("expiry_manufacturing_value" in b["axes"]),"Bases industriais incompatíveis")
    expiry_axis="expiry_manufacturing_value" if full else "expiry_lot_value" if traced else "expiry_reference"
    minimize=tuple(expiry_axis if k=="expiry_reference" else k for k in MINIMIZE)
    maximize=tuple({"firm_contribution":"firm_gross_margin","forecast_contribution":"forecast_gross_margin"}.get(k,k) if full else k for k in MAXIMIZE)
    require(("recovery_scrap_value" in a["axes"])==("recovery_scrap_value" in b["axes"]),"Bases de recuperação incompatíveis")
    if "recovery_scrap_value" in a["axes"]:
        minimize+=("recovery_scrap_value","recovery_disposal_cost")
    pairs=[(a["axes"][k],b["axes"][k]) for k in minimize]+[(b["axes"][k],a["axes"][k]) for k in maximize]
    return all(x<=y for x,y in pairs) and (any(x<y for x,y in pairs) or set(a["blocked_fixed"])<set(b["blocked_fixed"]))

def evaluate(profile,database,finance,policy_raw,supplier_raw=None,transfer_raw=None,entries=(),local=None):
    entries=list(entries)
    original=run_pipeline(profile,database,entries,local)
    require(complete(original),"Pipeline original incompleto")
    snap=original["snapshot"]
    inputs=financial.validate_inputs(finance,snap)
    params=inputs["items"]
    cash_policy=cashflow.inputs(finance.get("cashflow"),snap)
    advanced=financial_advanced.assumptions(finance.get("advanced"),snap)
    require(cash_policy is not None and advanced is not None,"Informe condições de caixa e armazenagem/capital")
    policy=clean_policy(snap,policy_raw,cash_policy)
    combinations=[{}]
    if supplier_raw is not None:
        _,options,_=supplier.parse(snap,supplier_raw)
        require(set(policy["terms"])==set(options),"Condições de cotação incompletas")
        for sku,rows in options.items():
            require(set(policy["terms"][sku])=={x["id"] for x in rows},"Prazo de cotação ausente ou desconhecido: "+sku)
        combinations.extend(dict(zip(options,rows)) for rows in itertools.product(*(options[k] for k in options)))
    else:
        require(not policy["terms"],"Condições de cotação sem alternativas")
    transfers=[("no_transfer",[])]
    if transfer_raw is not None:
        _,_,transfers=transfer.parse(profile,snap,transfer_raw)
    require(len(combinations)*len(transfers)*len(SCREENS)<=policy["limit"],"Combinações econômicas excedem limite; reduza o escopo")
    candidates=[]
    for choices in combinations:
        p=copy.deepcopy(profile)
        identity={sku:x["id"] for sku,x in choices.items()}
        if choices:
            items=p.setdefault("supply_parameters",{"items":{}})["items"]
            for sku,x in choices.items():
                items[sku]=x["policy"]
                if x["shelf"] is not None:
                    p["lot_control"]["items"][sku]["new_shelf_days"]=x["shelf"]
            d=run_pipeline(p,database,entries,local)
        else:
            d=original
        if not complete(d):
            candidates.append({"supplier_choices":identity,"status":"blocked","stages":d["stages"]})
            continue
        for k in ("production","planned_production","confirmed_receipts","pending_purchases","purchase_requests","demand","stock","bom","commercial_service","mapped_fiscal_status","mapped_fiscal_extract"):
            require(snap["data"].get(k)==d["snapshot"]["data"].get(k),"Carteira ou base alterada: "+k)
        terms={sku:{"unit_cost":x["unit_cost"],"purchase_days":policy["terms"][sku][x["id"]],"source":x["policy"]["source"],
                    **({"payable_unit_amount":policy["payable_quotes"][sku][x["id"]]} if sku in policy["payable_quotes"] else {})} for sku,x in choices.items()}
        for tid,moves in transfers:
            altered=transfer.replay_snapshot(d["snapshot"],moves)
            if policy["manufacturing_costing"] is not None:
                altered["data"]["manufacturing_cost_trace"]=True
            a=replay(altered,p["planning_schedule"]["day_basis"],d["routes"],d["calendar"])
            for name in SCREENS:
                s=a["screens"][name]
                m=financial_axes(altered,s,params,cash_policy,advanced,policy,choices,terms)
                candidates.append({"id":len(candidates),"status":"calculated","supplier_choices":identity,"transfer":tid,"scenario":name,"metrics":m})
    eligible=[x for x in candidates if x["status"]=="calculated" and x["metrics"]["eligible"]]
    frontier=[x["id"] for x in eligible if not any(dominates(y["metrics"],x["metrics"]) for y in eligible if y["id"]!=x["id"])]
    return {"company":snap["company_id"],"as_of":snap["snapshot_date"],"source":policy["source"],"synthetic":inputs["synthetic"],"minimum_cash":policy["floor"],
            "candidates":candidates,"frontier":frontier,"status":"comparison_available" if eligible else "no_candidate_meets_constraints",
            **({"fiscal_reconciliation":policy["document_finance"]["fiscal_reconciliation"]} if policy["document_finance"] is not None and policy["document_finance"]["fiscal_reconciliation"] is not None else {}),
            "limitations":["Busca limitada sobre fornecedores, transferências e quatro políticas de compras; não é ótimo global.",
                           "Contribuição a custo variável de referência; não revaloriza CMV por lote ou incorpora variação de preço da cotação na margem. Não somar os eixos como lucro.",
                           "Custeio industrial opcional acumula materiais e conversão; margem bruta projetada substitui contribuição padrão. Com document_finance, receita firme e parcelas de caixa usam preço por item; sem ele, caixa por SKU.",
                           "Custeio por lote opcional usa valor de origem e cotação apenas para novas compras; substitui eixo de baixa padrão na fronteira, não recalcula margem de produção.",
                           "Descarte hipotético no vencimento projetado; saldo final e exclusões iniciais não são baixa. Vencimento na origem excluída não projetado.",
                           "Caixa operacional parcial usa prazos homologados, pagamentos de transferência/descarte e títulos de abertura; previsão não financia restrição de caixa.",
                           "Compromisso de compras usa valor financeiro informado (ou custo de aquisição como premissa anterior); ponte separa valor de aquisição, valor a pagar e diferença. Não apura créditos, tributos ou sua realização.",
                           "Piso diário no horizonte; cauda de pagamentos exibida, sem garantia de liquidez pós-horizonte. Estoque de segurança não é reserva física.",
                           "Não comprar é a política sem compras novas, não autorização de cancelar carteira existente. Atendimento não é faturamento confirmado."]}

def show(r):
    print("FORJA | DECISÃO ECONÔMICA INTEGRADA |",r["company"],r["as_of"],"|",r["source"],"| fictício:",r["synthetic"])
    print("Piso diário de caixa:",financial.money(r["minimum_cash"]))
    for c in r["candidates"]:
        if c["status"]!="calculated":
            print("BLOQUEADO",c["supplier_choices"],c["stages"])
            continue
        m=c["metrics"]
        print(c["id"],c["supplier_choices"],c["transfer"],c["scenario"],"| elegível:",m["eligible"],"| caixa mínimo:",financial.money(m["min_cash"]))
        print(" ",{k:financial.money(v) for k,v in m["axes"].items()})
        if "lot_costing" in m:
            print("  LOTES:",{k:financial.money(v) for k,v in m["lot_costing"]["values"].items()})
        if "manufacturing_costing" in m:
            print("  CUSTEIO INDUSTRIAL:",{k:financial.money(v) for k,v in m["manufacturing_costing"]["values"].items()})
        if m["reasons"]:
            print("  RESTRIÇÕES:",m["reasons"])
    print("FRONTEIRA:",r["frontier"],"|",r["status"])
    for line in r["limitations"]:
        print("-",line)
