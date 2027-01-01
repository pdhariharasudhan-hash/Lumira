"""Read-only execution trace over existing durable workflow and skill records."""
from collections import Counter
from app.services.work_items.work_item_service import WorkItemService
from app.services.personal.v9_skills_service import LocalSkills,OPERATIONS
from app.services.sessions.session_manager_service import redact_sensitive_text

def overview():
    workflows=WorkItemService().list_workflows(limit=100)
    receipts=LocalSkills().overview()["receipts"][:100]
    return {"success":True,"workflows":[{"id":w["workflow_id"],"title":redact_sensitive_text(w["title"]),"status":w["status"],"updated_at":w["updated_at"]} for w in workflows],
        "skills":[{"id":r["id"],"operation":r["operation"],"state":r["state"],"started_at":r["started_at"]} for r in receipts],
        "scope":"Recorded workflow and local skill status only; no claim of unrecorded tool execution."}

def workflow_trace(identifier):
    w=WorkItemService().get_workflow(identifier)
    if w is None:raise KeyError("Workflow not found")
    done={t["task_id"] for t in w["tasks"] if t["status"]=="completed"}
    steps=[]
    for t in w["tasks"]:
        unmet=[x for x in t["dependencies"] if x not in done]
        steps.append({"id":t["task_id"],"title":redact_sensitive_text(t["title"]),"status":t["status"],
            "dependency_ids":t["dependencies"],"unmet_dependency_ids":unmet,
            "ready":t["status"]=="pending" and not unmet,
            "blocker":redact_sensitive_text(t["blocker"]) if isinstance(t.get("blocker"),str) else None,
            "result_recorded":isinstance(t.get("result"),str) and bool(t["result"].strip()),
            "history":[{"status":h.get("status"),"at":h.get("at"),"previous_status":h.get("previous_status")} for h in t.get("history",[]) if isinstance(h,dict)],
            "tool":"not recorded","verification":"workflow record, not independently verified execution"})
    return {"success":True,"id":identifier,"title":redact_sensitive_text(w["title"]),"status":w["status"],"updated_at":w["updated_at"],
        "counts":dict(Counter(t["status"] for t in steps)),"steps":steps,
        "scope":"Recorded plan and status transitions; a completed status is not an independent acceptance test."}

def skill_trace(identifier):
    r=next((r for r in LocalSkills().overview()["receipts"] if r["id"]==identifier),None)
    if r is None:raise KeyError("Receipt not found")
    state=r["state"]
    op=OPERATIONS[r["operation"]][0]
    steps=[{"title":"Validate supplied inputs","status":"passed","tool":"local input schema"},
        {"title":op,"status":state if state!="running" else "recorded_running","tool":"fixed local operation"},
        {"title":"Persist final receipt","status":"pending" if state=="running" else "recorded","tool":"atomic JSON store"}]
    return {"success":True,"receipt":r,"steps":steps,
            "scope":"Actual durable local receipt. Recorded-running may be stale after interruption; no claim that an unobserved operation is still active."}
