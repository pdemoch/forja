"""Monetary impact of comparable planning scenarios; never invent actual loss."""
import argparse
import json
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from normalizer import ROOT, ConfigurationError, require, qty, text
import financial_advanced
import cashflow
import surplus
import industrial_losses

ZERO=Decimal(0)
METRICS={
    "new_purchase":"Novas compras previstas",
    "negotiated_purchase":"Saldo existente a negociar (valor de referência)",
    "revenue_risk":"Receita líquida associada à demanda não atendida no fim",
    "margin_risk":"Margem de contribuição associada à demanda não atendida no fim",
    "ending_stock":"Estoque elegível projetado no fim",
    "average_stock":"Estoque elegível médio projetado",
}
FIELDS=("stock_unit_cost","purchase_unit_cost","sale_net_price","variable_unit_cost","purchase_payable_unit_amount")
CATEGORIES=("purchase","production","inventory","service")

def read_inputs(path,snapshot):
    raw=json.loads(Path(path).read_text(encoding="utf-8"))
    return validate_inputs(raw,snapshot)

def validate_inputs(raw,snapshot):
    require(raw["company_id"]==snapshot["company_id"] and raw["as_of"]==snapshot["snapshot_date"],"Parâmetros de outra empresa ou data-base")
    require(raw["currency"]=="BRL","Nesta versão, valores devem estar convertidos para BRL")
    require(type(raw["synthetic"]) is bool,"Identifique se os parâmetros são fictícios")
    products=snapshot["data"]["products"]
    params={}
    for sku,row in raw["items"].items():
        require(sku in products,"Produto financeiro desconhecido: "+sku)
        require(row["unit"]==products[sku]["unit"],"Unidade financeira divergente: "+sku)
        source=text(row["source"],"Origem financeira")
        p={k:qty(row[k],sku+"/"+k) for k in FIELDS if row.get(k) is not None}
        if "sale_net_price" in p and "variable_unit_cost" in p:
            require(p["sale_net_price"]>=p["variable_unit_cost"],"Margem negativa requer política específica: "+sku)
        params[sku]={**p,"source":source,"unit":row["unit"]}
    losses=raw.get("recorded_losses")
    start=raw.get("loss_period_start")
    if losses is not None:
        require(isinstance(losses,list) and start is not None,"Informe período de perdas registradas")
        start=date.fromisoformat(start).isoformat()
        require(start<snapshot["snapshot_date"],"Período histórico inválido")
        seen=set()
        clean=[]
        for row in losses:
            key=text(row["id"],"Identificador de perda")
            require(key not in seen,"Perda registrada duplicada: "+key)
            seen.add(key)
            when=date.fromisoformat(row["date"]).isoformat()
            require(start<=when<snapshot["snapshot_date"],"Perda fora do período histórico")
            require(row["category"] in CATEGORIES,"Categoria de perda inválida")
            clean.append({"id":key,"date":when,"category":row["category"],"amount":qty(row["amount"],"Valor da perda",Decimal("0.01")),"evidence":text(row["evidence"],"Documento/evidência"),"source":text(row["source"],"Origem da perda")})
        losses=clean
    return {"items":params,"currency":"BRL","synthetic":raw["synthetic"],"recorded_losses":losses,"loss_period_start":start}

def value_amounts(amounts,params,fields):
    total=ZERO
    details=[]
    missing=[]
    for sku,amount in sorted(amounts.items()):
        if not amount:
            continue
        row=params.get(sku,{})
        absent=[f for f in fields if f not in row]
        if absent:
            missing.append({"sku":sku,"fields":absent,"quantity":amount})
            continue
        rate=row[fields[0]] if len(fields)==1 else row[fields[0]]-row[fields[1]]
        value=amount*rate
        total+=value
        details.append({"sku":sku,"quantity":amount,"rate":rate,"value":value,"source":row["source"]})
    return {"value":None if missing else total,"known_subtotal":total,"missing":missing,"details":details}

def amounts(rows):
    out=defaultdict(lambda:ZERO)
    for row in rows:
        out[row["sku"]]+=row["quantity"]
    return dict(out)

def scenario_metrics(screen,allocations,params):
    require(not screen.get("recovery_actions"),"Recuperação de qualidade exige valoração financeira específica; use comparação de custo da recuperação")
    days=screen["inventory"]
    require(bool(days),"Cenário sem projeção de estoque")
    end=days[-1]
    averages={sku:sum((r["stock"][sku] for r in days),ZERO)/Decimal(len(days)) for sku in end["stock"]}
    backlog=end["commercial_backlog"]
    return {
        "new_purchase":value_amounts(amounts(r for r in screen["purchase_scenario"] if r["included"]),params,("purchase_unit_cost",)),
        "negotiated_purchase":value_amounts(amounts(allocations),params,("purchase_unit_cost",)),
        "revenue_risk":value_amounts(backlog,params,("sale_net_price",)),
        "margin_risk":value_amounts(backlog,params,("sale_net_price","variable_unit_cost")),
        "ending_stock":value_amounts(end["stock"],params,("stock_unit_cost",)),
        "average_stock":value_amounts(averages,params,("stock_unit_cost",)),
        "blocked_orders":sum(r["status"]=="blocked" for r in screen["orders"]),
        "blocked_order_values":[{"id":r["id"],"sku":r["sku"],"quantity":r["quantity"],"valuation":value_amounts({r["sku"]:r["quantity"]},params,("stock_unit_cost",))} for r in screen["orders"] if r["status"]=="blocked"],
    }

def difference(before,after):
    return None if before is None or after is None else before-after

def evaluate_financial(data,raw):
    snapshot=data["snapshot"]
    require(snapshot is not None and data["analysis"] is not None and "screens" in data["analysis"],"Cenários de materiais/capacidade indisponíveis")
    inputs=validate_inputs(raw,snapshot)
    params=inputs["items"]
    a=data["analysis"]
    cases={}
    for name,screen in a["screens"].items():
        alloc=a["allocations"] if name in ("negotiation_only","negotiation_and_residual_new") else []
        cases[name]=scenario_metrics(screen,alloc,params)
        if "lot_events" in screen:
            expired={sku:sum((e["quantity"] for e in events if e["type"]=="expiry"),ZERO) for sku,events in screen["lot_events"].items()}
            cases[name]["lot_expiry_reference"]=value_amounts(expired,params,("stock_unit_cost",))
    base=cases["confirmed_only"]
    ref=cases["new_purchases_only"]
    adjusted=cases["negotiation_and_residual_new"]
    losses=inputs["recorded_losses"]
    historical=None
    if losses is not None:
        categories=defaultdict(lambda:ZERO)
        for r in losses:
            categories[r["category"]]+=r["amount"]
        historical={"period_start":inputs["loss_period_start"],"period_end_exclusive":snapshot["snapshot_date"],"total":sum(categories.values(),ZERO),"categories":dict(categories),"events":losses}
    stock=snapshot["data"]["stock"]
    return {"company_id":snapshot["company_id"],"as_of":snapshot["snapshot_date"],"horizon_end":snapshot["horizon_end"],"currency":"BRL","synthetic":inputs["synthetic"],
            "actual_recorded":historical,
            "industrial_loss_audit":industrial_losses.evaluate(data,raw.get("industrial_losses")),
            "advanced":financial_advanced.evaluate(data,params,raw.get("advanced")),
            "cashflow":cashflow.evaluate(data,params,raw.get("cashflow")),
            "surplus":surplus.evaluate(data,params,raw.get("advanced"),raw.get("surplus_options")),
            "current_eligible_stock":value_amounts({k:r["physical"] for k,r in stock.items()},params,("stock_unit_cost",)),
            "current_excluded_stock":value_amounts({k:r["excluded"] for k,r in stock.items()},params,("stock_unit_cost",)),
            "scenarios":cases,
            "comparison":{"new_purchase_avoidance_vs_buy_only":difference(ref["new_purchase"]["value"],adjusted["new_purchase"]["value"]),
                          "revenue_risk_reduction_vs_confirmed":difference(base["revenue_risk"]["value"],adjusted["revenue_risk"]["value"]),
                          "margin_risk_reduction_vs_confirmed":difference(base["margin_risk"]["value"],adjusted["margin_risk"]["value"]),
                          "average_stock_change_vs_buy_only":difference(adjusted["average_stock"]["value"],ref["average_stock"]["value"]),
                          "revenue_risk_reduction_vs_buy_only":difference(ref["revenue_risk"]["value"],adjusted["revenue_risk"]["value"])},
            "limitations":["Valores de cenários não são prejuízos realizados nem caixa liberado.",
                           "Receita e margem em risco usam saldo de demanda ao fim, inclusive previsão MTS; não são vendas perdidas comprovadas.",
                           "Compras novas valoradas a custo de referência: não são pagamentos; negociação de saldo existente pode exigir desembolso.",
                           "Estoque é ativo, não prejuízo; estoque excluído não é necessariamente obsoleto.",
                           "Valores de OPs bloqueadas são individuais e não devem ser somados entre níveis produtivos.",
                           "Perdas registradas dependem de evidência informada e conciliação contábil; não somar com riscos ou com compras evitáveis.",
                           "Custos reais por ordem, urgência, multas, tributos detalhados e datas efetivas de pagamento ainda exigem integração homologada."]}

def money(value):
    if value is None:
        return "Não calculado"
    s=format(value.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP),",.2f").replace(",","_").replace(".",",").replace("_",".")
    return "R$ "+s

def demo_inputs(company):
    raw=json.loads((ROOT/"finance_demo.json").read_text(encoding="utf-8"))
    raw["company_id"]=company
    return raw

def show(r):
    print("FORJA | IMPACTO FINANCEIRO |",r["company_id"],"|",r["as_of"],"a",r["horizon_end"])
    print("PARÂMETROS FICTÍCIOS" if r["synthetic"] else "Parâmetros informados; exigem homologação")
    actual=r["actual_recorded"]
    print("Perdas históricas registradas:",money(actual["total"]) if actual is not None else "Não informadas — não significa zero")
    if r.get("industrial_loss_audit") is not None:
        industrial_losses.show(r["industrial_loss_audit"])
    print("Estoque elegível atual:",money(r["current_eligible_stock"]["value"]))
    print("Estoque excluído atual:",money(r["current_excluded_stock"]["value"]))
    for case,values in r["scenarios"].items():
        print("\n",case,"| OPs bloqueadas:",values["blocked_orders"])
        for key,label in METRICS.items():
            m=values[key]
            print(" ",label,":",money(m["value"]))
            for row in m["missing"]:
                print("  FALTA:",row["sku"],", ".join(row["fields"]))
    print("\nCOMPARAÇÃO (não somar)")
    for k,v in r["comparison"].items():
        print(k,":",money(v))
    if r["advanced"] is not None:
        adv=r["advanced"]
        print("\nINTELIGÊNCIA FINANCEIRA AVANÇADA | taxa anual:",adv["annual_capital_rate"],"| fonte:",adv["capital_rate_source"])
        print("Estoque elegível atual acima da política:",money(adv["current_excess"]["value"]))
        for key,label in financial_advanced.METRICS.items():
            print(label)
            for case,m in adv["scenarios"].items():
                print(" ",case,money(m[key]["value"]))
                for row in m[key]["missing"]:
                    print("  FALTA:",row["sku"],", ".join(row["fields"]))
            print("  Redução vs comprar sem negociar:",money(adv["reductions_vs_buy_only"][key]))
        print("\nORDENS PARA REVISÃO — valores brutos individuais, não somar")
        for row in adv["order_reviews"] or []:
            print(row["id"],row["sku"],row["action"],row["due"],"->",row["suggested_due"] or "—",money(row["valuation"]["value"]))
        for line in adv["limitations"]:
            print("-",line)
    if r["cashflow"] is not None:
        cash=r["cashflow"]
        print("\nFLUXO DE CAIXA OPERACIONAL PROJETADO |",cash["source"])
        for name,m in cash["scenarios"].items():
            print(name,"| Entradas firmes/títulos:",money(m["firm_receipts"]),"| Saídas:",money(m["payments"]),
                  "| Líquido sem previsão:",money(m["net_firm"]),"| Líquido com previsão:",money(m["net_with_forecast"]),
                  "| Necessidade mínima de abertura:",money(m["minimum_opening_funding_firm"]))
            print("  Pós-horizonte:",{k:money(v) for k,v in m["after_horizon"].items()})
            for row in m["missing"]:
                print("  FALTA:",row["kind"],row["ref"],row["sku"],", ".join(row["fields"]))
        print("Variação com ajustes vs comprar sem negociar:",{k:money(v) for k,v in cash["change_vs_buy_only"].items()})
        print("\nPME / PMP / PMR / CCC HISTÓRICOS")
        h=cash["historical"]
        if h is None:
            print("Não calculados — dados contábeis não informados")
        else:
            print("Período:",h["period_start"],"a",h["period_end"],"| fonte:",h["source"])
            for k,v in h["values"].items():
                print(k,":",str(v.quantize(Decimal(".01")))+" dias" if v is not None else "Não calculado")
        for line in cash["limitations"]:
            print("-",line)
    if r["surplus"] is not None:
        extra=r["surplus"]
        print("\nTRATAMENTO DE ESTOQUE EXCEDENTE | teste conjunto:",extra["joint_status"])
        print("Valor de referência do saldo testado:",money(extra["checked_reference_value"]))
        for row in extra["candidates"]:
            print(row["sku"],"| elegível:",row["physical"],row["unit"],"| excluído:",row["excluded"],
                  "| excesso:",row["excess"],"| retirada testada:",row["quantity_checked"],"|",row["status"],money(row["checked_value"]))
            for opt in row["alternatives"]:
                print("  ALTERNATIVA",opt["id"],opt["action"],"| quantidade:",opt["quantity"],
                      "| líquido hipotético:",money(opt["net_cash_estimate"]),"| líquido menos valor de referência:",money(opt["net_vs_book"]))
        for line in extra["replay_reasons"]+extra["limitations"]:
            print("-",line)
    if any("lot_expiry_reference" in x for x in r["scenarios"].values()):
        print("\nVENCIMENTOS PROJETADOS — valor de referência por SKU, não baixa contábil")
        for name,x in r["scenarios"].items():
            if "lot_expiry_reference" in x:
                print(name,money(x["lot_expiry_reference"]["value"]))
    for line in r["limitations"]:
        print("-",line)

def main():
    from decision_center import load_company
    from connectors import open_snapshot
    from pipeline import run_pipeline
    parser=argparse.ArgumentParser()
    parser.add_argument("company",nargs="?",choices=("empresa_a","empresa_b"))
    parser.add_argument("--origem",type=Path,help="Cópia mapeada da FORJA")
    group=parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--demo",action="store_true")
    group.add_argument("--parametros",type=Path)
    args=parser.parse_args()
    try:
        require(bool(args.company)!=bool(args.origem),"Informe empresa de demonstração ou --origem")
        require(not args.demo or args.company is not None,"Parâmetros fictícios só podem ser usados com a demonstração")
        if args.origem:
            p,db=open_snapshot(args.origem)
            data=run_pipeline(p,db)
        else:
            data=load_company(args.company)
        raw=demo_inputs(args.company) if args.demo else json.loads(args.parametros.read_text(encoding="utf-8"))
        show(evaluate_financial(data,raw))
    except (ConfigurationError,ValueError,KeyError,TypeError,OSError) as exc:
        parser.exit(2,"BLOQUEADO: "+str(exc)+"\n")

if __name__=="__main__":
    main()
