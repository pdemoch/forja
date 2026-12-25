"""Bounded joint safety-stock and purchase-policy economic comparison."""
import copy
from normalizer import require, text
from pipeline import complete
from dynamic_safety import preview
from economic_portfolio import clean_policy, financial_axes, dominates, SCREENS
import financial
import financial_advanced
import cashflow
from reschedule import passed, no_worse

def evaluate(data, history, policies, finance, economic_policy):
    require(complete(data), "Pipeline original incompleto")
    s = data["snapshot"]
    require(s["planning_strategy"] == "MTS", "Política econômica de segurança restrita a MTS")
    require(isinstance(policies, list) and 1 <= len(policies) <= 7, "Informe 1 a 7 políticas")
    params = financial.validate_inputs(finance, s)["items"]
    cash = cashflow.inputs(finance.get("cashflow"), s)
    advanced = financial_advanced.assumptions(finance.get("advanced"), s)
    require(cash is not None and advanced is not None, "Premissas de caixa e carregamento obrigatórias")
    policy = clean_policy(s, economic_policy, cash)
    require(not policy["terms"], "Esta comparação não combina novas cotações")
    require((len(policies)+1)*len(SCREENS) <= policy["limit"], "Limite de candidatos excedido")
    # Fiscal and document/lot costing are consumed by the same economic engine.
    candidates = []
    seen = {"reference"}
    def append(key, snapshot, analysis, proposal, violations):
        for name in SCREENS:
            screen = analysis["screens"][name]
            actual = analysis["scenario_snapshot"] if name in ("negotiation_only","negotiation_and_residual_new") else snapshot
            row = financial_axes(actual, screen, params, cash, advanced, policy, {}, {})
            base = data["analysis"]["screens"][name]
            # A changed safety target may change proposed OP IDs; protect only
            # existing passing orders and per-day service against same policy.
            fixed = {x["id"] for x in base["orders"] if x["origin"] != "proposed" and x["id"] in passed(base)}
            if not fixed <= passed(screen) or not no_worse(base, screen):
                row["reasons"].append({"type":"service_regression_vs_same_purchase_policy"})
            if violations:
                row["reasons"].append({"type":"safety_above_maximum","skus":violations})
            row["eligible"] = not row["reasons"]
            row.update(id=key+"/"+name, safety_id=key, purchase_policy=name, safety=proposal)
            candidates.append(row)
    append("reference", s, data["analysis"], {}, [])
    for option in policies:
        require(isinstance(option, dict) and set(option)=={"id","policy"}, "Candidato de segurança inválido")
        key = text(option["id"], "Identificador")
        require(key not in seen and "/" not in key, "Identificador de política duplicado/inválido")
        seen.add(key)
        result = preview(data, history, option["policy"])
        proposal = result["policy"]["items"]
        changed = copy.deepcopy(s)
        for sku, p in proposal.items():
            changed["data"]["products"][sku]["safety_stock"] = p["proposed"]
        violations = [sku for sku,p in proposal.items()
                      if "max_stock" in advanced["items"].get(sku,{}) and p["proposed"] > advanced["items"][sku]["max_stock"]]
        append(key, changed, result["analysis"], proposal, violations)
    eligible = [c for c in candidates if c["eligible"]]
    frontier = [c["id"] for c in eligible if not any(dominates(other,c) for other in eligible if other is not c)]
    return {"company_id":s["company_id"],"as_of":s["snapshot_date"],"profile_hash":s["profile_hash"],
            "currency":"BRL","status":"alternatives_only" if frontier else "no_eligible_candidate",
            "candidates":candidates,"frontier":frontier,
            "limitations":["Busca limitada entre políticas explícitas, não ótimo global.",
                           "Custos de referência, caixa parcial e serviço simulado; sem garantia futura.",
                           "Não altera previsão, ordens, ERP ou política publicada."]}
