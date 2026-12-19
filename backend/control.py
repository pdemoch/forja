import hashlib
import secrets
from typing import Annotated, Literal
from uuid import UUID

import psycopg
import redis
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, SecretStr

router = APIRouter(prefix="/api/v1")


def connection():
    return psycopg.connect(
        host="db", user="forja", connect_timeout=3, row_factory=dict_row
    )


class Credentials(BaseModel):
    email: str = Field(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: SecretStr = Field(min_length=12, max_length=128)
    organization: str | None = Field(default=None, max_length=80)


class Project(BaseModel):
    name: str = Field(max_length=80, pattern=r"\S")
    goal: str = Field(default="", max_length=600)


def digest(value):
    return hashlib.sha256(value.encode()).digest()


def derive(password, salt):
    return hashlib.scrypt(
        password.get_secret_value().encode(),
        salt=bytes.fromhex(salt),
        n=131072,
        r=8,
        p=1,
        maxmem=256 * 1024 * 1024,
    ).hex()


def audit(db, user, action, target):
    db.execute(
        "INSERT INTO events(org,actor,action,target) VALUES (%s,%s,%s,%s)",
        (user["org"], user["id"], action, target),
    )


def current(request: Request):
    with connection() as db:
        token = digest(request.cookies.get("forja", ""))
        user = db.execute(
            """SELECT a.id,a.email,a.role,a.org,o.name AS organization
            FROM sessions s JOIN accounts a ON s.account=a.id
            JOIN organizations o ON o.id=a.org WHERE token=%s AND expires>now()""",
            (token,),
        ).fetchone()
        if not user:
            raise HTTPException(401, "Entre novamente para continuar.")
        yield db, user, token


@router.post("/session")
def enter(data: Credentials, response: Response):
    email = data.email.lower()
    with redis.Redis(host="cache", socket_timeout=3) as cache:
        key = "attempts:" + digest(email).hex()
        count, _ = cache.pipeline().incr(key).expire(key, 60, nx=True).execute()
        if count > 8:
            raise HTTPException(429, "Aguarde um minuto e tente novamente.")
    try:
        with connection() as db:
            if data.organization is not None:
                name = data.organization.strip()
                if not name:
                    raise HTTPException(422, "Informe uma organização.")
                salt = secrets.token_hex(16)
                stored = salt + "." + derive(data.password, salt)
                org = db.execute(
                    "INSERT INTO organizations(name) VALUES (%s) RETURNING id", (name,)
                ).fetchone()["id"]
                user = db.execute(
                    """INSERT INTO accounts(email,password_hash,org,role)
                    VALUES (%s,%s,%s,'owner') RETURNING id,org""",
                    (email, stored, org),
                ).fetchone()
                audit(db, user, "organization.created", org)
            else:
                user = db.execute(
                    "SELECT * FROM accounts WHERE email=%s", (email,)
                ).fetchone()
                salt, expected = (
                    user["password_hash"].split(".") if user else ("00" * 16, "")
                )
                if not secrets.compare_digest(derive(data.password, salt), expected):
                    raise HTTPException(401, "Confira seu e-mail e sua senha.")
            token = secrets.token_urlsafe(32)
            db.execute(
                "DELETE FROM sessions WHERE account=%s AND expires<=now()",
                (user["id"],),
            )
            db.execute(
                "INSERT INTO sessions(token,account) VALUES (%s,%s)",
                (digest(token), user["id"]),
            )
            audit(db, user, "login", user["id"])
    except psycopg.errors.UniqueViolation:
        raise HTTPException(409, "E-mail já cadastrado. Use Entrar.") from None
    response.set_cookie("forja", token, httponly=True, samesite="strict", max_age=28800)
    return {"ok": True}


@router.delete("/session")
def leave(response: Response, context=Depends(current)):
    db, user, token = context
    db.execute("DELETE FROM sessions WHERE token=%s", (token,))
    audit(db, user, "logout", user["id"])
    response.delete_cookie("forja")
    return {"ok": True}


@router.get("/workspace")
def workspace(context=Depends(current)):
    db, user, _ = context
    projects = db.execute(
        """SELECT id,name,goal,stage,
        (SELECT profile FROM project_experience WHERE project=projects.id
         ORDER BY revision DESC LIMIT 1) AS experience FROM projects
        WHERE org=%s ORDER BY created DESC""",
        (user["org"],),
    ).fetchall()
    return {"user": user, "projects": projects}


@router.post("/projects", status_code=201)
def create(project: Project, context=Depends(current)):
    db, user, _ = context
    if user["role"] != "owner":
        raise HTTPException(403, "Somente responsáveis podem criar projetos.")
    try:
        item = db.execute(
            """INSERT INTO projects(org,name,goal)
            VALUES (%s,%s,%s) RETURNING id,name,goal,stage""",
            (user["org"], project.name.strip(), project.goal.strip()),
        ).fetchone()
    except psycopg.errors.UniqueViolation:
        raise HTTPException(
            409, "Esse projeto já existe. Escolha outro nome."
        ) from None
    audit(db, user, "project.created", item["id"])
    return item


Answer = Annotated[str, Field(max_length=400, pattern=r"\S")]


class Experience(BaseModel):
    revision: int = Field(ge=0, lt=2147483647)
    audience: Answer
    task: Answer
    devices: Answer
    visual: Answer
    interaction: Answer
    accessibility: Answer
    motion: Literal["subtle", "balanced", "expressive"]


@router.put("/projects/{project_id}/experience")
def save_experience(project_id: UUID, data: Experience, context=Depends(current)):
    db, user, _ = context
    if user["role"] != "owner":
        raise HTTPException(403, "Somente responsáveis podem alterar o perfil.")
    project = db.execute(
        "SELECT id,stage FROM projects WHERE id=%s AND org=%s FOR UPDATE",
        (project_id, user["org"]),
    ).fetchone()
    if not project:
        raise HTTPException(404, "Projeto não encontrado.")
    if project["stage"] != "discovery":
        raise HTTPException(
            409, "O protótipo já foi criado. Peça ajustes no chat do projeto."
        )
    latest = db.execute(
        """SELECT coalesce(max(revision),0) AS revision
                           FROM project_experience WHERE project=%s""",
        (project_id,),
    ).fetchone()
    if latest["revision"] != data.revision:
        raise HTTPException(
            409, "O perfil mudou. Copie suas alterações e recarregue a página."
        )
    profile = data.model_dump()
    profile["revision"] += 1
    db.execute(
        """INSERT INTO project_experience(project,revision,author,profile)
                  VALUES (%s,%s,%s,%s)""",
        (project_id, profile["revision"], user["id"], Jsonb(profile)),
    )
    audit(db, user, "experience.saved", project_id)
    return profile
