"""Reviewed, version-bound local research reports."""
import json
from datetime import UTC,datetime
from app.services.personal.v9_portfolio_service import research_compare
from app.services.personal.personal_os_service import PersonalMemory
from app.services.artifacts.artifact_manager_service import ArtifactManagerService

def export_report(query,reviews):
    if not isinstance(reviews,list) or not 2<=len(reviews)<=6:raise ValueError("Choose two to six reviewed sources")
    ids=[r["id"] for r in reviews]
    result=research_compare(query,ids)
    rows=[]
    for actual,review in zip(result["sources"],reviews):
        if set(review)!={"id","sha256","status","note"} or review["sha256"]!=actual["sha256"]:
            raise ValueError("Source changed; compare again")
        if review["status"] not in {"reviewed","needs_review","not_reliable"}:raise ValueError("Invalid review")
        note=PersonalMemory.clean(review["note"],500)
        # Keep citations and paragraph locations rather than copying entire sources.
        rows.append({k:actual[k] for k in ("citation","id","title","source","sha256","matching_paragraphs")}|{"paragraph_references":[e["paragraph"] for e in actual["excerpts"]],"user_review":review["status"],"review_note":note})
    report={"schema_version":1,"question":result["question"],"created_at":datetime.now(UTC).isoformat(),"sources":rows,"scope":"User-reviewed local source comparison; no independent fact verification or external retrieval."}
    artifact=ArtifactManagerService().create_artifact("reports",json.dumps(report,ensure_ascii=False,indent=2),"v9_reviewed_research_report","json")
    return {"success":True,"report":report,"artifact":artifact}
