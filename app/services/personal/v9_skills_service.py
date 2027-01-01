"""Reviewed reusable local skills and explicit scoped retrieval.

No dynamic imports from user data, arbitrary commands, remote calls or physical
device operations. The receipt contains operation status, never input content.
"""
from datetime import UTC,datetime
from threading import Lock
from uuid import UUID,uuid4
from pydantic import BaseModel,ConfigDict,Field,StrictInt
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import project_key
from app.services.personal.project_workshop_service import ProjectResume,compare_approaches
from app.services.personal.grid_puzzle_service import solve_board
from app.services.creator.v9_geometry_service import mesh
from app.services.personal.v9_assurance_service import local_self_checks

class Input(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Grid(Input):
    rows:list[str]=Field(min_length=2,max_length=8)
class Geometry(Input):
    shape:str
    width:StrictInt=Field(ge=1,le=30)
    depth:StrictInt=Field(ge=1,le=30)
    height:StrictInt=Field(ge=1,le=30)
class Study(Input):
    objective:str=Field(min_length=1,max_length=1000)
class Checks(Input):
    pass

# The callable map is trusted application code, never stored in user records.
OPERATIONS={
 "grid":("Solve an educational grid puzzle",Grid,solve_board),
 "geometry":("Preview a basic educational solid",Geometry,mesh),
 "study":("Compare offline study plans",Study,lambda objective:compare_approaches(objective,"study","balanced",True,["reviewed notes"])),
 "checks":("Run four fixed local smoke checks",Checks,local_self_checks)
}

def stamp():return datetime.now(UTC).isoformat()
def memory_spaces():
    rows=PersonalMemory().list(limit=500)
    return sorted({r["project_id"] for r in rows if r.get("project_id")})
def cross_project_search(projects,query):
    if not isinstance(projects,list) or not 1<=len(projects)<=10:raise ValueError("Select project spaces")
    keys=list(dict.fromkeys(project_key(p) for p in projects))
    if len(keys)!=len(projects):raise ValueError("Duplicate project spaces")
    if not isinstance(query,str) or not query.strip() or len(query)>500:raise ValueError("Enter search text")
    if not set(keys)<=set(memory_spaces()):raise ValueError("Unknown project space")
    mem=PersonalMemory()
    # Lock across the selected queries for a consistent local snapshot.
    with mem.store._lock:
        results=[r for key in keys for r in mem.list(query,project_id=key,limit=30)]
    return {"success":True,"projects":keys,"items":results,
            "scope":"Explicit selected-project retrieval only; no automatic recall or provider transmission."}

def handoff_index():
    service=ProjectResume()
    data=service.recovery.store.read({"schema_version":1,"checkpoints":[]})
    rows=data.get("checkpoints")
    if data.get("schema_version")!=1 or not isinstance(rows,list) or len(rows)>200:raise PersistenceIntegrityError("Invalid project handoff index")
    records=[]
    for record in reversed(rows):
        r=service.validate(record);s=r["state"]
        records.append({"project":s["project"],"stage":r["stage"],"revision":s["revision"],"updated_at":r["updated_at"],"remaining_count":len(s["remaining"])})
    return records

class LocalSkills:
    _slot=Lock()
    def __init__(self,path="memory/v9_skill_records.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"skills":[],"receipts":[]}
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","skills","receipts"} or type(data["schema_version"]) is not int or data["schema_version"]!=1:raise PersistenceIntegrityError("Invalid skills schema")
        skills,receipts=data["skills"],data["receipts"]
        if not isinstance(skills,list) or len(skills)>50 or not isinstance(receipts,list) or len(receipts)>200:raise PersistenceIntegrityError("Invalid skills collection")
        try:
            ids=set();names=set()
            for r in skills:
                if set(r)!={"id","name","operation"} or str(UUID(r["id"]))!=r["id"] or r["id"] in ids or r["operation"] not in OPERATIONS:raise ValueError()
                if PersonalMemory.clean(r["name"],100)!=r["name"] or r["name"].casefold() in names:raise ValueError()
                ids.add(r["id"]);names.add(r["name"].casefold())
            ids=set()
            for r in receipts:
                if set(r)!={"id","operation","state","started_at","finished_at","error","duration_ms"} or str(UUID(r["id"]))!=r["id"] or r["id"] in ids or r["operation"] not in OPERATIONS:raise ValueError()
                ids.add(r["id"])
                if r["state"] not in {"running","passed","failed","interrupted"} or datetime.fromisoformat(r["started_at"]).utcoffset() is None:raise ValueError()
                if r["state"]=="running":
                    if any(r[x] is not None for x in ("finished_at","error","duration_ms")):raise ValueError()
                else:
                    if datetime.fromisoformat(r["finished_at"]).utcoffset() is None or type(r["duration_ms"]) is not int or r["duration_ms"]<0:raise ValueError()
                    if r["error"] not in {None,"operation_failed","validation_failed","interrupted"}:raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError) as e:raise PersistenceIntegrityError("Invalid skill or receipt") from e
        return data
    def overview(self):
        d=self.validate(self.store.read(self.default()))
        return {"success":True,"operations":[{"id":k,"description":v[0],"inputs":v[1].model_json_schema(),
                    "permission":"Explicit confirmation; fixed local operation only","error_handling":"Invalid input rejected; actual failure recorded; no automatic retry."} for k,v in OPERATIONS.items()],
                "skills":d["skills"],"receipts":list(reversed(d["receipts"])),
                "scope":"Receipts contain operation and timing only; no input text or result content."}
    def register(self,name,operation):
        name=PersonalMemory.clean(name,100)
        if operation not in OPERATIONS:raise ValueError("Unsupported operation")
        def update(data):
            d=self.validate(data)
            if len(d["skills"])>=50 or any(r["name"].casefold()==name.casefold() for r in d["skills"]):raise ValueError("Duplicate or full skill registry")
            row={"id":str(uuid4()),"name":name,"operation":operation};d["skills"].append(row)
            return row
        return self.store.update(update,self.default())
    def remove(self,identifier):
        def update(data):
            d=self.validate(data);r=next((r for r in d["skills"] if r["id"]==identifier),None)
            if r is None:raise KeyError("Skill not found")
            d["skills"].remove(r)
            return {"success":True}
        return self.store.update(update,self.default())
    def execute(self,identifier,inputs):
        import time
        if not self._slot.acquire(False):raise ValueError("Another local skill is running")
        try:
            d=self.validate(self.store.read(self.default()))
            row=next((r for r in d["skills"] if r["id"]==identifier),None)
            if row is None:raise KeyError("Skill not found")
            operation=row["operation"];label,model,fn=OPERATIONS[operation]
            parsed=model.model_validate(inputs).model_dump()
            receipt={"id":str(uuid4()),"operation":operation,"state":"running","started_at":stamp(),"finished_at":None,"error":None,"duration_ms":None}
            def start(data):
                current=self.validate(data)
                # Previous abandoned receipts cannot imply success.
                for r in current["receipts"]:
                    if r["state"]=="running":r.update(state="interrupted",finished_at=stamp(),error="interrupted",duration_ms=0)
                current["receipts"][:]=current["receipts"][-199:]
                current["receipts"].append(receipt.copy())
            self.store.update(start,self.default())
            began=time.monotonic();result=None
            try:
                result=fn(**parsed)
                passed=isinstance(result,dict) and result.get("success") is True
                if operation=="grid":passed=passed and result.get("state")=="solved"
                if operation=="geometry":passed=passed and result.get("closed_edge_check") is True
                state,error=("passed",None) if passed else ("failed","validation_failed")
            except Exception:
                state,error="failed","operation_failed"
            receipt.update(state=state,finished_at=stamp(),error=error,duration_ms=round((time.monotonic()-began)*1000))
            def finish(data):
                current=self.validate(data)
                saved=next((r for r in current["receipts"] if r["id"]==receipt["id"]),None)
                if saved is None:raise PersistenceIntegrityError("Receipt lost")
                saved.update(receipt)
            self.store.update(finish,self.default())
            return {"success":state=="passed","receipt":receipt,"result":result,
                    "steps":[{"operation":"Validate supplied inputs","status":"passed"},{"operation":label,"status":state},{"operation":"Persist execution receipt","status":"passed"}]}
        finally:self._slot.release()
