import json
import sqlite3
from types import ModuleType
from fastapi.testclient import TestClient
from app.services.code.code_service import CodeService

PLAN = {"status": "accept", "execution_order": ["step_1"], "task_steps": ["step_1"]}
IDEA = "Build an expense API using Python and FastAPI with SQLite"

def test_generated_schema_is_reusable_and_indexed(tmp_path):
    output = CodeService().generate(IDEA, PLAN)
    schema = output["files"]["schema.sql"]
    assert schema == CodeService.DATABASE_SCHEMA
    db = tmp_path / "schema-test.sqlite3"
    with sqlite3.connect(db) as connection:
        connection.executescript(schema)
        connection.execute("INSERT INTO records(owner,payload) VALUES (?,?)", ("study", "{}"))
        connection.executescript(schema)
        assert connection.execute("SELECT count(*) FROM records").fetchone() == (1,)
        assert any(row[1] == "records_owner_id" for row in connection.execute("PRAGMA index_list(records)"))
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT owner FROM records").fetchone() == ("study",)

def test_generated_api_route_contract_and_persistent_crud(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("LUMIRA_DATA_DIR", str(tmp_path / "database"))
    monkeypatch.delenv("LUMIRA_DATA_FILE", raising=False)
    response = TestClient(app).post("/code", json={"input": IDEA, "execute": PLAN})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["success"], body
    output = body["data"]["result"]
    # Execute only this fixed repository-authored template fixture, not user or model code.
    source = output["files"]["main.py"]
    assert source == CodeService().generate(IDEA, PLAN)["files"]["main.py"]
    assert "connection=sqlite3.connect" not in source
    manifest = json.loads(output["files"]["api_contract.json"])
    assert manifest["authentication"] == "none"
    assert set(manifest["payload_fields"]) == {"amount", "category"}
    assert manifest["storage"]["schema"] == "schema.sql"
    assert set(output["file_plan"]) == set(output["files"])
    def load():
        module = ModuleType("reviewed_expense_template")
        exec(compile(source, "reviewed_expense_template.py", "exec"), module.__dict__)
        return TestClient(module.app)
    first = load()
    openapi = first.get(manifest["openapi_path"]).json()
    for route in manifest["core_routes"]:
        assert route["method"].lower() in openapi["paths"][route["path"]]
    response = first.post("/expenses", json={"amount": "12", "category": "books"})
    assert response.status_code == 200
    identifier = response.json()["expenses"][0]["id"]
    second = load()
    assert second.get("/expenses").json()[0]["id"] == identifier
    assert second.put(f"/expenses/{identifier}", json={"amount": "15", "category": "books"}).json()["success"]
    assert load().get("/expenses").json()[0]["amount"] == "15"
    assert second.delete(f"/expenses/{identifier}").json()["success"]
    assert load().get("/expenses").json() == []
    assert not (tmp_path / "app.db").exists()
