"""Read-only study planning from explicitly saved practice-card review dates."""
from datetime import UTC,datetime,timedelta,timezone
from app.services.personal.v9_learning_privacy_service import StudyReview

def study_plan(days=7,cards_per_day=5,offset_minutes=330,now=None):
    if any(type(v) is not int for v in (days,cards_per_day,offset_minutes)) or not 1<=days<=14 or not 1<=cards_per_day<=12 or not -840<=offset_minutes<=840:
        raise ValueError("Invalid review plan limits")
    tz=timezone(timedelta(minutes=offset_minutes))
    today=(now or datetime.now(UTC)).astimezone(tz).date()
    dates=[today+timedelta(days=i) for i in range(days)]
    schedule=[{"date":d.isoformat(),"cards":[]} for d in dates]
    deferred=0;later=0
    for card in StudyReview().list()["cards"]:
        due=datetime.fromisoformat(card["due_at"]).astimezone(tz).date()
        if due>dates[-1]:
            later+=1
            continue
        first=max(0,(due-today).days)
        day=next((s for s in schedule[first:] if len(s["cards"])<cards_per_day),None)
        if day is None:
            deferred+=1
            continue
        day["cards"].append({k:card[k] for k in ("id","subject","question","due_at")})
    return {"success":True,"days":schedule,"deferred":deferred,"later":later,
        "scope":"Suggested review dates from existing card records, limited by your chosen daily capacity. No study results or calendar events changed."}
