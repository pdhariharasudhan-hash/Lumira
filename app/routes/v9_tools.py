from fastapi import APIRouter,HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt
from app.routes.personal_os import perform
from app.services.personal.v9_learning_privacy_service import StudyReview,MemoryPrivacy,compare_inventory
router=APIRouter(prefix="/v9-tools")
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Confirm(Strict):
    confirmed:StrictBool
class Card(Confirm):
    subject:str=Field(min_length=1,max_length=80)
    question:str=Field(min_length=1,max_length=300)
    answer:str=Field(min_length=1,max_length=500)
class Attempt(Confirm):
    revision:StrictInt
    response:str=Field(min_length=1,max_length=500)
class Remove(Confirm):
    revision:StrictInt
class Recall(Confirm):
    enabled:StrictBool
class Export(Confirm):
    ids:list[str]=Field(min_length=1,max_length=100)
class Requirement(Strict):
    component_id:str=Field(min_length=36,max_length=36)
    quantity:StrictInt=Field(ge=1,le=10000)
class Idea(Strict):
    title:str=Field(min_length=1,max_length=160)
    requirements:list[Requirement]=Field(min_length=1,max_length=20)
class Ideas(Strict):
    ideas:list[Idea]=Field(min_length=1,max_length=10)
def require(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
@router.get("/study")
def study():return perform(StudyReview().list)
@router.post("/study")
def add(body:Card):
    require(body)
    return perform(lambda:{"success":True,"card":StudyReview().add(**body.model_dump(exclude={"confirmed"}))})
@router.post("/study/{identifier}/attempt")
def attempt(identifier:str,body:Attempt):
    require(body)
    return perform(lambda:StudyReview().attempt(identifier,body.revision,body.response))
@router.post("/study/{identifier}/remove")
def remove(identifier:str,body:Remove):
    require(body)
    return perform(lambda:StudyReview().remove(identifier,body.revision))
@router.get("/privacy")
def privacy():return perform(MemoryPrivacy().overview)
@router.post("/privacy/{identifier}/recall")
def recall(identifier:str,body:Recall):
    require(body)
    return perform(lambda:MemoryPrivacy().recall(identifier,body.enabled))
@router.post("/privacy/export")
def export(body:Export):
    require(body)
    result=perform(lambda:MemoryPrivacy().export(body.ids))
    return JSONResponse(result,headers={"Cache-Control":"no-store","Content-Disposition":"attachment; filename=selected-memories.json"})
@router.post("/idea-stock")
def idea_stock(body:Ideas):
    return perform(lambda:compare_inventory(body.model_dump()["ideas"]))


class PracticeResponse(Strict):
    id:str=Field(min_length=36,max_length=36)
    revision:StrictInt
    response:str=Field(min_length=1,max_length=500)
class PracticeSubmit(Confirm):
    preview_token:str=Field(pattern=r"^[a-f0-9]{64}$")
    responses:list[PracticeResponse]=Field(min_length=1,max_length=12)
@router.get("/practice")
def practice_preview(subject:str|None=None,limit:int=5):
    from app.services.personal.v9_practice_session import preview
    return perform(lambda:preview(subject,limit))
@router.post("/practice")
def practice_submit(body:PracticeSubmit):
    from app.services.personal.v9_practice_session import submit
    require(body)
    return perform(lambda:submit(body.preview_token,[r.model_dump() for r in body.responses]))


class MemoryCorrection(Confirm):
    revision_token:str=Field(pattern=r"^[a-f0-9]{64}$")
    title:str=Field(min_length=1,max_length=160)
    content:str=Field(min_length=1,max_length=2000)
    tags:list[str]=Field(max_length=8)
class RecallRevoke(Confirm):
    preview_token:str=Field(pattern=r"^[a-f0-9]{64}$")
@router.get("/memory-review")
def memory_review(q:str="",kind:str|None=None,project:str|None=None):
    from app.services.personal.v9_memory_review import review
    return perform(lambda:review(q,project,kind))
@router.post("/memory-review/{identifier}/correct")
def correct_memory(identifier:str,body:MemoryCorrection):
    from app.services.personal.v9_memory_review import correct
    require(body)
    return perform(lambda:correct(identifier,**body.model_dump(exclude={"confirmed"})))
@router.get("/recall-revoke")
def preview_revoke():
    from app.services.personal.v9_memory_review import revoke_preview
    return perform(revoke_preview)
@router.post("/recall-revoke")
def apply_revoke(body:RecallRevoke):
    from app.services.personal.v9_memory_review import revoke
    require(body)
    return perform(lambda:revoke(body.preview_token))
@router.get("/privacy-inventory")
def privacy_inventory():
    from app.services.personal.v9_memory_review import inventory
    return perform(inventory)


class ReviewedApproach(Strict):
    id:str=Field(min_length=1,max_length=40)
    method:str=Field(min_length=1,max_length=500)
    minutes:StrictInt=Field(ge=1,le=1440)
    cost:StrictInt=Field(ge=0,le=100000)
    quality:StrictInt=Field(ge=1,le=5)
    reusability:StrictInt=Field(ge=1,le=5)
    automation:StrictInt=Field(ge=1,le=5)
    complexity:StrictInt=Field(ge=1,le=5)
    tools:list[str]=Field(max_length=20)
class ReviewedComparison(Confirm):
    objective:str=Field(min_length=1,max_length=1000)
    priority:str=Field(min_length=1,max_length=40)
    available_tools:list[str]=Field(max_length=20)
    max_minutes:StrictInt=Field(ge=1,le=1440)
    max_cost:StrictInt=Field(ge=0,le=100000)
    candidates:list[ReviewedApproach]=Field(min_length=6,max_length=6)
@router.post("/rank-approaches")
def rank_reviewed(body:ReviewedComparison):
    from app.services.personal.v9_approach_rank import rank_approaches
    require(body)
    return perform(lambda:rank_approaches(**body.model_dump(exclude={"confirmed"})))


class GoalCriterion(Strict):
    description:str=Field(min_length=1,max_length=500)
    status:str=Field(pattern="^(pending|accepted|rejected)$")
    evidence:str=Field(max_length=1000)
class GoalReview(Confirm):
    objective:str=Field(min_length=1,max_length=500)
    constraints:list[str]=Field(max_length=12)
    criteria:list[GoalCriterion]=Field(min_length=1,max_length=12)
class MilestoneDraft(Strict):
    title:str=Field(min_length=1,max_length=160)
    acceptance:str=Field(min_length=1,max_length=500)
class HandoffDraft(Confirm):
    comparison:ReviewedComparison
    selected:str=Field(min_length=1,max_length=40)
    milestones:list[MilestoneDraft]=Field(min_length=1,max_length=12)
class StaticSource(Confirm):
    language:str=Field(pattern="^(python|json)$")
    source:str=Field(min_length=1,max_length=20000)
@router.post("/goal-review")
def goal_review(body:GoalReview):
    from app.services.personal.v9_goal_review import review_goal
    require(body)
    return perform(lambda:review_goal(**body.model_dump(exclude={"confirmed"})))
@router.post("/approach-handoff")
def approach_handoff(body:HandoffDraft):
    from app.services.personal.v9_goal_review import handoff
    require(body)
    require(body.comparison)
    return perform(lambda:handoff(body.comparison.model_dump(exclude={"confirmed"}),body.selected,[r.model_dump() for r in body.milestones]))
@router.post("/static-review")
def static_review(body:StaticSource):
    from app.services.personal.v9_static_review import inspect_source
    require(body)
    return perform(lambda:inspect_source(body.language,body.source))


class ModelReadiness(Confirm):
    provider:str=Field(pattern="^(ollama|lm_studio|llama_cpp)$")
    expected:str=Field(min_length=1,max_length=160)
class CallReminder(Confirm):
    label:str=Field(min_length=1,max_length=200)
    start_at:str=Field(min_length=1,max_length=40)
    minutes:StrictInt=Field(ge=5,le=120)
class ReviewedCheck(HandoffDraft):
    check_id:str=Field(pattern="^(smoke|geometry|memory|study|backup|dependencies)$")
@router.post("/model-readiness")
def model_readiness(body:ModelReadiness):
    from app.services.personal.v9_local_readiness import model_readiness
    require(body)
    return perform(lambda:model_readiness(body.provider,body.expected))
@router.post("/call-reminder")
def call_reminder(body:CallReminder):
    from app.services.personal.v9_local_readiness import schedule_call
    require(body)
    return perform(lambda:schedule_call(body.label,body.start_at,body.minutes))
@router.post("/approach-check")
def approach_check(body:ReviewedCheck):
    from app.services.personal.v9_goal_review import handoff
    from app.services.personal.v9_check_suite import run_check
    require(body)
    require(body.comparison)
    def run():
        from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
        AutonomyPermissionService().require_local_level(3)
        draft=handoff(body.comparison.model_dump(exclude={"confirmed"}),body.selected,[r.model_dump() for r in body.milestones])
        result=run_check(body.check_id)
        return {"draft":draft,"check":result,"execution_scope":"Explicit built-in check only; goal and other milestones remain unverified.","duration_within_limit":result["duration_ms"]<=body.comparison.max_minutes*60000}
    return perform(run)


class CallAlert(Confirm):
    label:str=Field(min_length=1,max_length=200)
    start_at:str=Field(min_length=1,max_length=40)
class FixedCheckPlan(HandoffDraft):
    check_ids:list[str]=Field(min_length=1,max_length=6)
@router.post("/call-alert")
def call_alert(body:CallAlert):
    from app.services.personal.v9_local_readiness import schedule_call_alert
    require(body)
    return perform(lambda:schedule_call_alert(body.label,body.start_at))
@router.post("/approach-check-plan")
def approach_check_plan(body:FixedCheckPlan):
    from app.services.personal.v9_goal_review import run_fixed_plan
    require(body)
    require(body.comparison)
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    def run():
        AutonomyPermissionService().require_local_level(4 if len(body.check_ids)>1 else 3)
        return run_fixed_plan(body.comparison.model_dump(exclude={"confirmed"}),body.selected,[r.model_dump() for r in body.milestones],body.check_ids)
    return perform(run)


class PrivacyRestrict(Confirm):
    review_token:str=Field(pattern=r"^[a-f0-9]{64}$")
class ReviewTeam(Confirm):
    roles:list[str]=Field(min_length=1,max_length=3)
@router.get("/privacy-controls")
def privacy_controls():
    from app.services.personal.v9_privacy_controls import privacy_snapshot
    return perform(privacy_snapshot)
@router.post("/privacy-controls/restrict")
def privacy_restrict(body:PrivacyRestrict):
    from app.services.personal.v9_privacy_controls import restrict_cloud
    require(body)
    return perform(lambda:restrict_cloud(body.review_token))
@router.post("/privacy-controls/revoke-autonomy")
def privacy_revoke_autonomy(body:Confirm):
    from app.services.personal.v9_privacy_controls import revoke_autonomy
    require(body)
    return perform(revoke_autonomy)
class RecordedProbe(ModelReadiness):
    record_usage:StrictBool=False
@router.post("/model-probe")
def model_probe(body:RecordedProbe):
    from app.services.personal.v9_model_probe import probe
    require(body)
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    def run():
        AutonomyPermissionService().require_local_level(3)
        result=probe(body.provider,body.expected)
        if body.record_usage:
            from app.services.personal.v9_usage_history import Usage
            try:result["recording"]=Usage().record(result)
            except (ValueError,OSError):result["recording"]={"recorded":False,"reason":"history_unavailable"}
        else:result["recording"]={"recorded":False,"reason":"not_requested"}
        return result
    return perform(run)
@router.post("/review-team")
def review_team(body:ReviewTeam):
    from app.services.personal.v9_review_team import review_team,ROLES
    require(body)
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    def run():
        if any(r not in ROLES for r in body.roles):raise ValueError("Unknown review role")
        AutonomyPermissionService().require_local_level(4 if sum(len(ROLES[r]) for r in body.roles)>1 else 3)
        return review_team(body.roles)
    return perform(run)


class ActionLevel(Confirm):
    level:StrictInt=Field(ge=1,le=5)
    expected:StrictInt|None=Field(default=None,ge=1,le=5)
class RoutineCreate(Confirm):
    title:str=Field(min_length=1,max_length=160)
    due_at:str=Field(min_length=1,max_length=40)
    checks:list[str]=Field(min_length=1,max_length=6)
class RoutineAction(Confirm):
    revision:StrictInt=Field(ge=1)
    action:str=Field(pattern="^(pause|resume|cancel|recover|run-next)$")
@router.get("/action-level")
def action_level():
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    return perform(lambda:AutonomyPermissionService().action_level())
@router.post("/action-level")
def set_action_level(body:ActionLevel):
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    require(body)
    return perform(lambda:AutonomyPermissionService().set_action_level(body.level,body.expected))
@router.get("/routines")
def list_routines():
    from app.services.personal.v9_routines import Routines
    return perform(lambda:Routines().list())
@router.post("/routines")
def create_routine(body:RoutineCreate):
    from app.services.personal.v9_routines import Routines
    require(body)
    return perform(lambda:{"item":Routines().create(body.title,body.due_at,body.checks)})
@router.post("/routines/{identifier}")
def routine_action(identifier:str,body:RoutineAction):
    from app.services.personal.v9_routines import Routines
    require(body)
    return perform(lambda:{"item":Routines().run_next(identifier,body.revision) if body.action=="run-next" else Routines().change(identifier,body.revision,body.action)})


class ModelSelectionRequest(ModelReadiness):
    review_token:str=Field(pattern=r"^[a-f0-9]{64}$")
@router.get("/model-selection")
def model_selection():
    from app.services.personal.v9_model_selection import Selection
    return perform(lambda:Selection().review())
@router.post("/model-selection")
def select_model(body:ModelSelectionRequest):
    from app.services.personal.v9_model_selection import Selection
    from app.services.providers.provider_access_policy_service import ProviderAccessDenied
    require(body)
    def select():
        try:return Selection().select(body.provider,body.expected,body.review_token)
        except ProviderAccessDenied as exc:raise HTTPException(403,exc.user_message) from None
    return perform(select)
@router.post("/model-selection/clear")
def clear_selection(body:PrivacyRestrict):
    from app.services.personal.v9_model_selection import Selection
    require(body)
    return perform(lambda:Selection().clear(body.review_token))
@router.get("/probe-usage")
def probe_usage():
    from app.services.personal.v9_usage_history import Usage
    return perform(lambda:Usage().review())
@router.post("/probe-usage/clear")
def clear_probe_usage(body:PrivacyRestrict):
    from app.services.personal.v9_usage_history import Usage
    require(body)
    return perform(lambda:Usage().clear(body.review_token))


class DiagramQuestion(Confirm):
    image_base64:str=Field(min_length=1,max_length=2666668)
    question:str=Field(pattern="^(total|square|rectangle|circle|ellipse|triangle|unknown)$")
@router.post("/diagram-review")
def diagram_review(body:DiagramQuestion):
    from app.services.personal.v9_visual_learning import diagram_review
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    require(body)
    def run():
        AutonomyPermissionService().require_local_level(3)
        return diagram_review(body.image_base64,body.question)
    return perform(run)
@router.post("/visual-lesson")
def visual_lesson(body:DiagramQuestion):
    from app.services.personal.v9_visual_learning import visual_lesson
    require(body)
    return perform(lambda:visual_lesson(body.image_base64,body.question))
@router.post("/code-lesson")
def code_lesson(body:StaticSource):
    from app.services.personal.v9_visual_learning import code_lesson
    require(body)
    return perform(lambda:code_lesson(body.source,body.language))


class WorkspaceSettings(Strict):
    width:StrictInt=Field(ge=60,le=100)
    lightweight:StrictBool
    swipe:StrictBool
    swipe_threshold:StrictInt=Field(ge=60,le=160)
class WorkspacePreview(Strict):
    settings:WorkspaceSettings|None=None
    restore:StrictInt|None=Field(default=None,ge=1,le=40)
class WorkspaceApply(WorkspacePreview):
    confirmed:StrictBool
    preview_token:str=Field(pattern=r"^[a-f0-9]{64}$")
@router.get("/workspace-improvements")
def workspace_improvements():
    from app.services.personal.v9_workspace_improvements import WorkspaceImprovements
    return perform(lambda:WorkspaceImprovements().review())
@router.post("/workspace-improvements/preview")
def workspace_preview(body:WorkspacePreview):
    from app.services.personal.v9_workspace_improvements import WorkspaceImprovements
    return perform(lambda:WorkspaceImprovements().preview(body.settings.model_dump() if body.settings else None,body.restore))
@router.post("/workspace-improvements/apply")
def workspace_apply(body:WorkspaceApply):
    from app.services.personal.v9_workspace_improvements import WorkspaceImprovements
    require(body)
    return perform(lambda:WorkspaceImprovements().apply(body.settings.model_dump() if body.settings else None,body.restore,body.preview_token))
