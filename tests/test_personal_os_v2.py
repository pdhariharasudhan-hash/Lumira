from datetime import UTC, datetime
from fastapi.testclient import TestClient
from app.services.personal.personal_os_service import PersonalMemory, DailyAssistant
from app.services.conversation.conversation_context_service import ConversationContextService
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.personal.calendar_service import CalendarService
from app.services.memory.memory_service import MemoryService
from app.services.work_items.work_item_service import WorkItemService
from app.services.notifications.notification_service import NotificationService

def test_memory_reopen_recall_graph_and_removal(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.main import app
    client = TestClient(app)
    first = client.post("/personal-os/memory", json={"kind":"study","title":"Algebra revision","text":"Practice quadratics","tags":["math"],"recall":True})
    assert first.status_code == 201, first.text
    item = first.json()["item"]
    second = client.post("/personal-os/memory", json={"kind":"conversation","title":"Algebra private note","text":"private reference","tags":["math"],"recall":False})
    assert second.status_code == 201
    assert PersonalMemory().list("algebra")[0]["title"] == "Algebra private note"
    assert "Practice quadratics" in ConversationContextService().build("algebra")
    assert "private reference" not in ConversationContextService().build("algebra")
    assert "Practice quadratics" not in ConversationContextService().build("geography")
    graph = client.get("/personal-os/graph").json()
    assert len(graph["edges"]) == 2
    endpoint = "/personal-os/memory/" + item["id"] + "/remove"
    assert client.post(endpoint,json={"confirmed":False}).status_code==409
    assert client.post(endpoint,json={"confirmed":"true"}).status_code==422
    assert client.post(endpoint,json={"confirmed":True}).json()["success"]
    assert "Practice quadratics" not in ConversationContextService().build("algebra")

def test_briefing_dates_and_accountability_preserve_tasks(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    now = datetime(2026,12,16,3,tzinfo=UTC)
    service=PersonalTodoService()
    past=service.create("Finish notes")
    today=service.create("Study today")
    done=service.create("Completed task")
    service.set_deadline(past["task_id"],"2026-12-15")
    service.set_deadline(today["task_id"],"2026-12-16")
    service.set_deadline(done["task_id"],"2026-12-14")
    service.update_progress(done["task_id"],100)
    MemoryService().create_goal("Review chapter",deadline="2026-12-15")
    PersonalMemory().add("study","Algebra","Revise equations",["math"])
    CalendarService().save("Class","2026-12-16T09:00:00+05:30","2026-12-16T10:00:00+05:30")
    workflow=WorkItemService().create_workflow(category="operations",title="Science project",request="Make notes",tasks=["Read","Write"])
    before=service.list()
    brief=DailyAssistant().build(330,now)
    assert brief["due_count"] == 1
    assert brief["overdue_count"] == 2
    assert brief["due_today"][0]["title"]=="Study today"
    assert brief["calendar"][0]["title"]=="Class"
    assert brief["study"][0]["topic"]=="Algebra"
    assert brief["projects"][0]["total"]==2
    assert service.list()==before
    assert DailyAssistant().check_in(330,7,now)["success"]
    assert DailyAssistant().check_in(330,7,now)["success"]
    assert len(NotificationService().list()["notifications"])==2
    assert DailyAssistant().check_in(330,10,now)["state"]=="before_briefing_hour"

def test_corruption_and_deadline_validation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    from app.main import app
    client=TestClient(app)
    task=PersonalTodoService().create("test")
    url="/todos/"+task["task_id"]+"/deadline"
    assert client.patch(url,json={"due_at":"2026-02-30"}).status_code==422
    assert client.patch(url,json={"due_at":"2026-12-17"}).json()["success"]
    PersonalMemory().store.path.parent.mkdir(exist_ok=True)
    PersonalMemory().store.path.write_text("{bad",encoding="utf-8")
    assert client.get("/personal-os/memory").status_code==503
    assert PersonalMemory().store.path.read_text(encoding="utf-8")=="{bad"
