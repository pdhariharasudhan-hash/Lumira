"""Explicit local memory review and privacy inventory. No new recall permission."""
from collections import Counter
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import fingerprint
from app.services.personal.v9_learning_privacy_service import StudyReview

def review(query="",project=None,kind=None):
    if kind is not None and kind not in PersonalMemory.KINDS:raise ValueError("Invalid memory category")
    service=PersonalMemory()
    rows=service.list(query,limit=service.LIMIT,project_id=project)
    if kind is not None:rows=[r for r in rows if r["kind"]==kind]
    return {"success":True,"items":[{**r,"revision_token":fingerprint(r)} for r in rows],"scope":"Explicit local review; no automatic recall or provider transmission."}

def correct(identifier,revision_token,title,content,tags):
    service=PersonalMemory()
    title=service.clean(title,160);content=service.clean(content,2000)
    if not isinstance(tags,list) or len(tags)>8:raise ValueError("Invalid tags")
    tags=list(dict.fromkeys(service.clean(t,60).casefold() for t in tags))
    def update(data):
        rows=service.validate(data)
        row=next((r for r in rows if r["id"]==identifier),None)
        if row is None:raise KeyError("Memory not found")
        if row.get("project_id"):raise ValueError("Use scoped import correction for historical records")
        if fingerprint(row)!=revision_token:raise ValueError("Memory changed; review again")
        row.update(title=title,text=content,tags=tags,recall=False)
        service.validate(data)
        return {"success":True,"item":row}
    return service.store.update(update,service.default())

def revoke_preview():
    service=PersonalMemory()
    rows=[r for r in service.validate(service.store.read(service.default())) if r["recall"]]
    return {"success":True,"count":len(rows),"items":[{"id":r["id"],"title":r["title"]} for r in rows],"preview_token":fingerprint(rows),"scope":"Only enabled PersonalMemory recall preferences; no deletion."}

def revoke(preview_token):
    service=PersonalMemory()
    def update(data):
        rows=service.validate(data)
        active=[r for r in rows if r["recall"]]
        if fingerprint(active)!=preview_token:raise ValueError("Recall preferences changed; review again")
        for r in active:r["recall"]=False
        service.validate(data)
        return {"success":True,"changed":len(active),"scope":"PersonalMemory recall disabled for reviewed records only."}
    return service.store.update(update,service.default())

def inventory():
    from app.services.personal.v9_health_service import store_health
    rows=PersonalMemory().list(limit=500)
    cards=StudyReview().list()["cards"]
    return {"success":True,"personal_memory":{"count":len(rows),"recall_enabled":sum(r["recall"] for r in rows),"by_kind":dict(Counter(r["kind"] for r in rows)),"scoped":sum(bool(r.get("project_id")) for r in rows)},
      "study_cards":{"count":len(cards),"attempts":sum(r["attempts"] for r in cards)},
      "stores":store_health(),"scope":"Known local stores only. Provider data, credentials, backups, caches and other application files are not inspected or modified."}
