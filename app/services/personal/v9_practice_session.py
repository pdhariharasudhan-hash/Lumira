"""A short opt-in practice session over existing reviewed cards."""
from app.services.personal.v9_learning_privacy_service import StudyReview,normalize,clean
from app.services.personal.context_import_service import fingerprint

def snapshot(card):
    return {k:card[k] for k in ("id","revision","subject","question")}

def preview(subject=None,limit=5):
    if type(limit) is not int or not 1<=limit<=12:raise ValueError("Choose one to twelve cards")
    cards=StudyReview().list()["cards"]
    if subject is not None:
        subject=clean(subject,80).casefold()
        cards=[c for c in cards if c["subject"].casefold()==subject]
    selected=[snapshot(c) for c in cards[:limit]]
    return {"success":True,"questions":selected,"preview_token":fingerprint(selected),"scope":"Practice from saved reference answers, not an exam or mastery prediction."}

def submit(preview_token,responses):
    if not isinstance(responses,list) or not 1<=len(responses)<=12:raise ValueError("Invalid practice responses")
    ids=[]
    for r in responses:
        if set(r)!={"id","revision","response"} or not isinstance(r["id"],str) or type(r["revision"]) is not int:raise ValueError("Invalid response")
        clean(r["response"],500);ids.append(r["id"])
    if len(ids)!=len(set(ids)):raise ValueError("Duplicate card")
    service=StudyReview()
    def commit(data):
        rows=service.validate(data);by_id={r["id"]:r for r in rows}
        if any(i not in by_id for i in ids):raise ValueError("Card changed; start again")
        selected=[by_id[i] for i in ids]
        if any(row["revision"]!=response["revision"] for row,response in zip(selected,responses)) or fingerprint([snapshot(r) for r in selected])!=preview_token:raise ValueError("Card changed; start again")
        results=[]
        for row,response in zip(selected,responses):
            result=service.grade_row(row,clean(response["response"],500))
            results.append({"id":row["id"],"question":row["question"],"subject":row["subject"],"matched":result["matched"],"reference_answer":result["reference_answer"],"feedback":result["feedback"]})
        service.validate(data)
        return {"success":True,"results":results,"matched":sum(r["matched"] for r in results),"attempts":len(results),"scope":"Exact-text comparison against reviewed saved answers; equivalent wording may also be correct."}
    return service.store.update(commit,service.default())
