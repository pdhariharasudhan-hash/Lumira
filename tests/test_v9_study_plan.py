from datetime import datetime,timezone
from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.v9_study_plan import study_plan
from app.services.personal.v9_insight_service import study_insights

def test_plan_respects_capacity_due_dates_and_does_not_change_cards(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    service=StudyReview()
    for i in range(4):service.add("Math",f"Question {i}",str(i))
    def dates(data):
        for r,d in zip(data["cards"],["2026-12-15","2026-12-17","2026-12-18","2026-12-22"]):
            r["due_at"]=d+"T08:00:00+00:00"
    service.store.update(dates,service.default())
    before=service.store.read(service.default())
    report=study_plan(2,1,330,datetime(2026,12,17,8,tzinfo=timezone.utc))
    assert [len(d["cards"]) for d in report["days"]]==[1,1]
    assert report["deferred"]==1 and report["later"]==1
    assert all("answer" not in r for d in report["days"] for r in d["cards"])
    assert service.store.read(service.default())==before
    c=TestClient(app)
    assert c.get("/v9-insights/study-plan?days=0").status_code==422
    assert c.get("/v9-insights/study-plan?days=2&cards_per_day=1").status_code==200

def test_safe_science_and_math_exercises(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    for topic,answer in [("physics: average speed","4"),("chemistry: atomic numbers","8"),("quadratic equations","4")]:
        exercise=study_insights(topic)["exercise"]
        assert exercise["answer"]==answer
        assert exercise["explanation"]
    c=TestClient(app)
    assert c.get("/v9-insights/study",params={"topic":"physics: average speed"}).status_code==200
