from fastapi.testclient import TestClient
from app.main import app
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.creator.v9_geometry_revisions import GeometryRevisions

def test_geometry_text_revision_and_stl(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);url="/v9-creation"
    r=c.post(url+"/primitive",json={"instruction":"triangular prism 3 x 4 x 6"});assert r.status_code==200,r.text
    assert r.json()["volume"]==36
    assert c.post(url+"/primitive",json={"instruction":"cuboid 99 x 3 x 4"}).status_code==422
    params={"shape":"cuboid","width":3,"depth":4,"height":5}
    body={**params,"name":"Geometry study","parent_id":None,"confirmed":True}
    assert c.post(url+"/revisions",json={**body,"confirmed":False}).status_code==409
    first=c.post(url+"/revisions",json=body);assert first.status_code==200,first.text
    first=first.json()["revision"]
    assert c.post(url+"/revisions",json=body).status_code==422
    second=c.post(url+"/revisions",json={**body,"parent_id":first["id"],"height":6});assert second.status_code==200,second.text
    assert second.json()["revision"]["revision"]==2
    assert GeometryRevisions().get(first["id"])["model"]["volume"]==60
    assert c.get(url+"/revisions/"+second.json()["revision"]["id"]).json()["model"]["volume"]==72
    stl=c.post(url+"/mesh/stl",json={**params,"confirmed":True});assert stl.status_code==200,stl.text
    assert stl.json()["triangles"]==12
    path=ArtifactManagerService().get_artifact_path(stl.json()["artifact"]["artifact_id"])
    assert path.read_text().count("endfacet")==12

def test_practice_session_is_atomic_and_answer_free_until_submit(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);s=StudyReview()
    a=s.add("Math","2+3","5");b=s.add("Math","4+5","9");s.add("Science","Protons in oxygen","8")
    url="/v9-tools/practice"
    preview=c.get(url,params={"subject":"Math","limit":2}).json()
    assert len(preview["questions"])==2 and all("answer" not in row for row in preview["questions"])
    responses=[{"id":r["id"],"revision":r["revision"],"response":"5" if r["id"]==a["id"] else "8"} for r in preview["questions"]]
    body={"preview_token":preview["preview_token"],"responses":responses,"confirmed":True}
    assert c.post(url,json={**body,"confirmed":False}).status_code==409
    assert c.post(url,json={**body,"preview_token":"0"*64}).status_code==422
    assert sum(x["attempts"] for x in s.list()["cards"])==0
    r=c.post(url,json=body);assert r.status_code==200,r.text
    assert r.json()["matched"]==1 and r.json()["attempts"]==2
    assert c.post(url,json=body).status_code==422
    assert sum(x["attempts"] for x in s.list()["cards"])==2

def test_research_report_source_binding(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path);c=TestClient(app);lib=PersonalLibraryService()
    a=lib.add("Angles","document","Angles can be measured in degrees.",source="A")
    b=lib.add("Triangle","document","Triangle angles.",source="B")
    url="/v9-portfolio"
    result=c.post(url+"/research",json={"query":"angles","identifiers":[a["item_id"],b["item_id"]],"confirmed":True}).json()
    reviews=[{"id":x["id"],"sha256":x["sha256"],"status":"needs_review","note":"Check source details"} for x in result["sources"]]
    body={"query":"angles","reviews":reviews,"confirmed":True}
    assert c.post(url+"/research-report",json={**body,"confirmed":False}).status_code==409
    bad=[{**reviews[0],"sha256":"0"*64},reviews[1]]
    assert c.post(url+"/research-report",json={**body,"reviews":bad}).status_code==422
    r=c.post(url+"/research-report",json=body);assert r.status_code==200,r.text
    assert len(r.json()["report"]["sources"])==2
    assert all(x["user_review"]=="needs_review" for x in r.json()["report"]["sources"])
    path=ArtifactManagerService().get_artifact_path(r.json()["artifact"]["artifact_id"])
    assert path.is_file() and "independent fact verification" in path.read_text()
