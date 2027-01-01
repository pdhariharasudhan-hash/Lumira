"""Project milestone boards over existing local records; selected-source research comparison."""
from datetime import UTC,datetime
from uuid import UUID,uuid4
from collections import Counter
import re
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import project_key,fingerprint
from app.services.personal.project_workshop_service import ComponentInventory,ProjectResume
from app.services.personal.v9_skills_service import LocalSkills
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.research.research_library_service import ResearchLibraryService
from app.services.projects.project_discovery_service import ProjectDiscoveryService
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.sessions.session_manager_service import redact_sensitive_text

def clean(v,n):return PersonalMemory.clean(v,n)
def stamp():return datetime.now(UTC).isoformat()
class Milestones:
    LIMIT=200
    def __init__(self,path="memory/v9_milestones.json"):self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"items":[]}
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","items"} or type(data["schema_version"]) is not int or data["schema_version"]!=1 or not isinstance(data["items"],list) or len(data["items"])>cls.LIMIT:raise PersistenceIntegrityError("Invalid milestone store")
        ids=set()
        try:
            for r in data["items"]:
                if set(r)!={"id","project","phase","title","acceptance","status","note","receipt_id","updated_at","revision"} or str(UUID(r["id"]))!=r["id"] or r["id"] in ids:raise ValueError()
                ids.add(r["id"])
                if project_key(r["project"])!=r["project"]:raise ValueError()
                for k,n in (("phase",80),("title",160),("acceptance",500),("note",500)):
                    if clean(r[k],n)!=r[k]:raise ValueError()
                if r["status"] not in {"planned","active","blocked","reviewed_complete"} or type(r["revision"]) is not int or r["revision"]<1 or datetime.fromisoformat(r["updated_at"]).utcoffset() is None:raise ValueError()
                if r["receipt_id"] is not None and str(UUID(r["receipt_id"]))!=r["receipt_id"]:raise ValueError()
        except (TypeError,ValueError,KeyError,AttributeError) as e:raise PersistenceIntegrityError("Invalid milestone record") from e
        return data["items"]
    def list(self,project=None):
        rows=self.validate(self.store.read(self.default()))
        return [r for r in rows if project is None or r["project"]==project_key(project)]
    def save(self,identifier,revision,project,phase,title,acceptance,status,note,receipt_id=None):
        project=project_key(project)
        values={"project":project,"phase":clean(phase,80),"title":clean(title,160),"acceptance":clean(acceptance,500),"status":status,"note":clean(note,500),"receipt_id":receipt_id}
        if status not in {"planned","active","blocked","reviewed_complete"}:raise ValueError("Invalid status")
        if receipt_id is not None:
            r=next((x for x in LocalSkills().overview()["receipts"] if x["id"]==receipt_id),None)
            if not r or r["state"] not in {"passed","failed"}:raise ValueError("Choose completed receipt")
            if status=="reviewed_complete" and r["state"]!="passed":raise ValueError("Failed receipt cannot support completion")
        def mutate(data):
            rows=self.validate(data)
            if identifier is None:
                if revision is not None or len(rows)>=self.LIMIT:raise ValueError("Invalid new milestone")
                row={"id":str(uuid4()),**values,"updated_at":stamp(),"revision":1};rows.append(row)
            else:
                row=next((x for x in rows if x["id"]==identifier),None)
                if row is None:raise KeyError("Milestone not found")
                if row["project"]!=project or type(revision) is not int or revision!=row["revision"]:raise ValueError("Stale or mismatched project")
                row.update(values,updated_at=stamp(),revision=revision+1)
            self.validate(data);return row
        return self.store.update(mutate,self.default())
    def remove(self,identifier,revision):
        def mutate(data):
            rows=self.validate(data)
            row=next((x for x in rows if x["id"]==identifier),None)
            if row is None:raise KeyError("Milestone not found")
            if type(revision) is not int or revision!=row["revision"]:raise ValueError("Stale revision")
            rows.remove(row);return {"success":True}
        return self.store.update(mutate,self.default())

def portfolio(project):
    key=project_key(project)
    milestones=Milestones().list(key)
    receipts={r["id"]:r for r in LocalSkills().overview()["receipts"]}
    for r in milestones:
        evidence=receipts.get(r["receipt_id"])
        r["receipt_state"]=evidence["state"] if evidence else "unavailable" if r["receipt_id"] else "not_linked"
    tasks=[{"id":r["task_id"],"title":r["title"],"status":r["status"],"due_at":r.get("due_at")} for r in PersonalTodoService().list() if r.get("project_id") and r["project_id"].casefold()==key]
    documents=[{"id":r["item_id"],"title":r["title"],"type":r["type"],"source":r.get("source")} for r in PersonalLibraryService()._items() if r.get("project_id") and r["project_id"].casefold()==key][:100]
    research=[{"id":r["research_id"],"title":r["title"],"source":r["source"]} for r in ResearchLibraryService()._records() if r.get("project_id") and r["project_id"].casefold()==key][:100]
    try:handoff=ProjectResume().get(key)
    except KeyError:handoff=None
    discovered=ProjectDiscoveryService().get_projects()
    project_versions=[{"project":r["project"],"versions":r["versions"]} for r in discovered if r["project"].casefold()==key]
    counts=dict(Counter(r["status"] for r in milestones))
    return {"success":True,"project":key,"milestones":milestones,"counts":counts,"reviewed_progress":round(100*counts.get("reviewed_complete",0)/len(milestones),1) if milestones else None,
        "tasks":tasks[:100],"documents":documents,"research":research,"components":ComponentInventory().list(project=key),"handoff":handoff,"project_versions":project_versions,
        "scope":"Progress is based on user-reviewed milestones, not automatically verified project completion. Receipt links prove only the recorded local operation."}

def research_compare(query,identifiers):
    query=clean(query,300)
    if not isinstance(identifiers,list) or not 2<=len(identifiers)<=6 or len(set(identifiers))!=len(identifiers):raise ValueError("Choose two to six distinct documents")
    terms=set(re.findall(r"\w+",query.casefold()))
    if not terms:raise ValueError("Search terms required")
    lib=PersonalLibraryService()
    result=[]
    for identifier in identifiers:
        r=lib.get(identifier)
        if r is None or r["type"]!="document":raise KeyError("Document not found")
        # Exact text excerpts, no inferred agreement or factual verification.
        content=r["content"];segments=re.split(r"\n\s*\n",content)
        hits=[]
        for i,s in enumerate(segments):
            words=set(re.findall(r"\w+",s.casefold()))
            score=len(terms&words)
            if score:hits.append((score,i,s))
        hits.sort(key=lambda x:(-x[0],x[1]))
        excerpts=[{"paragraph":i+1,"text":redact_sensitive_text(s[:600]),"truncated":len(s)>600,"matched_terms":score} for score,i,s in hits[:3]]
        result.append({"citation":"S"+str(len(result)+1),"id":identifier,"title":redact_sensitive_text(r["title"]),"source":redact_sensitive_text(r.get("source") or r["title"]),"sha256":fingerprint(content),"matching_paragraphs":len(hits),"excerpts":excerpts})
    return {"success":True,"question":query,"sources":result,"scope":"Keyword comparison of selected local documents; source labels and excerpts are recorded, not independently fact-checked. Absence of a keyword does not prove disagreement."}
