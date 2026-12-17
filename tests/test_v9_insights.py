from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.v9_skills_service import LocalSkills
from app.services.personal.personal_os_service import PersonalMemory
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.personal.project_workshop_service import ComponentInventory
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.work_items.work_item_service import WorkItemService

def test_adaptive_study_and_explanations(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);review=StudyReview()
    card=review.add("fractions","Half plus half?","1")
    for revision in (1,2):review.attempt(card["id"],revision,"2")
    r=c.get("/v9-insights/study").json()
    assert r["suggested_topic"]=="fractions" and r["areas"][0]["repeated_nonmatches"]==1
    assert r["exercise"]["answer"]=="5/6" and r["exercise"]["explanation"]
    assert c.get("/v9-insights/study",params={"topic":"linear equations"}).json()["exercise"]["answer"]
    assert len(review.list()["cards"])==1

def test_productivity_uses_saved_ready_steps_and_priority(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    todos=PersonalTodoService()
    todos.create("Low priority","low");todos.create("High priority","high",project_id="Study")
    WorkItemService().create_workflow(category="operations",title="Review",request="Review notes",tasks=["Read","Check"])
    r=TestClient(app).get("/v9-insights/productivity")
    assert r.status_code==200,r.text
    data=r.json()
    assert data["suggested_task_order"][0]["title"]=="High priority"
    assert data["project_pending_counts"]=={"Study":1}
    assert data["workflow_records_scanned"]==1 and data["ready_steps"]

def test_feedback_is_linked_to_actual_receipt_and_removable(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app)
    skill=LocalSkills().register("Geometry","geometry")
    receipt=LocalSkills().execute(skill["id"],{"shape":"cuboid","width":3,"depth":4,"height":5})["receipt"]
    body={"receipt_id":receipt["id"],"note":"Keep dimension check","checklist":["Check dimensions","Preview solid"],"confirmed":True}
    assert c.post("/v9-insights/feedback",json={**body,"confirmed":False}).status_code==409
    r=c.post("/v9-insights/feedback",json=body);assert r.status_code==200,r.text
    item=r.json()["item"]
    assert c.get("/v9-insights/feedback").json()["items"][0]["evidence_available"]
    assert c.post("/v9-insights/feedback/"+item["id"]+"/remove",json={"confirmed":True}).status_code==200

def test_evidence_categories_and_idea_generation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app)
    mem=PersonalMemory().add("study","Note","Recorded statement",[],False)
    doc=PersonalLibraryService().add("Notes","document","Document text",source="notes.txt")
    def inspect(kind,**values):
        r=c.post("/v9-insights/evidence",json={"kind":kind,"confirmed":True,**values})
        assert r.status_code==200,r.text
        return r.json()["evidence"]
    assert inspect("verified_fact",a=3,b=4)["value"]=="3 + 4 = 7"
    assert inspect("personal_memory",reference=mem["id"])["verification"]=="recorded_not_fact_checked"
    assert inspect("retrieved_document",reference=doc["item_id"])["source"]=="notes.txt"
    assert inspect("model_suggestion",claim="A suggestion")["verification"]=="unverified"
    assert inspect("unverified_assumption",claim="An assumption")["verification"]=="unverified"
    skill=LocalSkills().register("Grid","grid")
    receipt=LocalSkills().execute(skill["id"],{"rows":["Aa",".."]})["receipt"]
    assert inspect("tool_result",reference=receipt["id"])["value"]["state"]=="passed"
    row=ComponentInventory().save(None,None,name="Paper",model="A4",quantity=3,specifications="White",location="Shelf",projects=[])
    r=c.post("/v9-insights/ideas",json={"interests":["electronics"],"skills":["organization"],"budget":0,"components":[row["id"]],"confirmed":True})
    assert r.status_code==200,r.text
    ideas=r.json()["ideas"]
    assert len(ideas)==6 and ideas[0]["title"]=="Recorded component catalog"
    assert ideas[0]["component_records"][0]["recorded_quantity"]==3
    assert ComponentInventory().list()[0]["quantity"]==3
