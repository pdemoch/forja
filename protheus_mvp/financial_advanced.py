"""Policy-based stock exposure and reference cost of carrying inventory.

No realized loss, supplier payment or cash release inferred from projections.
"""
from decimal import Decimal
from datetime import date
from normalizer import require,qty,text

ZERO=Decimal(0)
YEAR=Decimal(365)
METRICS={
    "capital_cost":"Custo de oportunidade do capital no horizonte",
    "storage_cost":"Custo de armazenagem no horizonte",
    "average_excess":"Estoque médio acima do limite (valor de referência)",
    "ending_excess":"Estoque final acima do limite (valor de referência)",
}

def assumptions(raw,snapshot):
    if raw is None:
        return None
    require(isinstance(raw,dict) and set(raw)=={"annual_capital_rate","capital_rate_source","items"},"Premissas financeiras avançadas inválidas")
    rate=qty(raw["annual_capital_rate"],"Taxa anual de capital")
    # Rate is a fraction, not a percentage; e.g. 0.15 = 15% per year.
    require(rate<=Decimal(1),"Taxa anual em fração entre 0 e 1 nesta versão")
    source=text(raw["capital_rate_source"],"Origem da taxa")
    products=snapshot["data"]["products"]
    require(isinstance(raw["items"],dict),"Políticas por produto inválidas")
    items={}
    for sku,row in raw["items"].items():
        require(sku in products,"Produto de política desconhecido: "+sku)
        require(isinstance(row,dict) and set(row)<= {"unit","max_stock","storage_unit_day","source"},"Política desconhecida: "+sku)
        require(row["unit"]==products[sku]["unit"],"Unidade da política divergente: "+sku)
        p={"source":text(row["source"],"Origem da política"),"unit":row["unit"]}
        if row.get("max_stock") is not None:
            p["max_stock"]=qty(row["max_stock"],sku+" limite máximo")
            require(p["max_stock"]>=products[sku]["safety_stock"],sku+": limite máximo inferior ao estoque de segurança")
        if row.get("storage_unit_day") is not None:
            p["storage_unit_day"]=qty(row["storage_unit_day"],sku+" custo de armazenagem por unidade/dia")
        items[sku]=p
    return {"annual_capital_rate":rate,"capital_rate_source":source,"items":items}

def metric():
    return {"value":ZERO,"known_subtotal":ZERO,"missing":[],"details":[]}

def add(m,sku,quantity,rate,source,missing=()):
    if not quantity:
        return
    if missing:
        m["missing"].append({"sku":sku,"fields":list(missing),"quantity":quantity})
        m["value"]=None
        return
    value=quantity*rate
    m["known_subtotal"]+=value
    if m["value"] is not None:
        m["value"]+=value
    m["details"].append({"sku":sku,"quantity":quantity,"rate":rate,"value":value,"source":source})

def exposure(stock,params,policy):
    """Stock above an explicit maximum is exposure, not proof of obsolescence."""
    m=metric()
    for sku,amount in sorted(stock.items()):
        require(amount>=ZERO,"Estoque físico projetado negativo")
        if amount==ZERO:
            continue
        p=policy["items"].get(sku,{})
        unit_cost=params.get(sku,{})
        if "max_stock" not in p:
            add(m,sku,amount,None,None,("max_stock",))
            continue
        excess=max(ZERO,amount-p["max_stock"])
        if excess:
            add(m,sku,excess,unit_cost.get("stock_unit_cost"),p["source"]+" | "+unit_cost.get("source",""),() if "stock_unit_cost" in unit_cost else ("stock_unit_cost",))
    return m

def evaluate_screen(screen,params,policy):
    rows=screen["inventory"]
    require(bool(rows),"Projeção de estoque ausente")
    skus=set(rows[0]["stock"])
    dates=[date.fromisoformat(r["date"]) for r in rows]
    require(all((b-a).days==1 for a,b in zip(dates,dates[1:])),"Projeção diária não consecutiva")
    require(all(set(r["stock"])==skus for r in rows),"Produtos da projeção divergentes")
    n=Decimal(len(rows))
    result={k:metric() for k in METRICS}
    for sku in sorted(skus):
        balances=[r["stock"][sku] for r in rows]
        require(all(x>=ZERO for x in balances),"Estoque físico projetado negativo: "+sku)
        unit_days=sum(balances,ZERO)
        p=policy["items"].get(sku,{})
        c=params.get(sku,{})
        source=c.get("source","")+" | "+policy["capital_rate_source"]
        cost=c.get("stock_unit_cost")
        rate=policy["annual_capital_rate"]
        add(result["capital_cost"],sku,unit_days,cost*rate/YEAR if cost is not None else None,source,() if cost is not None else ("stock_unit_cost",))
        add(result["storage_cost"],sku,unit_days,p.get("storage_unit_day"),p.get("source",""),() if "storage_unit_day" in p else ("storage_unit_day",))
        if "max_stock" not in p:
            add(result["average_excess"],sku,unit_days/n,None,None,("max_stock",))
            add(result["ending_excess"],sku,balances[-1],None,None,("max_stock",))
            continue
        excess=[max(ZERO,v-p["max_stock"]) for v in balances]
        absent=() if cost is not None else ("stock_unit_cost",)
        source=p["source"]+" | "+c.get("source","")
        add(result["average_excess"],sku,sum(excess,ZERO)/n,cost,source,absent)
        add(result["ending_excess"],sku,excess[-1],cost,source,absent)
    return result

def review_values(orders,params):
    """Individual gross reference value; never combine independent actions."""
    if orders is None:
        return None
    selected={"review_close_surplus","review_postpone_purchase","review_postpone_production",
              "review_advance_purchase","review_advance_production","review_confirm_purchase",
              "review_pending_purchase","review_reschedule_production",
              "chase_overdue_purchase","review_overdue_production"}
    rows=[]
    for r in orders:
        if r["action"] not in selected or r["remaining"]<=ZERO:
            continue
        sku=r["sku"]
        field="purchase_unit_cost" if r["kind"]=="purchase" else "stock_unit_cost"
        m=metric()
        c=params.get(sku,{})
        add(m,sku,r["remaining"],c.get(field),c.get("source",""),() if field in c else (field,))
        rows.append({"id":r["id"],"sku":sku,"kind":r["kind"],"quantity":r["remaining"],
                     "action":r["action"],"due":r["due"],"suggested_due":r["suggested_due"],
                     "valuation":m,"reason":r["reason"]})
    return rows

def evaluate(data,params,raw):
    policy=assumptions(raw,data["snapshot"])
    if policy is None:
        return None
    cases={k:evaluate_screen(v,params,policy) for k,v in data["analysis"]["screens"].items()}
    reference=cases["new_purchases_only"]
    adjusted=cases["negotiation_and_residual_new"]
    changes={}
    for key in METRICS:
        a,b=reference[key]["value"],adjusted[key]["value"]
        changes[key]=None if a is None or b is None else a-b
    stock={k:r["physical"] for k,r in data["snapshot"]["data"]["stock"].items()}
    return {"annual_capital_rate":policy["annual_capital_rate"],"capital_rate_source":policy["capital_rate_source"],
            "current_excess":exposure(stock,params,policy),"scenarios":cases,
            "reductions_vs_buy_only":changes,"order_reviews":review_values(data["orders"],params),
            "limitations":["Custo de capital simples: saldo elegível diário × custo unitário × taxa anual / 365. Não é despesa contabilizada.",
                           "Armazenagem: saldo elegível diário × custo por unidade/dia; custo médio ou alocado não implica redução de desembolso.",
                           "Excesso é estoque acima de limite explícito, não descarte comprovado. Não classificar armazéns excluídos como excesso.",
                           "Ações de carteira são avaliações individuais; valor bruto não é economia. Não somar ordens ou valores de níveis produtivos diferentes.",
                           "Comparação de custos não inclui frete urgente, multas, ociosidade, setup dependente de sequência ou custos de caixa."] }
