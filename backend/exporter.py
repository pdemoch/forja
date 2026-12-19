"""Build a source archive from approved UI settings only."""

import json
from io import BytesIO
from pathlib import Path
from typing import Annotated
from uuid import UUID
from zipfile import ZIP_DEFLATED, ZipFile

from blueprint import require_owner
from control import current
from fastapi import APIRouter, Depends, Response
from runtime import resolve

router = APIRouter(prefix="/api/v1/apps")
ROOT = Path(__file__).resolve().parent
FILES = (
    "README.md",
    "Dockerfile",
    "compose.yaml",
    "start.py",
    "schema.sql",
    "backend/main.py",
    "backend/requirements.txt",
    "frontend/main.tsx",
    "frontend/index.html",
    "frontend/app.css",
)
UI = (
    "Surface.tsx",
    "api.ts",
    "surface.css",
    "interaction.css",
    "package.json",
    "package-lock.json",
)


def archive(app):
    src = ROOT / "export_ui"
    if not src.is_dir():
        src = ROOT.parent / "frontend"
    metadata = {key: app[key] for key in ("name", "version", "layout")}
    buf = BytesIO()
    with ZipFile(buf, "w", compression=ZIP_DEFLATED) as out:
        for name in FILES:
            out.write(ROOT / "standalone" / name, name)
        for name in UI:
            out.write(src / name, "frontend/" + name)
        out.write(ROOT / "record_fields.py", "backend/record_fields.py")
        out.writestr(
            "backend/application.json",
            json.dumps(metadata, ensure_ascii=False, indent=2),
        )
        out.writestr(".gitignore", ".env\nnode_modules/\ndist/\n__pycache__/\n")
        out.writestr(
            ".dockerignore",
            ".env\n.git/\n**/node_modules/\n**/dist/\n**/__pycache__/\n",
        )
    return buf.getvalue()


@router.get("/{app_id}/source")
def download(app_id: UUID, context: Annotated[tuple, Depends(current)]):
    db, user, _ = context
    require_owner(user)
    app = resolve(db, user, app_id)
    return Response(
        archive(app),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="app-{app_id}-v{app["version"]}.zip"'
        },
    )
