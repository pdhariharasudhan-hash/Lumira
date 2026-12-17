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
