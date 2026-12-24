"""Read-only diagnostics for the supported local V9 stores and resource counters."""
from datetime import UTC,datetime
from pathlib import Path
from time import monotonic,process_time,sleep
from app.services.persistence.atomic_json_store import AtomicJsonStore
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.project_workshop_service import ComponentInventory
from app.services.personal.v9_skills_service import LocalSkills
from app.services.personal.v9_insight_service import WorkflowFeedback
from app.services.personal.v9_portfolio_service import Milestones
from app.services.creator.v9_geometry_revisions import GeometryRevisions
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.research.research_library_service import ResearchLibraryService
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.system.system_health_service import SystemHealthService
from app.services.system.outcome_insights_service import OutcomeInsightsService
from app.services.providers.provider_registry import ProviderRegistry,PROVIDER_STATUS_NAMES

from app.services.personal.v9_model_selection import Selection
from app.services.personal.v9_usage_history import Usage
from app.services.personal.v9_routines import Routines
from app.services.personal.v9_workspace_improvements import WorkspaceImprovements

# Only these exact top-level store names have known application schemas.
SCHEMAS={
 "personal_os_memories.json":PersonalMemory.validate,
 "study_review.json":StudyReview.validate,
 "component_inventory.json":ComponentInventory.validate,
 "v9_skill_records.json":LocalSkills.validate,
 "v9_workflow_feedback.json":WorkflowFeedback.validate,
 "v9_milestones.json":Milestones.validate,
 "v9_geometry_revisions.json":GeometryRevisions.validate,
 "personal_library.json":PersonalLibraryService._validate,
 "research_library.json":ResearchLibraryService._validate,
 "v9_local_model_selection.json":Selection.validate,
 "v9_probe_usage.json":Usage.validate,
 "v9_routines.json":Routines.validate,
 "v9_workspace_improvements.json":WorkspaceImprovements.validate,
}

def store_health(root=Path("memory")):
    results=[]
    for name,validate in SCHEMAS.items():
        p=root/name
        if p.is_symlink() or (p.exists() and not p.is_file()):
            status="invalid"
        elif not p.exists():
            status="not_initialized"
        else:
            try:
                if p.stat().st_size>20*1024*1024:raise ValueError("Store too large to check")
                validate(AtomicJsonStore(p).read())
                status="healthy"
            except Exception:
                status="invalid"
        results.append({"store":name,"status":status})
    return results

def cpu_sample():
    # Both intervals measure actual counters; no extrapolated usage data.
    try:
        import psutil
        cpu=psutil.cpu_percent(interval=.1)
        return {"system_percent":float(cpu),"source":"psutil","interval_ms":100}
    except Exception:
        pass
    try:
        import ctypes
        from ctypes import wintypes
        def read():
            idle,kernel,user=(wintypes.FILETIME() for _ in range(3))
            if not ctypes.windll.kernel32.GetSystemTimes(ctypes.byref(idle),ctypes.byref(kernel),ctypes.byref(user)):raise OSError()
            return tuple((v.dwHighDateTime<<32)|v.dwLowDateTime for v in (idle,kernel,user))
        a=read();sleep(.1);b=read()
        idle,kernel,user=(y-x for x,y in zip(a,b))
        total=kernel+user
        if total<=0 or not 0<=idle<=total:raise ValueError()
        return {"system_percent":round(100*(total-idle)/total,1),"source":"Windows GetSystemTimes","interval_ms":100}
    except Exception:
        return {"system_percent":None,"source":"unavailable","interval_ms":None}

def resource_review():
    base=ResourceBudgetService().snapshot()
    a=process_time();start=monotonic();cpu=cpu_sample();elapsed=monotonic()-start
    cpu["process_cpu_percent_one_core"]=round(100*(process_time()-a)/elapsed,2) if elapsed>0 else None
    try:
        outcome=OutcomeInsightsService().summary(limit=100)
        failures={"status":"recorded","outcomes":outcome["outcomes"],"failures":outcome["failures"],"scope":"Recent recorded core outcome events, not every automation."}
    except Exception:
        failures={"status":"unavailable"}
    suggestions=["Use existing local tools for simple deterministic tasks when suitable; do not assume a paid model is needed."]
    if base["resource_pressure"] in {"critical","constrained"}:
        suggestions.append("Defer optional model or media work until more memory is available.")
    if cpu["system_percent"] is not None and cpu["system_percent"]>=85:
        suggestions.append("Avoid starting another heavy workload while CPU use is high.")
    return {"success":True,"timestamp":datetime.now(UTC).isoformat(),"memory":base["memory"],"pressure":base["resource_pressure"],"cpu":cpu,
        "gpu":{"status":"unavailable","value":None},"api_spending":{"status":"unavailable","value":None},"token_usage":{"status":"unavailable","value":None},
        "automation_outcomes":failures,"recommendations":suggestions,
        "scope":"One local measurement. No provider usage accounting, GPU sensor or live cost data available; no system settings changed."}

def diagnostic_review():
    core=SystemHealthService().snapshot()
    stores=store_health()
    providers=[{"name":n,"status":"registered_not_probed" if ProviderRegistry.get(n) is not None else "not_registered"} for n in PROVIDER_STATUS_NAMES]
    resource=resource_review()
    status="attention" if core["status"]!="healthy" or any(r["status"]=="invalid" for r in stores) or resource["pressure"] in {"critical","constrained"} else "no_detected_local_fault"
    return {"success":True,"status":status,"core":core,"stores":stores,"providers":providers,"resources":resource,
        "scope":"Local checks of installed dependencies, known storage schemas, recorded outcomes and resource pressure. Provider registration does not verify connections or model loading."}
