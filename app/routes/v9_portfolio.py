from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt
from app.routes.personal_os import perform
from app.services.personal.v9_portfolio_service import Milestones,portfolio,research_compare
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.sessions.session_manager_service import redact_sensitive_text
router=APIRouter(prefix="/v9-portfolio")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
class Milestone(Confirm):
    project:str=Field(min_length=1,max_length=100)
    phase:str=Field(min_length=1,max_length=80)
    title:str=Field(min_length=1,max_length=160)
    acceptance:str=Field(min_length=1,max_length=500)
    status:Literal["planned","active","blocked","reviewed_complete"]
    note:str=Field(min_length=1,max_length=500)
    receipt_id:str|None=Field(None,max_length=36)
    revision:StrictInt|None=None
class Remove(Confirm):
    revision:StrictInt
class Compare(Confirm):
    query:str=Field(min_length=1,max_length=300)
    identifiers:list[str]=Field(min_length=2,max_length=6)
def require(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
@router.get("")
def view(project:str=Query(min_length=1,max_length=100)):return perform(lambda:portfolio(project))
@router.post("/milestones")
def create(body:Milestone):
    require(body)
    return perform(lambda:{"success":True,"item":Milestones().save(None,**body.model_dump(exclude={"confirmed"}))})
@router.post("/milestones/{identifier}/update")
def update(identifier:str,body:Milestone):
    require(body)
    return perform(lambda:{"success":True,"item":Milestones().save(identifier,**body.model_dump(exclude={"confirmed"}))})
@router.post("/milestones/{identifier}/remove")
def remove(identifier:str,body:Remove):
    require(body)
    return perform(lambda:Milestones().remove(identifier,body.revision))
@router.get("/documents")
def documents():
    return perform(lambda:{"success":True,"items":[{"id":r["item_id"],"title":redact_sensitive_text(r["title"])} for r in PersonalLibraryService().list(item_type="document",limit=100)]})
@router.post("/research")
def compare(body:Compare):
    require(body)
    return perform(lambda:research_compare(body.query,body.identifiers))


class SourceReview(BaseModel):
    model_config=ConfigDict(extra="forbid")
    id:str=Field(min_length=1,max_length=128)
    sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    status:Literal["reviewed","needs_review","not_reliable"]
    note:str=Field(min_length=1,max_length=500)
class Report(Confirm):
    query:str=Field(min_length=1,max_length=300)
    reviews:list[SourceReview]=Field(min_length=2,max_length=6)
@router.post("/research-report")
def research_report(body:Report):
    from app.services.personal.v9_research_report import export_report
    require(body)
    return perform(lambda:export_report(body.query,[r.model_dump() for r in body.reviews]))
