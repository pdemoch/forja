"""Standalone application. The approved interface is stored with its source."""

import json
import os
import secrets
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from record_fields import Record, validate_fields
from starlette.middleware.trustedhost import TrustedHostMiddleware

spec = json.loads(Path("application.json").read_text(encoding="utf8"))
pages = {page["id"]: page for page in spec["layout"]["pages"]}
password = os.environ["APP_PASSWORD"]
if len(password) < 16:
    raise RuntimeError("Configure uma senha com pelo menos 16 caracteres.")


def authorize(credentials: Annotated[HTTPBasicCredentials, Depends(HTTPBasic())]):
    if credentials.username != "admin" or not secrets.compare_digest(
        credentials.password.encode(), password.encode()
    ):
        raise HTTPException(
            401, "Confira o usuário e a senha.", headers={"WWW-Authenticate": "Basic"}
        )


app = FastAPI(
    docs_url=None, redoc_url=None, openapi_url=None, dependencies=[Depends(authorize)]
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
base = "/api/v1/apps/local"


@app.middleware("http")
async def policy(request: Request, call_next):
    if (
        request.method not in ("GET", "HEAD")
        and request.headers.get("x-forja") != "studio"
    ):
        return JSONResponse({"detail": "Solicitação inválida."}, 403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


def connection():
    return psycopg.connect(
        host="db", user="app", dbname="app", row_factory=dict_row, connect_timeout=4
    )


@app.get("/")
def home():
    return FileResponse("dist/index.html")


@app.get(base)
def load():
    data = {key: [] for key in pages}
    with connection() as db:
        for row in db.execute(
            "SELECT id,entity,revision,fields FROM records ORDER BY changed DESC"
        ):
            if row["entity"] in data:
                data[row.pop("entity")].append(row)
    return {**spec, "records": data}


def check_page(entity):
    if entity not in pages:
        raise HTTPException(404, "Tela desconhecida.")
    return pages[entity]


@app.post(base + "/{entity}", status_code=201)
@app.put(base + "/{entity}/{row_id}")
def save(entity: str, data: Record, row_id: UUID | None = None):
    values = Jsonb(validate_fields(check_page(entity), data.fields))
    with connection() as db:
        if row_id:
            result = db.execute(
                """UPDATE records SET fields=%s,revision=revision+1,changed=now()
                WHERE entity=%s AND id=%s AND revision=%s RETURNING id""",
                (values, entity, row_id, data.revision),
            ).fetchone()
        else:
            result = db.execute(
                "INSERT INTO records(entity,fields) VALUES (%s,%s) RETURNING id",
                (entity, values),
            ).fetchone()
        if not result:
            raise HTTPException(
                409, "Registro alterado. Atualize a página para conferir."
            )
        return result


@app.delete(base + "/{entity}/{row_id}")
def remove(entity: str, row_id: UUID, revision: int):
    check_page(entity)
    with connection() as db:
        if not db.execute(
            "DELETE FROM records WHERE entity=%s AND id=%s AND revision=%s",
            (entity, row_id, revision),
        ).rowcount:
            raise HTTPException(
                409, "Registro alterado. Atualize a página para conferir."
            )
    return {"deleted": True}


app.mount("/assets", StaticFiles(directory="dist/assets"))
