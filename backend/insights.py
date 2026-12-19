"""Extract review candidates without mutating the source conversation."""

import re

RULES = [
    (
        "gap",
        r"\b(falta definir|não sabemos|a definir|desconhecid[ao]|não há|pendente de definição)\b",
    ),
    (
        "rule",
        r"\b(se|quando|somente|apenas|exceto|acima de|abaixo de|obrigatóri[oa]|exigem?)\b",
    ),
    (
        "requirement",
        r"\b(precisamos|quero|deverá|deve|exibir|permitir|listar|cadastrar|filtrar|calcular|exportar)\b",
    ),
]
ENTITIES = re.compile(
    r"\b(?:pedidos?|clientes?|lojas?|produtos?|estoques?|vendedores?|compras?|fornecedores?|usuários?|consultas?)\b",
    re.IGNORECASE,
)


def extract(rows):
    findings, statements = [], {}
    for row in rows:
        number = row["seq"]
        for part in re.split(r"[;\n]+|(?<=[.!?])\s+", row["answer"]):
            part = part.strip()
            if not part:
                continue

            def add(category, text, refs):
                findings.append({"category": category, "text": text, "refs": refs})

            entities = list(dict.fromkeys(ENTITIES.findall(part.lower())))
            if entities:
                add("entities", ", ".join(entities), [number])
            for category, pattern in RULES:
                if re.search(pattern, part, re.IGNORECASE) and category != row["kind"]:
                    add(category, part, [number])
            key = re.sub(r"\bnão\s+", "", part.casefold()).rstrip("!.?")
            negative = bool(re.search(r"\bnão\s+", part, re.IGNORECASE))
            opposite = statements.get((key, not negative))
            if opposite:
                add("conflict", opposite[1] + " / " + part, [opposite[0], number])
            statements[key, negative] = (number, part)
    return findings
