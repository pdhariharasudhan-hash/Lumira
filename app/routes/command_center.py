from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt
from app.routes.personal_os import perform
from app.services.personal.context_import_service import ContextImport,project_key
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.command_center_service import CommandCenter

router=APIRouter(prefix="/command-center")
class Record(BaseModel):
    model_config=ConfigDict(extra="forbid")
    kind:Literal["conversation","goal","project","preference","habit","event","study"]
    title:str=Field(min_length=1,max_length=160)
    text:str=Field(min_length=1,max_length=2000)
    historical:StrictBool=True
class Preview(BaseModel):
    model_config=ConfigDict(extra="forbid")
    project:str=Field(min_length=1,max_length=100)
    source:str=Field(min_length=1,max_length=160)
    records:list[Record]=Field(min_length=1,max_length=30)
class Apply(Preview):
    preview_token:str=Field(pattern=r"^[a-f0-9]{64}$")
    selected:list[StrictInt]=Field(min_length=1,max_length=30)
    confirmed:StrictBool
class Correction(BaseModel):
    model_config=ConfigDict(extra="forbid")
    title:str=Field(min_length=1,max_length=160)
    text:str=Field(min_length=1,max_length=2000)
    historical:StrictBool
    confirmed:StrictBool
@router.get("")
def dashboard():
    return CommandCenter().snapshot()
@router.get("/memory")
def project_memory(project:str=Query(min_length=1,max_length=100),q:str=Query(default="",max_length=500)):
    return perform(lambda:{"success":True,"items":PersonalMemory().list(q,project_id=project_key(project),limit=100)})
@router.post("/import/preview")
def preview(body:Preview):
    return perform(lambda:ContextImport().preview(**body.model_dump()))
@router.post("/import/apply")
def apply(body:Apply):
    if body.confirmed is not True:raise HTTPException(409,"Confirm selected records")
    return perform(lambda:ContextImport().apply(**body.model_dump(exclude={"confirmed"})))
@router.post("/memory/{identifier}/correct")
def correct(identifier:str,body:Correction):
    if body.confirmed is not True:raise HTTPException(409,"Confirm correction")
    return perform(lambda:ContextImport().correct(identifier,**body.model_dump(exclude={"confirmed"})))
