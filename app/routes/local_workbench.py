from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool
from app.services.personal.local_workbench_service import DiagnosticJobs, MailStore, LearnedPlaybooks, VoiceConversations
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router=APIRouter(prefix="/local-workbench")
class Input(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Source(Input):
    source:str=Field(min_length=1,max_length=24000)
class Confirm(Input):
    confirmed:StrictBool
class Draft(Input):
    recipient:str=Field(default="",max_length=320)
    subject:str=Field(default="",max_length=300)
    body:str=Field(default="",max_length=12000)
class Import(Input):
    raw:str=Field(min_length=1,max_length=24000)
class Skill(Confirm):
    workflow_id:str=Field(min_length=1,max_length=128)
    title:str=Field(min_length=1,max_length=200)

def perform(fn):
    try:
        return {"success":True,**fn()}
    except (PersistenceIntegrityError,OSError) as e:
        raise HTTPException(503,"Local workbench unavailable") from e
    except KeyError as e:
        raise HTTPException(404,"Record not found") from e
    except ValueError as e:
        raise HTTPException(422,str(e)) from e

def require(request):
    if request.confirmed is not True:
        raise HTTPException(409,"Explicit confirmation required")

@router.post("/diagnostics",status_code=201)
def diagnostics(request:Source):
    return perform(lambda:{"job":DiagnosticJobs.start(request.source)})
@router.get("/diagnostics/{identifier}")
def diagnostic_status(identifier:str):
    return perform(lambda:{"job":DiagnosticJobs.get(identifier)})
@router.post("/diagnostics/{identifier}/cancel")
def cancel(identifier:str,request:Confirm):
    require(request)
    return perform(lambda:{"job":DiagnosticJobs.cancel(identifier)})

@router.get("/mail")
def mail(q:str=Query(default="",max_length=500)):
    return perform(lambda:{"items":MailStore().list(q)})
@router.post("/mail/draft",status_code=201)
def draft(request:Draft):
    return perform(lambda:{"item":MailStore().draft(**request.model_dump())})
@router.patch("/mail/{identifier}")
def edit_draft(identifier:str,request:Draft):
    return perform(lambda:{"item":MailStore().draft(**request.model_dump(),identifier=identifier)})
@router.post("/mail/import",status_code=201)
def import_mail(request:Import):
    return perform(lambda:{"item":MailStore().import_text(request.raw)})
@router.post("/mail/{identifier}/archive")
def archive(identifier:str,request:Confirm):
    require(request)
    return perform(lambda:{"item":MailStore().archive(identifier)})
@router.get("/mail/{identifier}/export")
def export(identifier:str):
    return perform(lambda:{"eml":MailStore().export(identifier)})

@router.get("/skills")
def skills():
    return perform(lambda:{"items":LearnedPlaybooks().list()})
@router.post("/skills",status_code=201)
def acquire(request:Skill):
    require(request)
    return perform(lambda:{"item":LearnedPlaybooks().acquire(request.workflow_id,request.title)})
@router.post("/skills/{identifier}/reuse",status_code=201)
def reuse(identifier:str,request:Confirm):
    require(request)
    return perform(lambda:{"workflow":LearnedPlaybooks().reuse(identifier),"executed":False})
@router.post("/skills/{identifier}/revoke")
def revoke(identifier:str,request:Confirm):
    require(request)
    return perform(lambda:{"item":LearnedPlaybooks().revoke(identifier)})

@router.get("/voice")
def voice():
    return perform(lambda:{"items":VoiceConversations.list()})
@router.post("/voice/{identifier}/{state}")
def voice_state(identifier:str,state:Literal["resume","pause"],request:Confirm):
    require(request)
    return perform(lambda:{"session":VoiceConversations.change_state(identifier,state),"recording_started":False})
