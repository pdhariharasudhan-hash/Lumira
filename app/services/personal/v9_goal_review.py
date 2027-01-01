"""Explicit goal acceptance and reviewed approach handoff; no execution."""
from app.services.personal.v9_approach_rank import rank_approaches

def clean(value, limit):
    if not isinstance(value,str) or not value.strip() or len(value.strip())>limit:
        raise ValueError("Invalid nonempty text")
    return value.strip()

def review_goal(objective,constraints,criteria):
    objective=clean(objective,500)
    if not isinstance(constraints,list) or len(constraints)>12 or not isinstance(criteria,list) or not 1<=len(criteria)<=12:
        raise ValueError("Invalid goal scope")
    constraints=[clean(c,500) for c in constraints]
    rows=[]
    for i,c in enumerate(criteria,1):
        if set(c)!={"description","status","evidence"} or c["status"] not in {"pending","accepted","rejected"}:
            raise ValueError("Invalid criterion")
        desc=clean(c["description"],500)
        evidence=c["evidence"]
        if not isinstance(evidence,str) or len(evidence)>1000:
            raise ValueError("Invalid evidence")
        if c["status"]!="pending":evidence=clean(evidence,1000)
        rows.append({"id":f"C{i}","description":desc,"status":c["status"],"evidence":evidence.strip()})
    if len({r["description"].casefold() for r in rows})!=len(rows):raise ValueError("Duplicate criteria")
    return {"objective":objective,"constraints":constraints,"criteria":rows,
            "accepted_count":sum(r["status"]=="accepted" for r in rows),
            "criterion_count":len(rows),"all_criteria_user_accepted":all(r["status"]=="accepted" for r in rows),
            "independently_verified":False}

def handoff(comparison,selected,milestones):
    ranked=rank_approaches(**comparison)
    candidate=next((r for r in ranked["approaches"] if r["id"]==selected and r["eligible"]),None)
    if candidate is None:raise ValueError("Select an approach within reviewed constraints")
    if not isinstance(milestones,list) or not 1<=len(milestones)<=12:raise ValueError("Invalid milestones")
    steps=[]
    for i,r in enumerate(milestones,1):
        if set(r)!={"title","acceptance"}:raise ValueError("Invalid milestone")
        steps.append({"id":f"M{i}","title":clean(r["title"],160),"acceptance":clean(r["acceptance"],500),"depends_on":[f"M{i-1}"] if i>1 else [],"status":"pending"})
    return {"objective":ranked["objective"],"approach":candidate,"milestones":steps,"status":"draft_for_review","execution_started":False,"feasibility_independently_verified":False}


def run_fixed_plan(comparison,selected,milestones,check_ids):
    from time import monotonic
    from app.services.personal.v9_check_suite import CHECKS,run_check
    draft=handoff(comparison,selected,milestones)
    if not isinstance(check_ids,list) or not 1<=len(check_ids)<=6 or any(k not in CHECKS for k in check_ids) or len(set(check_ids))!=len(check_ids):
        raise ValueError("Choose distinct built-in checks")
    start=monotonic()
    limit=comparison["max_minutes"]*60
    results=[]
    stopped_reason=None
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    for identifier in check_ids:
        if monotonic()-start>=limit:
            stopped_reason="time_limit";break
        try:
            AutonomyPermissionService().require_local_level(4 if len(check_ids)>1 else 3)
        except ValueError:
            stopped_reason="action_level_restricted";break
        result=run_check(identifier)
        results.append(result)
        if result["status"]!="passed":break
    elapsed=round((monotonic()-start)*1000,2)
    passed=len(results)==len(check_ids) and all(r["status"]=="passed" for r in results)
    return {"draft":draft,"checks":results,"requested_checks":check_ids,
            "remaining_checks":check_ids[len(results):],"duration_ms":elapsed,
            "all_checks_passed":passed,"duration_within_limit":elapsed<=limit*1000,"stopped_reason":stopped_reason,
            "scope":"Only the explicitly chosen built-in diagnostic plan is executed. No arbitrary method text, spending, or independent objective verification. Time limit checked between checks; no mid-check interruption."}
