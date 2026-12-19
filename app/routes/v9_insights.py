from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,StrictBool,StrictInt,Field
from app.routes.personal_os import perform
from app.services.personal.v9_insight_service import study_insights,productivity_insights,WorkflowFeedback,evidence,project_ideas
router=APIRouter(prefix="/v9-insights")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
class Feedback(Confirm):
    receipt_id:str=Field(min_length=36,max_length=36)
    note:str=Field(min_length=1,max_length=500)
    checklist:list[str]=Field(min_length=1,max_length=8)
class Evidence(Confirm):
    kind:Literal["verified_fact","model_suggestion","personal_memory","retrieved_document","tool_result","unverified_assumption"]
    reference:str|None=Field(None,max_length=128)
    claim:str|None=Field(None,max_length=2000)
    a:StrictInt|None=None
    b:StrictInt|None=None
class Ideas(Confirm):
    interests:list[str]=Field(min_length=1,max_length=6)
    skills:list[str]=Field(max_length=6)
    budget:StrictInt=Field(ge=0,le=100000)
    components:list[str]=Field(max_length=20)
def require(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
@router.get("/study")
def study(topic:str|None=Query(None,max_length=40)):
    return perform(lambda:study_insights(topic))
@router.get("/productivity")
def productivity():return perform(productivity_insights)
@router.get("/feedback")
def feedback():return perform(lambda:{"success":True,"items":WorkflowFeedback().list()})
@router.post("/feedback")
def add_feedback(body:Feedback):
    require(body)
    return perform(lambda:{"success":True,"item":WorkflowFeedback().add(**body.model_dump(exclude={"confirmed"}))})
@router.post("/feedback/{identifier}/remove")
def remove_feedback(identifier:str,body:Confirm):
    require(body)
    return perform(lambda:WorkflowFeedback().remove(identifier))
@router.post("/evidence")
def inspect_evidence(body:Evidence):
    require(body)
    return perform(lambda:{"success":True,"evidence":evidence(**body.model_dump(exclude={"confirmed"}))})
@router.post("/ideas")
def ideas(body:Ideas):
    require(body)
    return perform(lambda:project_ideas(**body.model_dump(exclude={"confirmed"})))


@router.get("/sources")
def sources(kind:str=Query(max_length=40)):
    from app.services.personal.v9_insight_service import evidence_sources
    return perform(lambda:evidence_sources(kind))


@router.get("/study-plan")
def plan(days:int=Query(7,ge=1,le=14),cards_per_day:int=Query(5,ge=1,le=12),offset_minutes:int=Query(330,ge=-840,le=840)):
    from app.services.personal.v9_study_plan import study_plan
    return perform(lambda:study_plan(days,cards_per_day,offset_minutes))
