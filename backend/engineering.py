"""Specialist jobs for the local, schema-driven application runtime."""

from copy import deepcopy

from design_engine import refactor


def validate(layout):
    pages = layout["pages"]
    if not pages or len(pages) != len({p["id"] for p in pages}):
        raise ValueError("Telas inconsistentes. Revise o protótipo.")
    for page in pages:
        fields = page["fields"]
        if not fields or len(fields) != len({f["id"] for f in fields}):
            raise ValueError(
                "Campos inconsistentes. Revise a tela " + page["title"] + "."
            )
        if any(f["type"] not in {"number", "text", "date"} for f in fields):
            raise ValueError("Tipo de campo desconhecido.")


def engineer(layout, entries):
    normalized = deepcopy(layout)
    removed = refactor(normalized)
    validate(normalized)
    if normalized != layout:
        raise ValueError("Revise o resultado da refatoração antes de concluir.")
    pages = layout["pages"]
    schema = {p["id"]: {f["id"]: f["type"] for f in p["fields"]} for p in pages}
    fields = sum(map(len, schema.values()))
    pending = [e["seq"] for e in entries if e["kind"] in ("hypothesis", "gap")]
    tasks = [
        (
            "Arquitetura",
            "Aplicação local com "
            + str(len(pages))
            + " telas de cadastro e consulta, em um único módulo React e uma API FastAPI.",
        ),
        (
            "Banco de dados",
            f"{fields} campos definidos em PostgreSQL. Os registros são separados por projeto, contexto e tela.",
        ),
        (
            "Infraestrutura",
            "Execução local no Docker da FORJA. Nenhum serviço público criado.",
        ),
        (
            "Refatoração",
            f"{removed} duplicações restantes. Um único formulário e uma única lista reutilizados em todas as telas.",
        ),
        (
            "Qualidade",
            "Esquema validado. Confira os dados de entrada, a edição e as permissões antes do uso operacional.",
        ),
        (
            "PMO",
            "Próxima entrega: validar as telas com o responsável. "
            + (
                "Revisar mensagens " + ", ".join(map(str, pending)) + "."
                if pending
                else "Sem hipóteses ou lacunas marcadas na conversa."
            ),
        ),
    ]
    return {
        "schema": schema,
        "tasks": [{"role": role, "result": result} for role, result in tasks],
        "checks": [
            f"Em {p['title']}, inserir, encontrar, alterar e remover um registro."
            for p in pages
        ],
    }
