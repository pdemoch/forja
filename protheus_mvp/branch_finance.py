"""Joint economic comparison of two protected branches of the same owner.

No intercompany trading, cash pooling or accounting consolidation.
"""
import copy
from collections import defaultdict
from decimal import Decimal
from normalizer import require,text
import financial
import cashflow
import financial_advanced
import branch_network as network
from economic_portfolio import clean_policy,financial_axes,MINIMIZE,MAXIMIZE
from manufacturing_costing import money,combine
from reschedule import no_worse

ZERO=Decimal(0)

def prepare(s,finance,policy):
    params=financial.validate_inputs(finance,s)["items"]
    cash=cashflow.inputs(finance.get("cashflow"),s)
    advanced=financial_advanced.assumptions(finance.get("advanced"),s)
    require(cash is not None and advanced is not None,"Caixa/armazenagem ausentes na filial")
    p=clean_policy(s,policy,cash)
    require(p["manufacturing_costing"] is not None and not p["terms"],"Rede exige custeio industrial e não combina cotações")
    return params,cash,advanced,p

def transfer_value(origin,moves,origin_policy,destination_policy):
    policies=copy.deepcopy(destination_policy)
    rates={}
    rows=[]
    totals=defaultdict(lambda:ZERO)
    opening={(sku,x["id"]):x["quantity"] for sku,items in origin["data"]["lot_control"]["opening"].items() for x in items}
    for m in moves:
        key=m["sku"],m["source_lot"]
        p=origin_policy["lot_costing"]["opening"].get(key)
        require(p is not None,"Custo do lote cedente ausente: "+m["source_lot"])
        value=m["quantity"]*p["rate"]
        require(value==money(value),"Valor da transferência precisa fechar em centavos; rateio ainda não suportado")
        rates[m["id"]]=p
        totals[key]+=value
        rows.append({**m,"inventory_value":value,"source_cost":p["source"]})
    for key,value in totals.items():
        initial=opening[key]*origin_policy["lot_costing"]["opening"][key]["rate"]
        require(initial==money(initial) and initial>=value,"Camada original precisa fechar em centavos")
    policies["lot_costing"]["transfer_rates"]=rates
    return policies,rows

def combined(a,b,transfers):
    items=(a,b)
    axes={k:combine(x["axes"][k] for x in items) for k in a["axes"]}
    require(set(a["axes"])==set(b["axes"]),"Eixos das filiais incompatíveis")
    book=[x["manufacturing_costing"]["values"] for x in items]
    internal=sum((x["inventory_value"] for x in transfers),ZERO)
    receiving=sum((x["value"] for x in b["manufacturing_costing"]["moves"] if x["type"]=="receipt" and x["origin"]=="transfer_receipts" and x["value"] is not None),ZERO)
    require(internal==receiving,"Valor recebido não concilia com remessa")
    require(not any(x["origin"]=="transfer_receipts" and x["type"]=="receipt" for x in a["manufacturing_costing"]["moves"]),"Origem não pode receber nesta hipótese")
    transport=sum((x["cost"] for x in transfers),ZERO)
    paid=sum((e["amount"] for x in items for e in x["cash"]["events"] if e["kind"]=="internal_transfer"),ZERO)
    require(transport==paid,"Transporte não concilia com caixa")
    opening=combine(x["opening"] for x in book)
    external=combine(x["external_receipts"] for x in book)
    # Restore origin opening removed on dispatch, eliminate the destination
    # internal receipt from external additions, then reconcile once.
    opening=None if opening is None else opening+internal
    external=None if external is None else external-internal
    vals={k:combine(x[k] for x in book) for k in ("conversion","opening_wip_executed","ending_wip","cogs","expiry","ending_stock","right")}
    left=combine((opening,external,vals["conversion"],vals["opening_wip_executed"]))
    if left is not None and vals["right"] is not None:
        require(left==vals["right"],"Conservação monetária conjunta falhou")
    daily=[]
    for x,y in zip(a["cash"]["daily"],b["cash"]["daily"]):
        require(x["date"]==y["date"],"Horizontes financeiros divergentes")
        daily.append({"date":x["date"],"firm_in":x["firm_in"]+y["firm_in"],"out":x["out"]+y["out"],
                      "firm_balance_sum":combine((x["firm_cash_balance"],y["firm_cash_balance"]))})
    return {"axes":axes,"internal_inventory_value":internal,"transport":transport,"daily_cash_sum":daily,
            "book":{"opening":opening,"external_receipts":external,**vals,"left":left}}

def dominates(a,b):
    if not a["eligible"] or not b["eligible"]:
        return False
    for key,m in a["branches"].items():
        old=b["branches"][key]
        if not set(m["blocked_fixed"])<=set(old["blocked_fixed"]) or not no_worse(old["screen"],m["screen"]):
            return False
    ax,bx=a["combined"]["axes"],b["combined"]["axes"]
    minimize=tuple("expiry_manufacturing_value" if k=="expiry_reference" else k for k in MINIMIZE)
    maximize=tuple({"firm_contribution":"firm_gross_margin","forecast_contribution":"forecast_gross_margin"}.get(k,k) for k in MAXIMIZE)
    pairs=[(ax[k],bx[k]) for k in minimize]+[(bx[k],ax[k]) for k in maximize]
    return all(x<=y for x,y in pairs) and any(x<y for x,y in pairs)

def evaluate(origin,destination,raw,finance_by_branch,policy_by_branch,scope):
    require(isinstance(scope,dict) and set(scope)=={"source","disjoint_external_flows_attested","no_cash_pooling"} and scope["disjoint_external_flows_attested"] is True and scope["no_cash_pooling"] is True,"Exige segregação de fluxos externos e caixa por filial")
    source=text(scope["source"],"Fonte da segregação financeira")
    snaps=(origin["snapshot"],destination["snapshot"])
    ids=tuple(s["company_id"] for s in snaps)
    require(set(finance_by_branch)==set(policy_by_branch)==set(ids),"Financeiro de filiais incompleto")
    configs=[prepare(s,finance_by_branch[key],policy_by_branch[key]) for key,s in zip(ids,snaps)]
    operational=network.evaluate(origin,destination,raw,trace_cost=True)
    require(len(operational["candidates"])*len(network.SCREENS)<=min(x[3]["limit"] for x in configs),"Limite de candidatos excedido")
    candidates=[]
    reference={}
    for c in operational["candidates"]:
        altered=network.alter(*snaps,c["moves"])
        dest_policy,moves=transfer_value(snaps[0],c["moves"],configs[0][3],configs[1][3])
        for name in network.SCREENS:
            metrics=[]
            for i,(s,analysis,config) in enumerate(zip(altered,c["analyses"],configs)):
                params,cash,advanced,p=config
                metrics.append(financial_axes(s,analysis["screens"][name],params,cash,advanced,p if i==0 else dest_policy,{},{}))
            joint=combined(*metrics,moves)
            operational_reasons=c["screens"][name]["reasons"]
            reasons=[{"type":"operational_gate","reason":x} for x in operational_reasons]
            reasons.extend({"type":"branch_economic_gate","company":ids[i],"reasons":m["reasons"]} for i,m in enumerate(metrics) if not m["eligible"])
            if c["id"]=="no_transfer":
                reference[name]=joint["book"]["opening"]
            elif reference[name] is not None and joint["book"]["opening"] is not None:
                require(reference[name]==joint["book"]["opening"],"Abertura conjunta mudou com transferência")
            candidates.append({"id":len(candidates),"alternative":c["id"],"scenario":name,"moves":moves,"branches":dict(zip(ids,metrics)),
                               "combined":joint,"eligible":not reasons,"reasons":reasons})
    eligible=[c for c in candidates if c["eligible"]]
    frontier=[c["id"] for c in eligible if not any(x["id"]!=c["id"] and dominates(x,c) for x in eligible)]
    return {"legal_company":operational["legal_company"],"as_of":operational["as_of"],"source":source,"candidates":candidates,"frontier":frontier,
            "limitations":["Duas filiais de mesmo titular declarado; valor de origem preservado, transferência interna eliminada no balanço conjunto elegível; transporte como despesa e pagamento no destino.",
                           "Somatório gerencial de eixos e fluxos externos declarados disjuntos, não consolidação societária, fiscal ou bancária. Piso de caixa individual obrigatório; sem pooling.",
                           "Sem cotação combinada, recuperação, transação intercompany, estoque em trânsito contábil ou otimização global; chegadas dentro do horizonte. Custos em centavos exatos.",
                           "Sem autorização ou escrita no ERP."]}

def show(r):
    from financial import money
    print("FORJA | ECONOMIA ENTRE FILIAIS |",r["legal_company"],r["as_of"])
    for c in r["candidates"]:
        joint=c["combined"]; ax=joint["axes"]
        print(c["id"],c["alternative"],c["scenario"],"| elegível",c["eligible"],"| compras",money(ax["purchase_commitment"]),"| margem firme",money(ax["firm_gross_margin"]),"| transporte",money(joint["transport"]),"| valor interno",money(joint["internal_inventory_value"]))
        print(" CAIXA MÍNIMO POR FILIAL:",{k:money(v["min_cash"]) for k,v in c["branches"].items()})
    print("FRONTEIRA:",r["frontier"])
