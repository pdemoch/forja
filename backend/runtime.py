"""Per-project data for applications built by the Studio."""

from typing import Annotated
from uuid import UUID

from blueprint import require_owner
from control import audit, current
from fastapi import APIRouter, Depends, HTTPException
from psycopg.types.json import Jsonb
from record_fields import Record, validate_fields

router = APIRouter(prefix="/api/v1/apps")


def resolve(db, user, app_id, write=False):
    if write:
        require_owner(user)
    app = db.execute(
        """SELECT a.*,p.name FROM studio_apps a JOIN projects p ON p.id=a.project
                        WHERE a.id=%s AND p.org=%s FOR SHARE OF p""",
        (app_id, user["org"]),
    ).fetchone()
    if not app:
        raise HTTPException(404, "Aplicativo não encontrado.")
    if (
        write
        and db.execute(
            """SELECT 1 FROM studio_apps WHERE project=%s AND cycle=%s AND version>%s""",
            (app["project"], app["cycle"], app["version"]),
        ).fetchone()
    ):
        raise HTTPException(409, "Há uma versão mais nova. Reabra o aplicativo.")
    return app


@router.get("/{app_id}")
def open_app(app_id: UUID, context: Annotated[tuple, Depends(current)]):
    db, user, _ = context
    app = resolve(db, user, app_id)
    rows = db.execute(
        """SELECT id,entity,fields,revision FROM app_records
        WHERE project=%s AND cycle=%s ORDER BY changed DESC""",
        (app["project"], app["cycle"]),
    ).fetchall()
    visible = {}
    for page in app["layout"]["pages"]:
        visible[page["id"]] = [
            {
                "id": r["id"],
                "revision": r["revision"],
                "fields": {
                    f["id"]: r["fields"].get(f["id"], "") for f in page["fields"]
                },
            }
            for r in rows
            if r["entity"] == page["id"]
        ]
    return {
        "name": app["name"],
        "layout": app["layout"],
        "records": visible,
        "work": app["work"],
    }


@router.post("/{app_id}/{entity}", status_code=201)
@router.put("/{app_id}/{entity}/{row_id}")
def save(
    app_id: UUID,
    entity: str,
    data: Record,
    context: Annotated[tuple, Depends(current)],
    row_id: UUID | None = None,
):
    db, user, _ = context
    app = resolve(db, user, app_id, True)
    page = next((p for p in app["layout"]["pages"] if p["id"] == entity), None)
    if not page:
        raise HTTPException(404, "Tela não encontrada.")
    fields = validate_fields(page, data.fields)
    scope = (app["project"], app["cycle"], entity)
    if row_id:
        result = db.execute(
            """UPDATE app_records SET fields=fields||%s,revision=revision+1,changed=now()
            WHERE project=%s AND cycle=%s AND entity=%s AND id=%s AND revision=%s RETURNING id""",
            (Jsonb(fields), *scope, row_id, data.revision),
        ).fetchone()
        if not result:
            raise HTTPException(409, "O registro mudou. Reabra o aplicativo.")
    else:
        result = db.execute(
            """INSERT INTO app_records(project,cycle,entity,fields)
            VALUES (%s,%s,%s,%s) RETURNING id""",
            (*scope, Jsonb(fields)),
        ).fetchone()
    audit(db, user, "record.updated" if row_id else "record.created", result["id"])
    return result


@router.delete("/{app_id}/{entity}/{row_id}")
def delete(
    app_id: UUID,
    entity: str,
    row_id: UUID,
    revision: int,
    context: Annotated[tuple, Depends(current)],
):
    db, user, _ = context
    app = resolve(db, user, app_id, True)
    if entity not in app["work"]["schema"]:
        raise HTTPException(404, "Tela não encontrada.")
    if not db.execute(
        """DELETE FROM app_records WHERE project=%s AND cycle=%s AND entity=%s
                        AND id=%s AND revision=%s""",
        (app["project"], app["cycle"], entity, row_id, revision),
    ).rowcount:
        raise HTTPException(409, "O registro mudou. Reabra o aplicativo.")
    audit(db, user, "record.deleted", row_id)
    return {"ok": True}
