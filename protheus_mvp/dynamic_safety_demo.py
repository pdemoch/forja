"""Synthetic MTS safety-buffer preview, never saved."""
import tempfile
from pathlib import Path
from strategy_demo import build_strategy
from pipeline import run_pipeline, complete
from demand_forecast_demo import history
from dynamic_safety import preview
from normalizer import require

def inputs(snapshot):
    raw = history(snapshot)
    for i, row in enumerate(raw["items"]["PA-A"]["history"]):
        row["quantity"] = 10 + 10*i
    policy = {"company_id": snapshot["company_id"], "as_of": snapshot["snapshot_date"],
              "profile_hash": snapshot["profile_hash"], "source": "Política fictícia de proteção",
              "items": {"PA-A": {"protection_days": 3, "sample_windows": 12,
                                 "percentile": 90, "method": "naive"}}}
    return raw, policy

def main():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp)/"safety.sqlite"
        profile = build_strategy("empresa_a", db)
        data = run_pipeline(profile, db)
        require(complete(data), "Pipeline original bloqueado")
        before = db.read_bytes()
        result = preview(data, *inputs(data["snapshot"]))
        require(before == db.read_bytes(), "Origem alterada")
        print("FORJA | SEGURANÇA ESTATÍSTICA |", result["status"])
        print(result["policy"]["items"])
        print("Propostas:", result["policy"]["proposal_comparison"])
        print("Capacidade e serviço:", result["policy"]["capacity_comparison"])

if __name__ == "__main__":
    main()
