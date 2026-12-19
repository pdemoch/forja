"""Step records reference versions, never copy user responses into a second history."""

from typing import Literal
from uuid import UUID

from blueprint import require_owner
from control import audit, current
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1/projects/{pid}/journey")


def record_step(db, user, project, action):
    seq = (
        project["conversation_revision"] + 1
        if action in ("say", "undo", "refactor")
        else None
    )
    db.execute(
        """
        INSERT INTO build_steps(project,actor,action,seq,version,release)
        SELECT p.id,%s,%s,%s,d.version,a.id FROM projects p
        LEFT JOIN LATERAL (SELECT version FROM studio_designs WHERE project=p.id
                           ORDER BY version DESC LIMIT 1) d ON true
        LEFT JOIN studio_apps a ON a.project=p.id AND a.cycle=p.cycle AND a.version=d.version
        WHERE p.id=%s""",
        (user["id"], action, seq, project["id"]),
    )


@router.get("")
def journey(pid: UUID, context=Depends(current)):
    db, user, _ = context
    if not db.execute(
        "SELECT id FROM projects WHERE id=%s AND org=%s FOR SHARE", (pid, user["org"])
    ).fetchone():
        raise HTTPException(404, "Projeto não encontrado.")
    steps = db.execute(
        """
        SELECT s.id,s.created,s.action,s.version,d.answer,d.reply,a.blueprint,a.work,
          coalesce((SELECT jsonb_agg(jsonb_build_object('rating',o.rating,'note',o.note,'created',o.created)
                   ORDER BY o.id) FROM observations o WHERE o.step=s.id),'[]') AS feedback
        FROM build_steps s LEFT JOIN discovery d ON d.project=s.project AND d.seq=s.seq
        LEFT JOIN studio_apps a ON a.id=s.release
        WHERE s.project=%s ORDER BY s.id""",
        (pid,),
    ).fetchall()
    designs = db.execute(
        "SELECT version,layout FROM studio_designs WHERE project=%s", (pid,)
    ).fetchall()
    return {
        "steps": steps,
        "layouts": {str(d["version"]): d["layout"] for d in designs},
    }


class Feedback(BaseModel):
    rating: Literal["easy", "unclear", "blocked"]
    note: str = Field(max_length=1200, default="")


@router.post("/{step}", status_code=201)
def observe(pid: UUID, step: int, data: Feedback, context=Depends(current)):
    db, user, _ = context
    require_owner(user)
    row = db.execute(
        """
        INSERT INTO observations(step,actor,rating,note)
        SELECT s.id,%s,%s,%s FROM build_steps s JOIN projects p ON p.id=s.project
        WHERE s.id=%s AND s.project=%s AND p.org=%s
        RETURNING rating,note,created""",
        (user["id"], data.rating, data.note.strip(), step, pid, user["org"]),
    ).fetchone()
    if not row:
        raise HTTPException(404, "Etapa não encontrada.")
    audit(db, user, "journey.feedback", pid)
    return row
