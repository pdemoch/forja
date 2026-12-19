"""Project lifecycle, signed-off frontend revisions and explicit destructive commands."""

from typing import Literal
from uuid import UUID

from blueprint import latest, require_owner
from control import audit, current
from design_engine import adjust, classify, discover, generate, refactor
from discovery import snapshot
from engineering import engineer
from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from journey import record_step
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/projects/{project_id}/studio")


class Command(BaseModel):
    token: UUID
    action: Literal[
        "say", "prototype", "finish", "reopen", "refactor", "undo", "reset", "delete"
    ]
    text: str = Field(default="", max_length=1800)
    focus: str | None = None
    confirm: str = ""
    design: int | None = None


def project_row(db, user, pid):
    row = db.execute(
        """SELECT id,name,goal,studio_token,stage,cycle,conversation_revision
                        FROM projects WHERE id=%s AND org=%s FOR UPDATE""",
        (pid, user["org"]),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Projeto não encontrado.")
    return row


def design(db, pid, offset=0):
    return db.execute(
        """SELECT version,layout FROM studio_designs WHERE project=%s
                         ORDER BY version DESC LIMIT 1 OFFSET %s""",
        (pid, offset),
    ).fetchone()


def present(db, user, pid):
    p = project_row(db, user, pid)
    _, state = snapshot(db, user, pid)
    apps = db.execute(
        """SELECT DISTINCT ON(cycle) id,version,blueprint,created,cycle=%s AS active,
                          work FROM studio_apps WHERE project=%s ORDER BY cycle,version DESC""",
        (p["cycle"], pid),
    ).fetchall()
    apps.sort(key=lambda a: a["created"], reverse=True)
    return {
        "name": p["name"],
        "goal": p["goal"],
        "stage": p["stage"],
        "token": p["studio_token"],
        "messages": state["entries"],
        "question": state["question"],
        "design": design(db, pid),
        "apps": apps,
        "revision": state["revision"],
        "findings": state["findings"],
    }


@router.get("")
def load(project_id: UUID, context=Depends(current)):
    return present(*context[:2], project_id)


def set_stage(db, pid, stage):
    db.execute(
        "UPDATE projects SET stage=%s,studio_token=gen_random_uuid() WHERE id=%s",
        (stage, pid),
    )


def store_design(db, user, pid, layout, number):
    db.execute(
        "INSERT INTO studio_designs(project,version,layout,author) VALUES (%s,%s,%s,%s)",
        (pid, number, Jsonb(layout), user["id"]),
    )
    set_stage(db, pid, "prototype")


def save_turn(db, user, p, text, reply, kind):
    db.execute(
        """INSERT INTO discovery(project,seq,author,question,answer,kind,ux_revision,stage,reply)
        VALUES (%s,%s,%s,%s,%s,%s,(SELECT max(revision) FROM project_experience WHERE project=%s),%s,%s)""",
        (
            p["id"],
            p["conversation_revision"] + 1,
            user["id"],
            "Mensagem livre",
            text,
            kind,
            p["id"],
            p["stage"],
            reply,
        ),
    )


def erase(db, user, p, data):
    pid = p["id"]
    if data.confirm != p["name"]:
        raise HTTPException(422, "Digite o nome exato do projeto.")
    db.execute("DELETE FROM build_steps WHERE project=%s", (pid,))
    db.execute("DELETE FROM discovery WHERE project=%s", (pid,))
    db.execute("DELETE FROM project_experience WHERE project=%s", (pid,))
    db.execute("DELETE FROM blueprints WHERE project=%s", (pid,))
    db.execute("DELETE FROM studio_designs WHERE project=%s", (pid,))
    audit(db, user, "project." + data.action, pid)
    if data.action == "delete":
        db.execute("DELETE FROM projects WHERE id=%s AND org=%s", (pid, user["org"]))
        return {"deleted": True}
    db.execute(
        """UPDATE projects SET goal='',stage='discovery',cycle=gen_random_uuid(),
                  conversation_revision=conversation_revision+1,studio_token=gen_random_uuid()
                  WHERE id=%s""",
        (pid,),
    )
    return present(db, user, pid)


def finish(db, user, p, draft):
    pid = p["id"]
    project, state = snapshot(db, user, pid)
    layout = draft["layout"]
    work = engineer(layout, state["entries"])
    version = latest(db, pid) + 1
    criteria = {
        str(e["seq"]): "Conferir na prévia aprovada — " + e["answer"]
        for e in state["entries"]
        if e["kind"] == "requirement"
    }
    doc = jsonable_encoder(
        {
            **project,
            "entries": state["entries"],
            "revision": state["revision"],
            "ux_revision": state["ux_revision"],
            "criteria": criteria,
            "prototype": draft["version"],
            "layout": layout,
            "checks": work["checks"],
            "scope": "Somente telas e operações demonstradas no protótipo",
        }
    )
    db.execute(
        """INSERT INTO blueprints(project,version,author,document,approved_by,approved_at)
                  VALUES (%s,%s,%s,%s,%s,now())""",
        (pid, version, user["id"], Jsonb(doc), user["id"]),
    )
    db.execute(
        """INSERT INTO studio_apps(project,cycle,version,blueprint,layout,work,author)
                  VALUES (%s,%s,%s,%s,%s,%s,%s)""",
        (
            pid,
            p["cycle"],
            draft["version"],
            version,
            Jsonb(layout),
            Jsonb(work),
            user["id"],
        ),
    )
    set_stage(db, pid, "engineering")
    for job in work["tasks"]:
        audit(db, user, "studio.v" + str(draft["version"]) + "." + job["role"], pid)


def transition(db, user, p, data):
    pid, stage = p["id"], p["stage"]
    text = data.text.strip()
    draft = design(db, pid)
    action = data.action
    if action == "say" and not text:
        raise ValueError("Escreva uma mensagem antes de enviar.")
    if stage == "discovery":
        project, state = snapshot(db, user, pid)
        if action == "say":
            save_turn(
                db, user, p, text, discover(text, state["entries"]), classify(text)
            )
        elif action == "prototype":
            if not p["goal"] and not any(
                e["kind"] in ("fact", "requirement") for e in state["entries"]
            ):
                raise ValueError("Conte primeiro o que você quer criar.")
            layout = generate(p["goal"], state["entries"], project["ux"])
            store_design(db, user, pid, layout, 1)
        else:
            raise ValueError("Crie o protótipo antes de continuar.")
    elif stage == "prototype":
        layout = draft["layout"]
        number = draft["version"]
        if action == "finish":
            if data.design != number or data.confirm != "approve":
                raise ValueError("Confirme a versão do frontend que está na tela.")
            finish(db, user, p, draft)
        elif action == "undo":
            earlier = design(db, pid, 1)
            if not earlier:
                raise ValueError("Não há versão anterior.")
            store_design(db, user, pid, earlier["layout"], number + 1)
            save_turn(
                db,
                user,
                p,
                "Desfazer ajuste",
                f"Restaurei a aparência da versão {earlier['version']}.",
                "note",
            )
        elif action == "refactor":
            removed = refactor(layout)
            if removed:
                store_design(db, user, pid, layout, number + 1)
            save_turn(
                db,
                user,
                p,
                "Revisar estrutura",
                f"Refatoração · {len(layout['pages'])} telas verificadas. "
                f"{removed} definições duplicadas removidas. Formulários e tabelas usam componentes compartilhados.",
                "note",
            )
        elif action == "say":
            updated, removed = adjust(layout, text, data.focus)
            if updated != layout:
                store_design(db, user, pid, updated, number + 1)
                reply = f"Atualizei a prévia para a versão {number + 1}. Confira as telas e os campos antes de concluir."
            elif removed:
                reply = "Esse campo já existe. Mantive uma única definição."
            else:
                reply = "Não alterei a prévia. Tente “adicione a tela de fornecedores”, “adicione a coluna Região em pedidos” ou “use tema escuro”."
            save_turn(db, user, p, text, reply, "note")
        else:
            raise ValueError("Ajuste ou conclua o frontend.")
    elif action == "reopen":
        store_design(db, user, pid, draft["layout"], draft["version"] + 1)
    elif action == "say":
        reply = (
            "O aplicativo local já aceita registros. Para mudar telas, escolha Editar frontend. "
            "Integrações e regras específicas precisam de implementação adicional."
        )
        save_turn(db, user, p, text, reply, "note")
    else:
        raise ValueError("Reabra o frontend para fazer ajustes.")


@router.post("")
def execute(project_id: UUID, data: Command, context=Depends(current)):
    db, user, _ = context
    require_owner(user)
    p = project_row(db, user, project_id)
    if p["studio_token"] != data.token:
        raise HTTPException(
            409, "O projeto mudou em outra aba. Atualize a conversa antes de continuar."
        )
    if data.action in ("reset", "delete"):
        return erase(db, user, p, data)
    try:
        transition(db, user, p, data)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    audit(db, user, "studio." + data.action, project_id)
    record_step(db, user, p, data.action)
    return present(db, user, project_id)
