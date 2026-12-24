import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app.main import create_app
from app import openapi_connector as connector
from examples.inventory_api import app as example

URL = "http://127.0.0.1:8001/openapi.json"
ADMIN = "test-admin-token-not-for-production-123456789"

def auth(token):
    return {"Authorization": "Bearer " + token}

def test_allowlist(monkeypatch):
    monkeypatch.setenv("FORJA_OPENAPI_ALLOWLIST", URL)
    assert connector.check_url(URL) == URL
    for url in ["http://localhost:8001/openapi.json", "http://169.254.169.254/openapi.json",
                "http://127.0.0.1:8001/other", URL+"?x=1", "http://127.0.0.1:8002/openapi.json"]:
        with pytest.raises(HTTPException) as e:
            connector.check_url(url)
        assert e.value.status_code == 403

def test_real_schema_scope_and_isolation(tmp_path, monkeypatch):
    monkeypatch.setenv("FORJA_OPENAPI_ALLOWLIST", URL)
    doc = TestClient(example).get("/openapi.json").json()
    monkeypatch.setattr(connector, "read_document", lambda url, bearer_token=None: doc)
    client = TestClient(create_app(tmp_path/"db", ADMIN))
    def create(kind):
        r = client.post("/api/v1/workspaces", headers=auth(ADMIN), json={"name":"Sistema","kind":kind})
        assert r.status_code == 201
        w = r.json()
        return "/api/v1/workspaces/"+w["id"], auth(w["token"])
    a, ha = create("external")
    b, hb = create("external")
    d, hd = create("demo")
    assert client.post(a+"/discoveries", headers=ha).status_code == 409
    assert client.post(a+"/discoveries/approve", headers=ha).status_code == 409
    assert client.post(a+"/agent-proposals", headers=ha).status_code == 409
    assert client.post(d+"/connectors", headers=hd, json={"url":URL}).status_code == 409
    response = client.post(a+"/connectors", headers=ha, json={"url":URL,"bearer_token":"temporary-secret"})
    assert response.status_code == 201
    assert "temporary-secret" not in response.text
    c = response.json()
    assert len(c["capabilities"]) == 4 and c["status"] == "review"
    assert client.get(a+"/connectors", headers=hb).status_code == 404
    assert client.get(b+"/connectors", headers=hb).json() == []
    suffix = "/connectors/"+c["id"]+"/approve"
    assert client.post(b+suffix, headers=hb, json={"capability_ids":["GET /products"]}).status_code == 404
    assert client.post(a+suffix, headers=ha, json={"capability_ids":["POST /products"]}).status_code == 422
    approved = client.post(a+suffix, headers=ha, json={"capability_ids":["GET /products"]})
    assert approved.json()["approved"] == ["GET /products"]
    restarted = TestClient(create_app(tmp_path/"db", ADMIN))
    assert restarted.get(a+"/connectors", headers=ha).json()[0]["status"] == "approved"

def test_no_external_refs():
    doc = {"openapi":"3.1.0","paths":{"/remote":{"$ref":"http://example.invalid/schema"},"/local":{"get":{"summary":"Local"}}}}
    caps = connector.catalog_from_document(doc)["capabilities"]
    assert [c["id"] for c in caps] == ["GET /local"]
