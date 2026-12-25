"""Opt-in empirical safety buffer for MTS finished goods, read-only replay."""
import copy
from collections import defaultdict
from decimal import Decimal
from normalizer import require, qty, text
from demand_forecast import evaluate as validate_history, predict, METHODS
from simulation_identity import mark

ZERO = Decimal(0)

def empirical_buffer(values, days, windows, percentile, method):
    """Fixed, predeclared model; disjoint historical protection windows."""
    require(type(days) is int and 1 <= days <= 90, "Dias corridos de proteção inválidos")
    require(type(windows) is int and 10 <= windows <= 52, "Use 10 a 52 janelas históricas")
    require(type(percentile) is int and 50 <= percentile <= 99, "Percentil fora de 50..99")
    require(method in METHODS, "Modelo de proteção inválido")
    require(len(values) >= 28 + days * windows, "Histórico insuficiente para proteção")
    errors = []
    for end in range(len(values) - windows * days, len(values), days):
        expected = sum(predict(values[:end], method, days), ZERO)
        actual = sum(values[end:end+days], ZERO)
        errors.append(max(ZERO, actual - expected))
    rank = (percentile * windows + 99) // 100
    return {"buffer": sorted(errors)[rank-1], "errors": errors, "rank": rank}

def propose(snapshot, history, policy):
    require(snapshot["planning_strategy"] == "MTS", "Política de segurança estatística restrita a MTS")
    require(isinstance(policy, dict) and set(policy) == {"company_id", "as_of", "profile_hash", "source", "items"},
            "Contrato de segurança incompleto")
    require(policy["company_id"] == snapshot["company_id"] and policy["as_of"] == snapshot["snapshot_date"]
            and policy["profile_hash"] == snapshot["profile_hash"], "Escopo da política divergente")
    source = text(policy["source"], "Fonte da política")
    validated = validate_history(snapshot, history)
    require(isinstance(policy["items"], dict) and bool(policy["items"]) and
            set(policy["items"]) <= set(validated["items"]), "SKU sem histórico validado")
    results = {}
    for sku, p in sorted(policy["items"].items()):
        require(isinstance(p, dict) and set(p) == {"protection_days", "sample_windows", "percentile", "method"},
                "Parâmetros de segurança incompletos")
        # Explicit calendar-day protection interval; no conversion of ERP lead
        # time or assumption about replenishment calendars.
        rows = sorted(history["items"][sku]["history"], key=lambda x: x["date"])
        values = [qty(x["quantity"], "Demanda observada") for x in rows]
        sample = empirical_buffer(values, p["protection_days"], p["sample_windows"], p["percentile"], p["method"])
        product = snapshot["data"]["products"][sku]
        old = qty(product["safety_stock"], "Segurança atual")
        target = max(old, sample["buffer"])
        results[sku] = {"unit": product["unit"], "current": old, "empirical_buffer": sample["buffer"],
                        "proposed": target, "increase": target-old, "historical_errors": sample["errors"],
                        "nearest_rank": sample["rank"], **p}
    return {"company_id": snapshot["company_id"], "as_of": snapshot["snapshot_date"],
            "profile_hash": snapshot["profile_hash"], "source": source,
            "history_source": validated["source"], "items": results,
            "limitations": [
                "Percentil descritivo do erro positivo acumulado, não nível de serviço garantido.",
                "Janelas históricas disjuntas, previsões com origem anterior ao alvo e modelo fixado na política.",
                "Intervalo de proteção explícito em dias corridos; não estima variação de lead time.",
                "A proposta nunca reduz segurança vigente; MTS acabado apenas, sem matéria-prima ou MTO.",
                "Sem alteração de previsão, carteira firme, ERP, perfil ou publicação de parâmetros.",
                "Impacto em caixa e custo deve ser revalorado; não é recomendação executável."]}

def proposal_totals(plan):
    totals = defaultdict(lambda: ZERO)
    for p in plan["proposals"]:
        totals[p["kind"], p["sku"]] += p["quantity"]
    return totals

def preview(data, history, policy):
    """Recalculate the same MRP and four capacity screens on an isolated copy."""
    from pipeline import complete
    from supply_scenarios import evaluate_materials, evaluate_capacity
    require(complete(data), "Pipeline original incompleto")
    snapshot = data["snapshot"]
    report = propose(snapshot, history, policy)
    changed = copy.deepcopy(snapshot)
    for sku, row in report["items"].items():
        changed["data"]["products"][sku]["safety_stock"] = row["proposed"]
    mark(changed,"dynamic_safety",{"history":history,"policy":policy})
    result = evaluate_materials(changed, data["profile"]["planning_schedule"]["day_basis"])
    result["screens"] = evaluate_capacity(changed, result, data["routes"], data["calendar"])
    baseline = data["analysis"]
    old = proposal_totals(baseline["original_plan"])
    new = proposal_totals(result["original_plan"])
    report["proposal_comparison"] = [
        {"kind": kind, "sku": sku, "unit": snapshot["data"]["products"][sku]["unit"],
         "before": old[kind, sku], "after": new[kind, sku], "delta": new[kind, sku]-old[kind, sku]}
        for kind, sku in sorted(old.keys() | new.keys())]
    report["capacity_comparison"] = {
        name: {"blocked_before": sum(o["status"] == "blocked" for o in baseline["screens"][name]["orders"]),
               "blocked_after": sum(o["status"] == "blocked" for o in screen["orders"]),
               "backlog_before": baseline["screens"][name]["inventory"][-1]["commercial_backlog"],
               "backlog_after": screen["inventory"][-1]["commercial_backlog"]}
        for name, screen in result["screens"].items()}
    return {"status": "simulation_only", "simulation_hash":changed["profile_hash"], "policy": report, "analysis": result}
