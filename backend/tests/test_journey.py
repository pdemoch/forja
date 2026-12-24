from fastapi.testclient import TestClient
from app.main import create_app

ADMIN = "test-admin-token-not-for-production-123456789"

def auth(token):
    return {"Authorization": "Bearer " + token}

def test_journey_and_isolation(tmp_path):
    db = tmp_path / "forja.db"
    client = TestClient(create_app(db, ADMIN))
    assert client.get("/health").json()["status"] == "ok"
    assert client.post("/api/v1/workspaces", json={"name":"A"}).status_code == 401
    a = client.post("/api/v1/workspaces", json={"name":"A"}, headers=auth(ADMIN)).json()
    b = client.post("/api/v1/workspaces", json={"name":"B"}, headers=auth(ADMIN)).json()
    base = "/api/v1/workspaces/" + a["id"]
    ha, hb = auth(a["token"]), auth(b["token"])
    assert client.get(base, headers=hb).status_code == 404
    assert client.post(base+"/agent-proposals", headers=ha).status_code == 409
    assert client.post(base+"/discoveries", headers=ha).json()["status"] == "review"
    assert client.post(base+"/discoveries/approve", headers=ha).status_code == 200
    proposal = client.post(base+"/agent-proposals", headers=ha).json()
    version = base+"/versions/"+proposal["version_id"]
    assert client.post(version+"/publish", headers=ha).status_code == 409
    assert client.post(version+"/validate", headers=hb).status_code == 404
    assert client.post(version+"/executions", headers=ha, json={"item_id":"low"}).status_code == 409
    validation = client.post(version+"/validate", headers=ha).json()
    assert all(case["passed"] for case in validation["cases"])
    assert client.post(version+"/approve", headers=ha).status_code == 200
    assert client.post(version+"/publish", headers=ha).status_code == 200
    low = client.post(version+"/executions", headers=ha, json={"item_id":"low"}).json()
    assert low["result"] == {"alert": True} and low["tokens"] == 0
    ok = client.post(version+"/executions", headers=ha, json={"item_id":"ok"}).json()
    assert ok["result"] == {"alert": False}
    invalid = client.post(version+"/executions", headers=ha, json={"item_id":"invalid"}).json()
    assert invalid["status"] == "failed"
    assert client.post(version+"/validate", headers=ha).status_code == 409
    path = base+"/executions/"+low["id"]
    assert client.get(path, headers=hb).status_code == 404
    bpath = "/api/v1/workspaces/"+b["id"]+"/executions/"+low["id"]
    assert client.get(bpath, headers=hb).status_code == 404
    restarted = TestClient(create_app(db, ADMIN))
    assert restarted.get(path, headers=ha).json()["result"] == {"alert": True}

def test_unconfigured_admin(tmp_path):
    client = TestClient(create_app(tmp_path/"db.sqlite", ""))
    assert client.post("/api/v1/workspaces", json={"name":"A"}, headers=auth("guess")).status_code == 503
