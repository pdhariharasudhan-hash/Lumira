"""Rank six reviewed approaches under explicit user constraints. No execution."""
from app.services.personal.project_workshop_service import PROFILES
from app.services.personal.personal_os_service import PersonalMemory

PROFILES_BY_ID={p[0]:p for p in PROFILES}
PRIORITIES={"speed","efficiency","cost","quality","automation","balanced"}

def rank_approaches(objective,priority,available_tools,max_minutes,max_cost,candidates):
    objective=PersonalMemory.clean(objective,1000)
    if priority not in PRIORITIES:raise ValueError("Unsupported priority")
    if type(max_minutes) is not int or not 1<=max_minutes<=1440 or type(max_cost) is not int or not 0<=max_cost<=100000:raise ValueError("Invalid constraints")
    if not isinstance(available_tools,list) or len(available_tools)>20:raise ValueError("Invalid tools")
    tools={PersonalMemory.clean(t,80).casefold() for t in available_tools}
    if not isinstance(candidates,list) or len(candidates)!=6 or {r["id"] for r in candidates}!=set(PROFILES_BY_ID):raise ValueError("Review each of the six distinct approaches")
    rows=[]
    for r in candidates:
        if set(r)!={"id","minutes","cost","quality","reusability","automation","complexity","tools","method"}:raise ValueError("Invalid approach")
        if type(r["minutes"]) is not int or not 1<=r["minutes"]<=1440 or type(r["cost"]) is not int or not 0<=r["cost"]<=100000:raise ValueError("Invalid effort or cost")
        for k in ("quality","reusability","automation","complexity"):
            if type(r[k]) is not int or not 1<=r[k]<=5:raise ValueError("Ratings must be 1 to 5")
        if not isinstance(r["tools"],list) or len(r["tools"])>20:raise ValueError("Invalid required tools")
        required={PersonalMemory.clean(t,80).casefold() for t in r["tools"]}
        reasons=[]
        if r["minutes"]>max_minutes:reasons.append("Time estimate exceeds limit")
        if r["cost"]>max_cost:reasons.append("Cost estimate exceeds limit")
        missing=sorted(required-tools)
        if missing:reasons.append("Unconfirmed required tools: "+", ".join(missing))
        p=PROFILES_BY_ID[r["id"]]
        scores={"speed":1-r["minutes"]/max_minutes,"efficiency":r["quality"]/5 * (1-r["minutes"]/(max_minutes+1)),
                "cost":1-r["cost"]/(max_cost+1),"quality":r["quality"]/5,"automation":r["automation"]/5,
                "reuse":r["reusability"]/5,"simplicity":(6-r["complexity"])/5}
        balance=sum(scores.values())/len(scores)
        score=balance if priority=="balanced" else .75*scores[priority]+.25*balance
        rows.append({**r,"method":PersonalMemory.clean(r["method"],500),"label":p[1],"advantages":p[3],"disadvantages":p[4],"eligible":not reasons,"limitations":reasons,"score":round(score,5) if not reasons else None})
    feasible=sorted((r for r in rows if r["eligible"]),key=lambda r:(-r["score"],r["minutes"],r["cost"],r["id"]))
    return {"success":True,"objective":objective,"priority":priority,"approaches":rows,"recommendation":feasible[0]["id"] if feasible else None,"ranked_ids":[r["id"] for r in feasible],
        "scope":"User-reviewed estimates and ratings only, not measured performance, verified availability or authorization. No action is executed."}
