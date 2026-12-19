"""Compile bounded UI specifications. The renderer interprets data, never generated scripts."""

import re
import unicodedata
from copy import deepcopy

CATALOG = {
    "Pedidos": [
        "Pedido",
        "Cliente",
        "Produto",
        "Quantidade",
        "Corte",
        "Valor",
        "Data",
        "Status",
    ],
    "Clientes": ["Nome", "Cidade", "Canal", "E-mail"],
    "Produtos": ["Produto", "Categoria", "Preço", "Estoque"],
    "Estoque": ["Produto", "Local", "Quantidade", "Mínimo"],
    "Vendas": ["Produto", "Cliente", "Região", "Valor", "Data"],
    "Compras": ["Fornecedor", "Produto", "Quantidade", "Valor", "Data"],
    "Fornecedores": ["Nome", "Cidade", "Contato"],
    "Tarefas": ["Tarefa", "Responsável", "Prazo", "Status"],
    "Projetos": ["Projeto", "Responsável", "Prazo", "Status"],
    "Agenda": ["Nome", "Data", "Horário", "Status"],
    "Financeiro": ["Descrição", "Categoria", "Valor", "Data"],
    "Produção": ["Produto", "Quantidade", "Data", "Status"],
    "Demanda": ["Produto", "Período", "Quantidade", "Status"],
    "Usuários": ["Nome", "E-mail", "Perfil"],
    "Relatórios": ["Descrição", "Período", "Valor"],
}
ALIASES = {
    "Agenda": ["agenda", "agendamentos?", "consultas? medicas"],
    "Financeiro": ["financeiro", "despesas?", "receitas?"],
    "Produção": ["producao"],
    "Demanda": ["demanda", "forecast", "previsoes"],
}
COLORS = ("azul", "verde", "violeta", "roxo", "cobre", "laranja", "rosa", "vermelho")
NUMERIC = {
    "quantidade",
    "corte",
    "valor",
    "preco",
    "estoque",
    "minimo",
    "volume",
    "total",
    "custo",
}
MAX_PAGES, MAX_FIELDS = 16, 16


def fold(text):
    return "".join(
        c
        for c in unicodedata.normalize("NFD", text.casefold())
        if not unicodedata.combining(c)
    )


def key(text):
    return re.sub("[^a-z0-9]+", "-", fold(text)).strip("-")[:48]


def field(label):
    name = key(label)
    kind = (
        "number" if name in NUMERIC else "date" if name in ("prazo", "data") else "text"
    )
    return {"id": name, "label": label.strip().capitalize(), "type": kind}


def page(title):
    labels = CATALOG.get(title, ["Nome", "Descrição", "Status"])
    return {"id": key(title), "title": title, "fields": [field(s) for s in labels]}


def targets(text):
    matches = []
    for title in CATALOG:
        patterns = ALIASES.get(title, [fold(title).removesuffix("s") + "s?"])
        found = re.search(r"\b(?:" + "|".join(patterns) + r")\b", fold(text))
        if found:
            matches.append((found.start(), title))
    # User-specified names for entities outside the built-in catalogue.
    custom = re.finditer(
        r'\b(?:tela|página|pagina|cadastro|aba|lista|módulo|modulo)\s+(?:de |para |chamada )?["“]?([\wÀ-ÿ-]+)',
        text,
        re.IGNORECASE,
    )
    for found in custom:
        title = found[1].capitalize()
        if (
            not targets_known(title)
            and key(title)
            not in {
                "inicial",
                "para",
                "de",
                "do",
                "da",
                "dos",
                "das",
                "com",
                "que",
                "por",
                "onde",
                "e",
                "buscar",
                "consultar",
                "listar",
                "visualizar",
                "ver",
                "cadastrar",
                "principal",
                "chamada",
                "dashboard",
                "painel",
                "visao",
                "resumo",
                "novo",
                "nova",
                "adicional",
                "mais",
                "um",
                "uma",
            }
            and key(title)
        ):
            matches.append((found.start(), title))
    return list(dict.fromkeys(t for _, t in sorted(matches)))


def targets_known(title):
    return any(
        re.fullmatch(p, fold(title))
        for t in CATALOG
        for p in ALIASES.get(t, [fold(t).removesuffix("s") + "s?"])
    )


def refactor(layout):
    """Rebuild a canonical specification, retaining stable IDs and removing repeated definitions."""
    before = len(layout["pages"]) + sum(len(p["fields"]) for p in layout["pages"])
    unique = {}
    for item in layout["pages"]:
        if not item["id"]:
            continue
        existing = unique.setdefault(item["id"], {**item, "fields": []})
        fields = {f["id"]: f for f in existing["fields"]}
        for f in item["fields"]:
            if f["id"]:
                fields.setdefault(f["id"], f)
        existing["fields"] = list(fields.values())
    pages = list(unique.values())
    if len(pages) > MAX_PAGES or any(
        not p["fields"] or len(p["fields"]) > MAX_FIELDS for p in pages
    ):
        raise ValueError("Use até 16 telas com 1 a 16 campos por tela.")
    layout["pages"] = pages
    return before - len(pages) - sum(len(p["fields"]) for p in pages)


def appearance(layout, text):
    text = fold(text)
    for word in COLORS:
        if re.search(r"\b" + word + r"(s|is)?\b", text) or (
            word == "azul" and "azuis" in text
        ):
            layout["accent"] = word
    if re.search(r"\b(clar[oa]|light)\b", text):
        layout["light"] = True
    if re.search(r"\b(escur[oa]|dark|grafite)\b", text):
        layout["light"] = False
    if "sem anim" in text or "menos movimento" in text:
        layout["motion"] = "subtle"
    elif "mais anim" in text or "mais movimento" in text:
        layout["motion"] = "expressive"
    if "compact" in text:
        layout["compact"] = True
    elif "espac" in text:
        layout["compact"] = False
    if re.search(r"\b(dashboard|painel|resumo|graficos?|indicadores?)\b", text):
        layout["dashboard"] = not bool(
            re.search(
                r"(sem|remov\w*|tir\w*|exclu\w*) (o )?(dashboard|painel|resumo|graficos?)",
                text,
            )
        )


def adjust(original, text, focus=None):
    layout = deepcopy(original)
    appearance(layout, text)
    pages = layout["pages"]
    titles = targets(text)
    remove = bool(
        re.search(r"\b(remov\w*|tirar|tire|exclu\w*|apag\w*|retir\w*)\b", fold(text))
    )
    column = re.search(
        r'\b(?:campos?|colunas?)\s+(?:de |chamad[oa] )?["“]?([\wÀ-ÿ -]{1,38})',
        text,
        re.IGNORECASE,
    )
    if column:
        name = re.split(
            r"\s+(?:na|em|no|para|da|do|à|ao|e)\s+", column[1], flags=re.IGNORECASE
        )[0].strip()
        candidates = [p for p in pages if p["title"] in titles and key(name) != p["id"]]
        target = next(iter(candidates), None) or next(
            (p for p in pages if p["id"] == focus), None
        )
        if not target and len(pages) == 1:
            target = pages[0]
        if target and key(name):
            if remove:
                target["fields"] = [f for f in target["fields"] if f["id"] != key(name)]
            else:
                target["fields"].append(field(name))
    elif remove:
        layout["pages"] = [p for p in pages if p["title"] not in titles]
    elif re.search(r"\b(primeir[oa]|inicio|topo)\b", fold(text)) and titles:
        pages.sort(key=lambda p: p["title"] != titles[0])
    else:
        for title in titles:
            if not any(p["title"] == title for p in pages):
                pages.append(page(title))
    if not layout["pages"]:
        raise ValueError(
            "Mantenha ao menos uma tela. Adicione a nova antes de retirar a última."
        )
    removed = refactor(layout)
    return layout, removed


def generate(goal, entries, profile):
    layout = {
        "pages": [],
        "dashboard": False,
        "light": True,
        "accent": "azul",
        "compact": False,
        "motion": (profile or {}).get("motion", "balanced"),
    }
    appearance(layout, (profile or {}).get("visual", ""))
    requests = [e["answer"] for e in entries if e["kind"] == "requirement"]
    if not requests:
        requests = [e["answer"] for e in entries if e["kind"] == "fact"]
    for text in requests or [goal]:
        appearance(layout, text)
        layout["pages"].extend(page(t) for t in targets(text))
    if not layout["pages"]:
        layout["pages"] = [page(t) for t in targets(goal)] or [page("Registros")]
    refactor(layout)
    return layout


def discover(text, previous):
    names = targets(text)
    summary = (
        "Identifiquei as telas de " + ", ".join(names) + "."
        if names
        else "Registrei esse contexto."
    )
    options = [
        ("quem", "Quem vai usar o sistema e qual tarefa ocupa mais tempo hoje?"),
        (
            "dados",
            "De onde vêm os dados hoje? Pode ser uma planilha, outro sistema ou digitação manual.",
        ),
        ("prioridade", "Qual informação você precisa ver primeiro ao abrir o sistema?"),
    ]
    history = fold(" ".join([text] + [e["answer"] for e in previous]))
    if re.search(r"excel|planilha|erp|api|digitacao", history):
        options = [q for q in options if q[0] != "dados"]
    if re.search(r"gerente|analista|vendedor|equipe|usuarios?", history):
        options = [q for q in options if q[0] != "quem"]
    asked = {e.get("reply", "") for e in previous}
    question = next((q for _, q in options if not any(q in r for r in asked)), None)
    return (
        summary
        + " "
        + (
            question
            or "Pode detalhar mais uma função ou criar o protótipo para experimentar."
        )
    )


def classify(text):
    if re.search(r"\b(talvez|acho que|hipotese)\b", fold(text)):
        return "hypothesis"
    if re.search(r"falta definir|nao sabemos|nao sei", fold(text)):
        return "gap"
    if targets(text) or re.search(
        r"quero|preciso|deve|tela|cadastro|painel|dashboard|listar|exibir", fold(text)
    ):
        return "requirement"
    return "fact"
