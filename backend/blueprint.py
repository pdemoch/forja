from uuid import UUID

from control import audit, current
from discovery import snapshot
from fastapi import APIRouter, Depends, HTTPException
from fastapi.encoders import jsonable_encoder
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/projects/{project_id}/blueprints")


class Draft(BaseModel):
    previous: int = Field(ge=0)
    revision: int
    ux_revision: int | None
    criteria: dict[str, str]


def require_owner(user):
    if user["role"] != "owner":
        raise HTTPException(403, "Apenas responsáveis podem versionar ou aprovar.")


def source(state):
    return state["revision"], state["ux_revision"]


def latest(db, project_id):
    return db.execute(
        "SELECT coalesce(max(version),0) AS version FROM blueprints WHERE project=%s",
        (project_id,),
    ).fetchone()["version"]


@router.get("")
def versions(project_id: UUID, context=Depends(current)):
    db, user, _ = context
    snapshot(db, user, project_id)
    return db.execute(
        """SELECT version,document,approved_at,created FROM blueprints
                         WHERE project=%s ORDER BY version DESC""",
        (project_id,),
    ).fetchall()


@router.post("", status_code=201)
def draft(project_id: UUID, data: Draft, context=Depends(current)):
    db, user, _ = context
    require_owner(user)
    project, state = snapshot(db, user, project_id, True)
    if (
        source(state) != (data.revision, data.ux_revision)
        or latest(db, project_id) != data.previous
    ):
        raise HTTPException(
            409, "Atualize a conversa e reabra o Blueprint antes de salvar."
        )
    required = {str(r["seq"]) for r in state["entries"] if r["kind"] == "requirement"}
    if (
        not required
        or set(data.criteria) != required
        or any(
            not value.strip() or len(value) > 600 for value in data.criteria.values()
        )
    ):
        raise HTTPException(422, "Informe um critério de aceite para cada requisito.")
    doc = jsonable_encoder(
        {
            **project,
            "entries": state["entries"],
            "criteria": data.criteria,
            "revision": data.revision,
            "ux_revision": data.ux_revision,
        }
    )
    row = db.execute(
        """INSERT INTO blueprints(project,version,author,document)
                        VALUES (%s,%s,%s,%s) RETURNING version,document,approved_at,created""",
        (project_id, data.previous + 1, user["id"], Jsonb(doc)),
    ).fetchone()
    audit(db, user, "blueprint.created.v" + str(row["version"]), project_id)
    return row


@router.post("/{version}/approve")
def approve(project_id: UUID, version: int, context=Depends(current)):
    db, user, _ = context
    require_owner(user)
    _, state = snapshot(db, user, project_id, True)
    if latest(db, project_id) != version:
        raise HTTPException(409, "Revise a versão mais recente.")
    row = db.execute(
        """UPDATE blueprints SET approved_by=%s,approved_at=now()
                        WHERE project=%s AND version=%s AND approved_at IS NULL
                        AND (document->>'revision')::int=%s
                        AND (document->>'ux_revision')::int IS NOT DISTINCT FROM %s::int
                        RETURNING version,document,approved_at,created""",
        (user["id"], project_id, version, *source(state)),
    ).fetchone()
    if not row:
        raise HTTPException(
            409, "Versão já aprovada ou desatualizada. Reabra a conversa e revise."
        )
    audit(db, user, "blueprint.approved.v" + str(version), project_id)
    return row
