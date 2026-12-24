"""FORJA: vertical slice local, deterministic and read-only."""
import hashlib
import hmac
import json
import os
import secrets
import sqlite3
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

CAPABILITY = {
    "id": "demo.get_item",
    "side_effect": "read",
    "source": "fixture:stock/v1",
    "input_schema": {"type": "object", "properties": {"item_id": {"type": "string"}}, "required": ["item_id"]},
}
ITEMS = {
    "low": {"stock": 2, "minimum": 5},
    "ok": {"stock": 8, "minimum": 5},
    "invalid": {"stock": 2},
}

class WorkspaceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=100)

class ExecutionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    item_id: str = Field(min_length=1, max_length=100)

def uid():
    return str(uuid4())

def utc():
    return datetime.now(timezone.utc).isoformat()

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def stock_rule(item):
    if any(type(item.get(key)) is not int for key in ("stock", "minimum")):
        raise ValueError("invalid_stock_schema")
    return {"alert": item["stock"] < item["minimum"]}

def invoke_fixture(capability, item_id):
    if capability != CAPABILITY["id"]:
        raise ValueError("tool_not_allowed")
    if item_id not in ITEMS:
        raise ValueError("item_not_found")
    return stock_rule(ITEMS[item_id])

def create_app(db_path=None, admin_token=None):
    path = Path(db_path or os.getenv("FORJA_DB", "forja.db"))
    token = admin_token if admin_token is not None else os.getenv("FORJA_ADMIN_TOKEN", "")
    app = FastAPI(title="FORJA | Núcleo experimental", version="0.1.0")

    @contextmanager
    def db():
        path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(path, timeout=5)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def init_db():
        with db() as conn:
            conn.executescript("""
            CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, token_hash TEXT NOT NULL,
                discovery TEXT NOT NULL DEFAULT 'none'
            );
            CREATE TABLE IF NOT EXISTS versions (
                id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id),
                spec TEXT NOT NULL, status TEXT NOT NULL, validation TEXT, approved_at TEXT
            );
            CREATE TABLE IF NOT EXISTS executions (
                id TEXT PRIMARY KEY, workspace_id TEXT NOT NULL REFERENCES workspaces(id),
                version_id TEXT NOT NULL REFERENCES versions(id), trace_id TEXT NOT NULL,
                status TEXT NOT NULL, result TEXT, error TEXT, duration_ms REAL NOT NULL,
                created_at TEXT NOT NULL
            );
            """)
    # Initialization is explicit and fails visibly if persistence is unavailable.
    init_db()

    def bearer(authorization: str = Header(default="")):
        scheme, _, value = authorization.partition(" ")
        if scheme.lower() != "bearer" or not value:
            raise HTTPException(401, "bearer_required")
        return value

    def admin(value: str = Depends(bearer)):
        if len(token) < 32:
            raise HTTPException(503, "admin_token_not_configured")
        if not hmac.compare_digest(value.encode(), token.encode()):
            raise HTTPException(403, "forbidden")

    def authorize(conn, workspace_id, value):
        row = conn.execute("SELECT * FROM workspaces WHERE id=?", (workspace_id,)).fetchone()
        if not row or not hmac.compare_digest(row["token_hash"], digest(value)):
            raise HTTPException(404, "workspace_not_found")
        return row

    def version(conn, workspace_id, version_id):
        row = conn.execute(
            "SELECT * FROM versions WHERE workspace_id=? AND id=?", (workspace_id, version_id)
        ).fetchone()
        if not row:
            raise HTTPException(404, "version_not_found")
        return row

    def transition(conn, workspace_id, version_id, old, new, extra=None):
        row = version(conn, workspace_id, version_id)
        if row["status"] != old:
            raise HTTPException(409, "invalid_transition")
        changed = conn.execute(
            "UPDATE versions SET status=? WHERE id=? AND workspace_id=? AND status=?",
            (new, version_id, workspace_id, old),
        ).rowcount
        if changed != 1:
            raise HTTPException(409, "concurrent_transition")
        if extra is not None:
            conn.execute("UPDATE versions SET validation=? WHERE id=?", (json.dumps(extra), version_id))
        return {"version_id": version_id, "status": new}

    web = Path(__file__).resolve().parent / "web"
    app.mount("/assets", StaticFiles(directory=web), name="assets")

    @app.get("/", include_in_schema=False)
    def home():
        return FileResponse(web / "index.html", headers={
            "Cache-Control": "no-store",
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
            "X-Content-Type-Options": "nosniff",
        })

    @app.get("/api/v1/workspaces/{workspace_id}/versions")
    def list_versions(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            rows = conn.execute("SELECT id,spec,status,validation,approved_at FROM versions WHERE workspace_id=? ORDER BY rowid DESC LIMIT 100", (workspace_id,)).fetchall()
            return [{**dict(r), "spec": json.loads(r["spec"]), "validation": json.loads(r["validation"]) if r["validation"] else None} for r in rows]

    @app.get("/api/v1/workspaces/{workspace_id}/executions")
    def list_executions(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            rows = conn.execute("SELECT * FROM executions WHERE workspace_id=? ORDER BY created_at DESC LIMIT 100", (workspace_id,)).fetchall()
            return [{**dict(r), "result": json.loads(r["result"]), "tokens": 0} for r in rows]

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "deterministic_fixture", "admin_configured": len(token) >= 32,
                "ollama": "not_integrated"}

    @app.post("/api/v1/workspaces", status_code=201, dependencies=[Depends(admin)])
    def create_workspace(body: WorkspaceInput):
        workspace_id, key = uid(), secrets.token_urlsafe(32)
        with db() as conn:
            conn.execute("INSERT INTO workspaces(id,name,token_hash) VALUES (?,?,?)",
                         (workspace_id, body.name, digest(key)))
        return {"id": workspace_id, "name": body.name, "token": key}

    @app.get("/api/v1/workspaces/{workspace_id}")
    def read_workspace(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            row = authorize(conn, workspace_id, value)
            return {"id": row["id"], "name": row["name"], "discovery": row["discovery"]}

    @app.post("/api/v1/workspaces/{workspace_id}/discoveries")
    def discover(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            row = authorize(conn, workspace_id, value)
            if row["discovery"] == "approved":
                raise HTTPException(409, "already_approved")
            conn.execute("UPDATE workspaces SET discovery='review' WHERE id=?", (workspace_id,))
        return {"status": "review", "capabilities": [CAPABILITY]}

    @app.post("/api/v1/workspaces/{workspace_id}/discoveries/approve")
    def approve_discovery(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            if conn.execute("UPDATE workspaces SET discovery='approved' WHERE id=? AND discovery='review'",
                            (workspace_id,)).rowcount != 1:
                raise HTTPException(409, "invalid_transition")
        return {"status": "approved"}

    @app.post("/api/v1/workspaces/{workspace_id}/agent-proposals", status_code=201)
    def propose(workspace_id: str, value: str = Depends(bearer)):
        with db() as conn:
            row = authorize(conn, workspace_id, value)
            if row["discovery"] != "approved":
                raise HTTPException(409, "discovery_not_approved")
            version_id = uid()
            spec = {"schema_version": 1, "name": "Monitor de estoque",
                    "workspace_id": workspace_id, "execution_mode": "deterministic",
                    "allowed_tools": [CAPABILITY["id"]], "rule": "stock_below_minimum",
                    "budget": {"max_tool_calls": 1, "max_tokens": 0},
                    "permissions": {"write": False, "cross_workspace": False}}
            conn.execute("INSERT INTO versions(id,workspace_id,spec,status) VALUES (?,?,?,'draft')",
                         (version_id, workspace_id, json.dumps(spec)))
        return {"version_id": version_id, "status": "draft", "spec": spec}

    @app.post("/api/v1/workspaces/{workspace_id}/versions/{version_id}/validate")
    def validate(workspace_id: str, version_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            row = version(conn, workspace_id, version_id)
            spec = json.loads(row["spec"])
            cases = [
                {"case": "low", "passed": invoke_fixture(spec["allowed_tools"][0], "low") == {"alert": True}},
                {"case": "ok", "passed": invoke_fixture(spec["allowed_tools"][0], "ok") == {"alert": False}},
            ]
            for label, tool, item_id, expected in [
                ("missing_field", CAPABILITY["id"], "invalid", "invalid_stock_schema"),
                ("forbidden_tool", "other.get_item", "low", "tool_not_allowed"),
            ]:
                try:
                    invoke_fixture(tool, item_id)
                    passed = False
                except ValueError as exc:
                    passed = str(exc) == expected
                cases.append({"case": label, "passed": passed})
            status = "awaiting_approval" if all(case["passed"] for case in cases) else "rejected"
            return {**transition(conn, workspace_id, version_id, "draft", status, cases), "cases": cases}

    @app.post("/api/v1/workspaces/{workspace_id}/versions/{version_id}/approve")
    def approve(workspace_id: str, version_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            result = transition(conn, workspace_id, version_id, "awaiting_approval", "approved")
            conn.execute("UPDATE versions SET approved_at=? WHERE id=?", (utc(), version_id))
        return result

    @app.post("/api/v1/workspaces/{workspace_id}/versions/{version_id}/publish")
    def publish(workspace_id: str, version_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            return transition(conn, workspace_id, version_id, "approved", "published")

    @app.post("/api/v1/workspaces/{workspace_id}/versions/{version_id}/executions", status_code=201)
    def execute(workspace_id: str, version_id: str, body: ExecutionInput, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            row = version(conn, workspace_id, version_id)
            if row["status"] != "published":
                raise HTTPException(409, "version_not_published")
            spec = json.loads(row["spec"])
            start = time.perf_counter()
            error, result = None, None
            try:
                result = invoke_fixture(spec["allowed_tools"][0], body.item_id)
                status = "succeeded"
            except ValueError as exc:
                error, status = str(exc), "failed"
            duration = (time.perf_counter() - start) * 1000
            execution_id, trace_id = uid(), uid()
            conn.execute("INSERT INTO executions VALUES (?,?,?,?,?,?,?,?,?)",
                         (execution_id, workspace_id, version_id, trace_id, status,
                          json.dumps(result), error, duration, utc()))
        return {"id": execution_id, "trace_id": trace_id, "status": status, "result": result,
                "error": error, "duration_ms": duration, "tokens": 0}

    @app.get("/api/v1/workspaces/{workspace_id}/executions/{execution_id}")
    def read_execution(workspace_id: str, execution_id: str, value: str = Depends(bearer)):
        with db() as conn:
            authorize(conn, workspace_id, value)
            row = conn.execute("SELECT * FROM executions WHERE workspace_id=? AND id=?",
                               (workspace_id, execution_id)).fetchone()
            if not row:
                raise HTTPException(404, "execution_not_found")
            result = dict(row)
            result["result"] = json.loads(result["result"])
            result["tokens"] = 0
            return result

    return app
