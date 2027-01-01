"""Opt-in V9 insight tools. No external calls or autonomous actions."""
from collections import Counter,defaultdict
from datetime import UTC,datetime,timedelta
from fractions import Fraction
from uuid import UUID,uuid4
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.v9_skills_service import LocalSkills,OPERATIONS
from app.services.personal.project_workshop_service import ComponentInventory
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.work_items.work_item_service import WorkItemService
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.sessions.session_manager_service import redact_sensitive_value

def text(value,limit):
    return PersonalMemory.clean(value,limit)

TOPICS=("arithmetic","fractions","linear equations","quadratic equations","physics: average speed","chemistry: atomic numbers")
def study_insights(topic=None):
    if topic is not None and topic not in TOPICS:raise ValueError("Unsupported practice topic")
    review=StudyReview().list()
    now=datetime.now(UTC)
    cards=review["cards"]
    areas=[]
    for subject in review["subjects"]:
        related=[r for r in cards if r["subject"]==subject["subject"]]
        areas.append({**subject,"completed_attempts":subject["attempts"],
            "repeated_nonmatches":sum(r["attempts"]-r["correct"]>=2 for r in related),
            "familiarity_signal":"practice_match_history" if subject["attempts"] else "not_practiced",
            "review_needed":subject["due"]>0})
    def score(t):
        related=[r for r in cards if t in r["subject"].casefold()]
        return (sum(r["attempts"]-r["correct"] for r in related),sum(datetime.fromisoformat(r["due_at"])<=now for r in related))
    chosen=topic or max(TOPICS,key=score)
    history=[r for r in cards if chosen in r["subject"].casefold()]
    attempts=sum(r["attempts"] for r in history)
    correct=sum(r["correct"] for r in history)
    advanced=attempts>=3 and 4*correct>=3*attempts
    n=3+attempts%5
    if chosen=="arithmetic":
        a,b=(n+12,n+5) if advanced else (n,n+2)
        q=f"{a} x {b}"; answer=str(a*b); explanation=f"Multiply {a} by {b}: {a*b}."
    elif chosen=="fractions":
        a,b=(n,n+1) if advanced else (1,2)
        result=Fraction(1,a+1)+Fraction(1,b+1)
        q=f"1/{a+1} + 1/{b+1} (simplest fraction)"
        answer=str(result)
        explanation=f"Use a common denominator {(a+1)*(b+1)}: numerator {(a+1)+(b+1)}. Simplify to {result}."
    elif chosen=="physics: average speed":
        speed=n+1
        duration=5 if advanced else 3
        distance=speed*duration
        q=f"A toy model travels {distance} abstract distance units in {duration} time units. Find the average speed (number only)."
        answer=str(speed);explanation=f"Average speed is total distance divided by total time: {distance}/{duration} = {speed} distance units per time unit."
    elif chosen=="chemistry: atomic numbers":
        symbol,number=("Ne",10) if advanced else ("O",8)
        q=f"An atom of {symbol} has {number} protons. What is its atomic number?"
        answer=str(number);explanation="Atomic number is the number of protons in an atom's nucleus."
    elif chosen=="quadratic equations":
        root=n+1
        q=f"Find the positive solution of x squared = {root*root}."
        answer=str(root);explanation=f"The two roots are {root} and -{root}. Only {root} is positive."
    else:
        a,b=(n+3,n+4) if advanced else (2,n)
        x=n+1;c=a*x+b
        q=f"Solve for x: {a}x + {b} = {c}"
        answer=str(x);explanation=f"Subtract {b}: {a}x = {c-b}. Divide by {a}: x = {x}."
    return {"success":True,"areas":areas,"suggested_topic":chosen,"exercise":{"subject":chosen,"question":q,"answer":answer,"explanation":explanation,"level":"extended" if advanced else "foundation"},
        "basis":"Based on explicitly saved exact-text practice counts and user-selected topic. Not a mastery or intelligence score; equivalent wording may be correct."}

def productivity_insights():
    workflows=WorkItemService().list_workflows(limit=200)
    now=datetime.now(UTC);cutoff=now-timedelta(days=30)
    transitions=Counter();repeat=Counter();ready=[];projects=Counter();workflow_count=0
    for w in workflows:
        workflow_count+=1
        completed={t["task_id"] for t in w["tasks"] if t["status"]=="completed"}
        for t in w["tasks"]:
            for h in t.get("history",[]):
                try:
                    at=datetime.fromisoformat(str(h.get("at","")).replace("Z","+00:00"))
                    if at.tzinfo is not None and cutoff<=at<=now:
                        transitions[str(h.get("status","unknown"))]+=1
                except (ValueError,TypeError):continue
            if t["status"]=="completed":
                repeat[t["title"].strip().casefold()]+=1
            elif t["status"]=="pending" and all(d in completed for d in t.get("dependencies",[])):
                ready.append({"workflow_id":w["workflow_id"],"task_id":t["task_id"],"title":t["title"]})
    todo=PersonalTodoService().list()
    rank={"critical":0,"high":1,"medium":2,"low":3}
    pending=[t for t in todo if t["status"] not in {"completed","blocked"}]
    for t in pending:
        if t.get("project_id"):projects[t["project_id"]]+=1
    pending.sort(key=lambda t:(rank[t["priority"]],t.get("due_at") or "9999",t["created_at"]))
    repeated=[{"step":k,"recorded_completions":v} for k,v in repeat.most_common(10) if v>=2]
    study=StudyReview().list()["subjects"]
    suggestions=[]
    if ready:suggestions.append("Choose one dependency-ready workflow step.")
    if repeated:suggestions.append("Review the repeated steps for a reusable checklist or an explicitly approved local skill.")
    if pending:suggestions.append("Review high-priority tasks and deadlines before starting additional work.")
    if any(r["due"] for r in study):suggestions.append("Choose a short review of one due study card.")
    if not suggestions:suggestions.append("Choose a manageable next task, with time for breaks.")
    return redact_sensitive_value({"success":True,"workflow_records_scanned":workflow_count,"history_days":30,
        "recorded_status_events":dict(transitions),"ready_steps":ready[:20],"repeated_steps":repeated,
        "project_pending_counts":dict(projects),"suggested_task_order":[{k:t.get(k) for k in ("task_id","title","priority","due_at","project_id")} for t in pending[:20]],
        "suggestions":suggestions,"scope":"Saved task/workflow history only, no passive monitoring, no inferred time savings or performance ranking."})

class WorkflowFeedback:
    def __init__(self,path="memory/v9_workflow_feedback.json"):self.store=AtomicJsonStore(path)
    @staticmethod
    def validate(rows):
        if not isinstance(rows,list) or len(rows)>100:raise PersistenceIntegrityError("Invalid feedback collection")
        try:
            ids=set()
            for r in rows:
                if set(r)!={"id","receipt_id","operation","receipt_state","note","checklist","created_at"} or str(UUID(r["id"]))!=r["id"] or r["id"] in ids or str(UUID(r["receipt_id"]))!=r["receipt_id"] or r["operation"] not in OPERATIONS or r["receipt_state"] not in {"passed","failed"}:raise ValueError()
                ids.add(r["id"])
                if text(r["note"],500)!=r["note"] or not isinstance(r["checklist"],list) or not 1<=len(r["checklist"])<=8 or any(text(x,200)!=x for x in r["checklist"]) or datetime.fromisoformat(r["created_at"]).utcoffset() is None:raise ValueError()
        except (ValueError,TypeError,KeyError,AttributeError) as e:raise PersistenceIntegrityError("Invalid workflow feedback") from e
        return rows
    def list(self):
        receipts={r["id"]:r for r in LocalSkills().overview()["receipts"]}
        rows=self.validate(self.store.read([]))
        return [{**r,"evidence_available":r["receipt_id"] in receipts and receipts[r["receipt_id"]]["operation"]==r["operation"] and receipts[r["receipt_id"]]["state"]==r["receipt_state"]} for r in reversed(rows)]
    def add(self,receipt_id,note,checklist):
        note=text(note,500)
        if not isinstance(checklist,list) or not 1<=len(checklist)<=8:raise ValueError("Choose one to eight checklist steps")
        steps=list(dict.fromkeys(text(s,200) for s in checklist))
        with self.store._lock:
            receipt=next((r for r in LocalSkills().overview()["receipts"] if r["id"]==receipt_id),None)
            if not receipt or receipt["state"] not in {"passed","failed"}:raise ValueError("Choose a completed local execution receipt")
            row={"id":str(uuid4()),"receipt_id":receipt_id,"operation":receipt["operation"],"receipt_state":receipt["state"],"note":note,"checklist":steps,"created_at":datetime.now(UTC).isoformat()}
            def mutate(data):
                self.validate(data)
                if len(data)>=100:raise ValueError("Feedback capacity reached")
                data.append(row);self.validate(data);return row
            return self.store.update(mutate,[])
    def remove(self,identifier):
        def mutate(rows):
            self.validate(rows)
            r=next((r for r in rows if r["id"]==identifier),None)
            if r is None:raise KeyError("Feedback not found")
            rows.remove(r);return {"success":True}
        return self.store.update(mutate,[])

def evidence(kind,reference=None,claim=None,a=None,b=None):
    if kind=="verified_fact":
        if any(type(v) is not int or not -10000<=v<=10000 for v in (a,b)):raise ValueError("Enter bounded integers")
        return {"kind":kind,"value":f"{a} + {b} = {a+b}","source":"deterministic integer addition","verification":"computed_local"}
    if kind in {"model_suggestion","unverified_assumption"}:
        return {"kind":kind,"value":text(claim,2000),"source":"user-supplied label and text","verification":"unverified"}
    if not isinstance(reference,str) or not 1<=len(reference)<=128:raise ValueError("Select a source record ID")
    if kind=="personal_memory":
        r=next((r for r in PersonalMemory().list(limit=500) if r["id"]==reference),None)
        if r is None:raise KeyError("Memory not found")
        return {"kind":kind,"value":r["text"],"source":r.get("source","user-reviewed memory"),"reference":reference,"historical":r.get("historical"),"verification":"recorded_not_fact_checked"}
    if kind=="retrieved_document":
        r=PersonalLibraryService().get(reference)
        if not r or r["type"]!="document":raise KeyError("Document not found")
        return {"kind":kind,"value":r["content"][:2000],"truncated":len(r["content"])>2000,"source":r.get("source") or r["title"],"reference":reference,"verification":"retrieved_local_document_not_fact_checked"}
    if kind=="tool_result":
        r=next((r for r in LocalSkills().overview()["receipts"] if r["id"]==reference),None)
        if r is None:raise KeyError("Receipt not found")
        return {"kind":kind,"value":r,"source":"local skill execution receipt","reference":reference,"verification":"recorded_tool_status"}
    raise ValueError("Unsupported evidence category")

IDEAS=[
("Revision deck","education","writing","Build a local question-and-answer deck with the revision builder.","revision builder","Practice and organize a subject",1),
("Grid puzzle collection","coding","logic","Create and compare fictional board puzzles in the study grid.","study grid","Practice algorithmic reasoning",2),
("Geometry solid gallery","geometry","design","Compare basic solid dimensions and rotate their educational previews.","geometry panel","Practice spatial reasoning",2),
("Research evidence catalog","research","writing","Organize approved documents and their source labels.","document library","Practice evidence evaluation",2),
("Study review tracker","education","organization","Create reviewed practice cards and use the saved review schedule.","study review","Plan manageable practice sessions",1),
("Recorded component catalog","electronics","organization","Document and compare existing recorded component quantities; no construction.","component inventory","Practice inventory management",2)]
def project_ideas(interests,skills,budget,components):
    if not isinstance(interests,list) or not 1<=len(interests)<=6 or not isinstance(skills,list) or len(skills)>6 or type(budget) is not int or not 0<=budget<=100000 or not isinstance(components,list) or len(components)>20:raise ValueError("Invalid idea preferences")
    interests={text(x,60).casefold() for x in interests};skills={text(x,60).casefold() for x in skills}
    stock={r["id"]:r for r in ComponentInventory().list()}
    if any(x not in stock for x in components):raise ValueError("Unknown component record")
    records=[{"id":x,"name":stock[x]["name"],"recorded_quantity":stock[x]["quantity"]} for x in dict.fromkeys(components)]
    ideas=[]
    for title,interest,skill,method,tool,value,complexity in IDEAS:
        score=2*int(interest in interests)+int(skill in skills)
        if interest=="electronics" and records:score+=1
        ideas.append({"title":title,"method":method,"interest_match":interest in interests,"skill_match":skill in skills,"tool":tool,"educational_value":value,"complexity":"introductory" if complexity==1 else "moderate","score":score,"component_records":records if interest=="electronics" else [],"new_spend_assumed":0,"limitations":"Existing local tools only; no purchases, assembly, or real-world compatibility validation."})
    ideas.sort(key=lambda r:-r["score"])
    return {"success":True,"ideas":ideas,"budget_entered":budget,"scope":"Six software-only educational ideas ranked by explicit interest/skill matches and recorded component data; zero new spending assumes the existing local app is available."}


def evidence_sources(kind):
    if kind=="personal_memory":
        rows=[{"id":r["id"],"label":r["title"]} for r in PersonalMemory().list(limit=100)]
    elif kind=="retrieved_document":
        rows=[{"id":r["item_id"],"label":r["title"]} for r in PersonalLibraryService().list(item_type="document",limit=100)]
    elif kind=="tool_result":
        rows=[{"id":r["id"],"label":r["operation"]+" / "+r["state"]+" / "+r["started_at"]} for r in LocalSkills().overview()["receipts"][:100]]
    else:raise ValueError("Unsupported source category")
    return {"success":True,"items":redact_sensitive_value(rows)}
