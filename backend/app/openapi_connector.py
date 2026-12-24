"""Restricted local OpenAPI discovery. No business endpoint invocation."""
import json
import os
import time
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, SecretStr

MAX_BYTES = 2_000_000
METHODS = {"get", "head", "post", "put", "patch", "delete", "options", "trace"}

class ConnectorInput(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)
    url: str = Field(min_length=1, max_length=500)
    bearer_token: SecretStr | None = None

class ScopeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    capability_ids: list[str] = Field(min_length=1, max_length=200)

def check_url(url):
    allowed = {s.strip() for s in os.getenv("FORJA_OPENAPI_ALLOWLIST", "").split(",") if s.strip()}
    try:
        p = urlsplit(url)
        valid = (p.scheme == "http" and p.hostname == "127.0.0.1"
                 and p.port is not None and 1 <= p.port <= 65535
                 and p.netloc == f"127.0.0.1:{p.port}"
                 and p.path.startswith("/") and not p.query and not p.fragment
                 and not p.username and not p.password and url in allowed
                 and not any(ch.isspace() for ch in url))
    except ValueError:
        valid = False
    if not valid:
        raise HTTPException(403, "openapi_url_not_allowed_by_local_admin")
    return url

def read_document(url, bearer_token=None):
    check_url(url)
    headers = {"Accept": "application/json", "Accept-Encoding": "identity"}
    if bearer_token:
        if len(bearer_token) > 4096 or any(ord(c) < 33 or ord(c) > 126 for c in bearer_token):
            raise HTTPException(422, "invalid_api_token")
        headers["Authorization"] = "Bearer " + bearer_token
    chunks, size, started = [], 0, time.monotonic()
    try:
        with httpx.Client(follow_redirects=False, trust_env=False, timeout=5.0) as client:
            with client.stream("GET", url, headers=headers) as response:
                if response.status_code != 200:
                    raise HTTPException(502, "openapi_document_http_" + str(response.status_code))
                if response.headers.get("content-encoding", "identity").lower() != "identity":
                    raise HTTPException(422, "compressed_document_not_supported")
                for chunk in response.iter_raw(chunk_size=8192):
                    size += len(chunk)
                    if size > MAX_BYTES or time.monotonic() - started > 10:
                        raise HTTPException(422, "openapi_document_limit_exceeded")
                    chunks.append(chunk)
        return json.loads(b"".join(chunks))
    except (httpx.HTTPError, UnicodeError, ValueError, RecursionError):
        raise HTTPException(502, "openapi_document_unavailable_or_invalid")

def short(value, fallback, limit=200):
    return value[:limit] if isinstance(value, str) and value.strip() else fallback

def catalog_from_document(doc):
    if not isinstance(doc, dict) or not str(doc.get("openapi", "")).startswith("3.") or not isinstance(doc.get("paths"), dict):
        raise HTTPException(422, "openapi_3_json_required")
    info = doc.get("info")
    info = info if isinstance(info, dict) else {}
    capabilities = []
    for path, operations in sorted(doc["paths"].items()):
        if not path.startswith("/") or len(path) > 300 or not isinstance(operations, dict):
            continue
        for method, op in sorted(operations.items()):
            if method not in METHODS or not isinstance(op, dict) or "$ref" in op:
                continue
            if len(capabilities) >= 200:
                raise HTTPException(422, "openapi_catalog_exceeds_200_operations")
            tags = op.get("tags")
            group = short(tags[0], "Outras capacidades", 80) if isinstance(tags, list) and tags else "Outras capacidades"
            capabilities.append({"id": method.upper() + " " + path,
                                 "method": method.upper(), "path": path,
                                 "summary": short(op.get("summary"), path),
                                 "group": group, "candidate_read": method in {"get", "head"}})
    if not capabilities:
        raise HTTPException(422, "openapi_no_supported_operations")
    return {"title": short(info.get("title"), "API sem título"),
            "api_version": short(info.get("version"), "sem versão", 80),
            "capabilities": capabilities}

def scan_document(url, bearer_token=None):
    return catalog_from_document(read_document(url, bearer_token))
