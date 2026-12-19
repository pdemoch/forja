"""Review Nexus desktop outside its runtime, using a disposable worktree."""

from pathlib import Path
from tempfile import TemporaryDirectory

from core import Agent, Decision

files = [
    "backend/planning.py",
    "backend/schema.sql",
    "backend/main.py",
    "backend/sources.py",
    "backend/test_planning.py",
    "frontend/app.js",
    "frontend/index.html",
]
screen = {
    "label": "Planejamento anual",
    "files": files,
    "title": {"file": "index.html", "anchor": "<h1>Planejamento anual</h1>"},
    "rules": [],
}
root = Path("/project")
with TemporaryDirectory() as tmp:
    copy = Path(tmp)
    (copy / "index.html").write_bytes((root / "frontend/index.html").read_bytes())
    if "Planejamento anual de demanda" in (copy / "index.html").read_text(
        encoding="utf8"
    ):
        screen["label"] = "Planejamento anual de demanda"
        screen["title"]["anchor"] = "<h1>Planejamento anual de demanda</h1>"
    a = Agent({"screens": {"planning": screen}}, root, copy, copy)
    a.ask(
        "planning", "Revise a arquitetura, tabelas de dados, testes e interface desktop"
    )
    print(a.history("planning")[0]["answer"])
    idx = a.ask("planning", "Mude o título para Plano anual de demanda")["id"]
    a.change("planning", Decision(id=idx))
    Path("/output/titulo.patch").write_bytes(a.patch("planning", idx).encode())
    a.change("planning", Decision(id=idx, undo=True))
    assert (copy / "index.html").read_bytes() == (
        root / "frontend/index.html"
    ).read_bytes()
    a.ask(
        "planning",
        "Quero conferir se a previsão ignora o volume do site. Sugira um teste de aceitação.",
    )
    result = a.history("planning")[-1]
    print(result["kind"], result["answer"])
