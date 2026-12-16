from fastapi.testclient import TestClient
from app.services.personal.budget_service import BudgetService


def test_exact_local_budget_arithmetic_and_void(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    def add(kind, amount, category="other", day="2026-12-16"):
        response = client.post("/personal-budget", json={"kind": kind, "amount_minor": amount,
                                "category": category, "day": day})
        assert response.status_code == 201, response.text
        return response.json()["entry"]
    add("income", 10005)
    first = add("expense", 1001, "education")
    add("expense", 2002, "food")
    add("expense", 9999, day="2026-11-30")
    data = client.get("/personal-budget?month=2026-12").json()["budget"]
    assert (data["income_minor"], data["expense_minor"], data["balance_minor"]) == (10005, 3003, 7002)
    assert data["expense_categories"] == {"education": 1001, "food": 2002}
    assert client.post("/personal-budget/" + first["entry_id"] + "/void").json()["success"]
    assert BudgetService().month("2026-12")["balance_minor"] == 8003
    assert len(BudgetService().month("2026-12")["entries"]) == 3
    for invalid in (True, 0, -1, 1.2, "123"):
        assert client.post("/personal-budget", json={"kind": "expense", "amount_minor": invalid,
                "category": "food", "day": "2026-12-16"}).status_code == 422
    assert client.get("/personal-budget?month=2026-13").status_code == 422


def test_budget_corruption_fails_closed(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "memory" / "personal_budget.json"
    path.parent.mkdir(exist_ok=True)
    raw = '{"schema_version":1,"entries":[false]}'
    path.write_text(raw, encoding="utf-8")
    client = TestClient(app)
    assert client.get("/personal-budget?month=2026-12").status_code == 503
    assert client.post("/personal-budget", json={"kind":"income","amount_minor":100,"category":"other","day":"2026-12-16"}).status_code == 503
    assert path.read_text(encoding="utf-8") == raw


def test_main_brain_budget_summary_reads_only_aggregate_values(tmp_path, monkeypatch):
    from app.services.brain.brain_service import BrainService
    from app.services.brain.brain_request import BrainRequest
    monkeypatch.chdir(tmp_path)
    service = BudgetService()
    service.add("income", 25000, "other", "2026-12-16", "Private note")
    service.add("expense", 1205, "education", "2026-12-16")
    before = service.store.path.read_bytes()
    response = BrainService().execute(BrainRequest(message="Search saved local budget totals", metadata={
        "execute_capability": "budget_summary", "capability_payload": {"month":"2026-12"}, "autonomous":False}))
    assert response.success, response.error
    result = response.state.execution_result
    assert result["read_only"] is True and result["budget"]["balance_minor"] == 23795
    assert "entries" not in result["budget"]
    assert service.store.path.read_bytes() == before
