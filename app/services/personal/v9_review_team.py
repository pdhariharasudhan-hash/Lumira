"""Fixed role-based local diagnostic coordination; no arbitrary tool dispatch."""
from app.services.personal.v9_check_suite import run_check
from time import monotonic

ROLES={"engineering":("geometry",),"knowledge":("memory","study"),"reliability":("backup","dependencies")}
def review_team(roles):
    if not isinstance(roles,list) or not 1<=len(roles)<=3 or any(r not in ROLES for r in roles) or len(set(roles))!=len(roles):
        raise ValueError("Select distinct supported review roles")
    start=monotonic()
    reports=[]
    failed=False
    minimum=4 if sum(len(ROLES[r]) for r in roles)>1 else 3
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    for role in roles:
        if failed:
            reports.append({"role":role,"status":"not_started","checks":[]})
            continue
        checks=[]
        for identifier in ROLES[role]:
            try:
                AutonomyPermissionService().require_local_level(minimum)
                result=run_check(identifier)
            except (ValueError,OSError):
                result={"id":identifier,"status":"unavailable","cases":[]}
            checks.append(result)
            if result["status"]!="passed":
                failed=True
                break
        reports.append({"role":role,"status":"attention" if failed else "passed","checks":checks})
    return {"reports":reports,"all_passed":not failed,"duration_ms":round((monotonic()-start)*1000,2),
            "scope":"Fixed role-based diagnostic coordination; not independent LLM agents. Explicitly requested local checks only, no external actions."}
