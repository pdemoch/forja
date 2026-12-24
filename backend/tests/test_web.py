from fastapi.testclient import TestClient
from app.main import create_app

def test_web_and_scoped_lists(tmp_path):
    token = "test-admin-token-not-for-production-123456789"
    client = TestClient(create_app(tmp_path / "ui.db", token))
    page = client.get("/")
    assert page.status_code == 200
    assert "Grande Forja" in page.text
    assert "DIAGNÓSTICO DO AGENTE" in page.text
    assert 'id="agentCard"' in page.text
    assert "Contrato técnico do agente (JSON)" in page.text
    assert client.get("/assets/forge.svg").status_code == 200
    assert "Content-Security-Policy" in page.headers
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/assets/style.css").status_code == 200
    admin = {"Authorization": "Bearer " + token}
    a = client.post("/api/v1/workspaces", headers=admin, json={"name":"A"}).json()
    b = client.post("/api/v1/workspaces", headers=admin, json={"name":"B"}).json()
    ha = {"Authorization": "Bearer " + a["token"]}
    hb = {"Authorization": "Bearer " + b["token"]}
    path = "/api/v1/workspaces/" + a["id"]
    for resource in ("/versions", "/executions"):
        assert client.get(path+resource, headers=ha).json() == []
        assert client.get(path+resource, headers=hb).status_code == 404
    client.post(path+"/discoveries", headers=ha)
    client.post(path+"/discoveries/approve", headers=ha)
    v = client.post(path+"/agent-proposals", headers=ha).json()
    assert client.get(path+"/versions", headers=ha).json()[0]["id"] == v["version_id"]
