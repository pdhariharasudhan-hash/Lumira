"""V9 planning, manual component inventory and explicit development handoff.

All inputs are inert user-provided data. This module does not run commands,
connect hardware, acquire components, or infer inventory from history.
"""
from __future__ import annotations
from datetime import UTC,datetime
from uuid import UUID,uuid4
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import project_key,fingerprint
from app.services.recovery.recovery_checkpoint_service import RecoveryCheckpointService

def clean(value,limit):
    return PersonalMemory.clean(value,limit)

def now():
    return datetime.now(UTC).isoformat()

class ComponentInventory:
    LIMIT=300
    def __init__(self,path="memory/component_inventory.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def default():
        return {"schema_version":1,"items":[]}
    @classmethod
    def fields(cls,name,model,quantity,specifications,location,projects):
        if type(quantity) is not int or not 0<=quantity<=10000:
            raise ValueError("Invalid quantity")
        if not isinstance(projects,list) or len(projects)>20:
            raise ValueError("Invalid projects")
        return {"name":clean(name,100),"model":clean(model,100),"quantity":quantity,
            "specifications":clean(specifications,500),"location":clean(location,120),
            "projects":sorted(set(project_key(p) for p in projects))}
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","items"} or type(data["schema_version"]) is not int or data["schema_version"]!=1:
            raise PersistenceIntegrityError("Invalid inventory schema")
        rows=data["items"]
        if not isinstance(rows,list) or len(rows)>cls.LIMIT:
            raise PersistenceIntegrityError("Invalid inventory collection")
        ids=set()
        for r in rows:
            try:
                if not isinstance(r,dict) or set(r)!={"id","name","model","quantity","specifications","location","projects","updated_at","revision"}:
                    raise ValueError()
                if str(UUID(r["id"]))!=r["id"] or r["id"] in ids:raise ValueError()
                ids.add(r["id"])
                if type(r["revision"]) is not int or r["revision"]<1 or datetime.fromisoformat(r["updated_at"]).utcoffset() is None:raise ValueError()
                fields={k:r[k] for k in ("name","model","quantity","specifications","location","projects")}
                if cls.fields(**fields)!=fields:raise ValueError()
            except (TypeError,ValueError,KeyError,AttributeError) as exc:
                raise PersistenceIntegrityError("Invalid component record") from exc
        return rows
    @staticmethod
    def public(row):
        return {**row,"availability":"recorded_available" if row["quantity"] else "recorded_out_of_stock",
            "source":"manual user record; physical stock not independently checked"}
    def list(self,project=None,q=""):
        project=project_key(project) if project else None
        if not isinstance(q,str) or len(q)>200:raise ValueError("Invalid inventory search")
        terms=q.casefold().split()
        rows=self.validate(self.store.read(self.default()))
        return [self.public(r) for r in rows if (not project or project in r["projects"]) and all(t in (r["name"]+" "+r["model"]+" "+r["specifications"]).casefold() for t in terms)]
    def save(self,identifier,revision,**values):
        fields=self.fields(**values)
        def change(data):
            rows=self.validate(data)
            if identifier is None:
                if revision is not None:raise ValueError("Unexpected revision")
                if len(rows)>=self.LIMIT:raise ValueError("Inventory full")
                row={"id":str(uuid4()),**fields,"updated_at":now(),"revision":1}
                rows.append(row)
            else:
                row=next((r for r in rows if r["id"]==identifier),None)
                if row is None:raise KeyError("Component not found")
                if type(revision) is not int or revision!=row["revision"]:raise ValueError("Record changed; refresh")
                row.update(fields,updated_at=now(),revision=revision+1)
            self.validate(data)
            return self.public(row)
        return self.store.update(change,self.default())
    def remove(self,identifier,revision):
        def change(data):
            rows=self.validate(data)
            row=next((r for r in rows if r["id"]==identifier),None)
            if row is None:raise KeyError("Component not found")
            if type(revision) is not int or revision!=row["revision"]:raise ValueError("Record changed; refresh")
            rows.remove(row)
            return {"success":True,"removed":identifier}
        return self.store.update(change,self.default())

class ProjectResume:
    """Reuse recovery checkpoint storage, isolated from execution checkpoints."""
    def __init__(self,path="memory/project_handoff_checkpoints.json"):
        self.recovery=RecoveryCheckpointService(path)
    @staticmethod
    def key(project):
        return "handoff:"+fingerprint(project_key(project))
    @staticmethod
    def fields(project,objective,completed,remaining,files,errors,decisions):
        def lines(values,limit,count):
            if not isinstance(values,list) or len(values)>count:raise ValueError("Too many entries")
            return list(dict.fromkeys(clean(v,limit) for v in values))
        done=lines(completed,300,30);todo=lines(remaining,300,30)
        if set(done)&set(todo):raise ValueError("A step cannot be both completed and remaining")
        return {"project":project_key(project),"objective":clean(objective,1000),
            "completed":done,"remaining":todo,"files":lines(files,240,30),
            "errors":lines(errors,500,15),"decisions":lines(decisions,500,15)}
    @classmethod
    def validate(cls,record):
        try:
            state=record["state"]
            if set(state)!={"project","objective","completed","remaining","files","errors","decisions","revision"}:raise ValueError()
            if type(state["revision"]) is not int or state["revision"]<1:raise ValueError()
            data={k:v for k,v in state.items() if k!="revision"}
            if cls.fields(**data)!=data or record["workflow_id"]!=cls.key(state["project"]):raise ValueError()
            if record["stage"]!=("interrupted" if state["remaining"] else "recorded_complete"):raise ValueError()
            return record
        except (TypeError,ValueError,KeyError,AttributeError) as exc:
            raise PersistenceIntegrityError("Invalid handoff checkpoint") from exc
    def save(self,revision,**data):
        fields=self.fields(**data);key=self.key(fields["project"])
        # Compare and write under the existing process-wide atomic store lock.
        store=self.recovery.store
        with store._lock:
            old=self.recovery.resume(key)
            if old is None:
                if revision is not None:raise ValueError("Handoff changed")
                if self.recovery.summary()["total"]>=200:raise ValueError("Handoff capacity reached")
            elif type(revision) is not int or self.validate(old)["state"]["revision"]!=revision:
                raise ValueError("Handoff changed; reload")
            state={**fields,"revision":1 if old is None else revision+1}
            return self.validate(self.recovery.save(key,"interrupted" if fields["remaining"] else "recorded_complete",state))
    def get(self,project):
        record=self.recovery.resume(self.key(project))
        if record is None:raise KeyError("Project handoff not found")
        record=self.validate(record)
        return {"success":True,"checkpoint":record,"next_step":next(iter(record["state"]["remaining"]),None),
                "scope":"User-reviewed progress; listed files are references only, not read or executed"}

PROFILES=(
("fastest","Smallest useful result","Prioritize a narrow outcome and one verification pass.","Quick feedback; limited scope.","Some requirements deferred.","speed",4,3,2,1,1),
("efficient","Reuse and incremental delivery","Reuse existing approved material, then validate incremental changes.","Less duplication and rework.","Existing material may need adaptation.","efficiency",3,4,3,2,2),
("lowest_cost","Local tools and existing resources","Use only already available tools and materials; avoid purchases or paid services.","No new spending assumed.","May be slower or less capable.","cost",2,3,4,2,1),
("highest_quality","Evidence-first thorough review","Define acceptance checks, compare evidence and repeat review before publishing.","Strong validation and traceability.","More review effort.","quality",1,2,2,4,1),
("most_automated","Repeatable approved workflow","Create a reusable plan and automate only existing low-risk reviewed steps.","Reduces repeated manual work.","Setup and authorization needed; unsupported steps remain manual.","automation",2,2,3,3,4),
("balanced","Staged delivery with quality gates","Deliver a useful first slice, verify it, then expand with explicit checkpoints.","Balances speed, reliability and effort.","Not the maximum on any single criterion.","balanced",3,3,3,3,3))
TASK_STEPS={
"study":["Choose a topic and learning objective","Use approved notes to practice and check answers"],
"research":["State the research question and source criteria","Compare credible sources and preserve evidence"],
"coding":["Inspect current project and define a small acceptance test","Prepare a reviewed change and run authorized tests"],
"project":["List constraints and confirmed resources","Review a practical milestone and record validation evidence"]}
def compare_approaches(objective,task_kind,priority,offline,tools):
    objective=clean(objective,1000)
    if task_kind not in TASK_STEPS or priority not in {"speed","efficiency","cost","quality","automation","balanced"} or type(offline) is not bool or not isinstance(tools,list) or len(tools)>15:
        raise ValueError("Invalid planning constraints")
    tools=list(dict.fromkeys(clean(t,80) for t in tools))
    candidates=[]
    criteria=("speed","efficiency","cost","quality","automation")
    for ident,label,method,adv,disadv,focus,*ratings in PROFILES:
        scores=dict(zip(criteria,ratings))
        score=sum(scores.values()) if priority=="balanced" else 100*scores[priority]+sum(scores.values())
        candidates.append({"id":ident,"label":label,"method":method,"advantages":adv,"disadvantages":disadv,
            "required_tools":tools or ["Confirm available tools before implementation"],
            "limitations":("Offline-only: no external calls. " if offline else "External calls require separate approval. ")+"Tool compatibility, effort and costs are not yet measured.",
            "effort":"Qualitative planning only; estimate after requirements and tools are checked.",
            "steps":[TASK_STEPS[task_kind][0],method,TASK_STEPS[task_kind][1]],"scores":scores,"comparison_score":score})
    recommended=max(candidates,key=lambda c:(c["comparison_score"],c["id"]=="balanced"))
    if priority=="balanced":recommended=next(c for c in candidates if c["id"]=="balanced")
    return {"success":True,"objective":objective,"task_kind":task_kind,"priority":priority,"approaches":candidates,
        "recommendation":recommended["id"],"basis":"Heuristic comparison of planning strategies, not measured performance or feasibility. No actions executed."}
