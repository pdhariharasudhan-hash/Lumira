from typing import Literal
from fastapi import APIRouter,HTTPException,Query
from pydantic import BaseModel,ConfigDict,Field,StrictInt,StrictBool
from app.routes.personal_os import perform
from app.services.personal.project_workshop_service import ComponentInventory,ProjectResume,compare_approaches

router=APIRouter(prefix="/project-workshop")
class Strict(BaseModel):
    model_config=ConfigDict(extra="forbid")
class Confirmed(Strict):
    confirmed:StrictBool
class Component(Confirmed):
    name:str=Field(min_length=1,max_length=100)
    model:str=Field(min_length=1,max_length=100)
    quantity:StrictInt=Field(ge=0,le=10000)
    specifications:str=Field(min_length=1,max_length=500)
    location:str=Field(min_length=1,max_length=120)
    projects:list[str]=Field(default_factory=list,max_length=20)
    revision:StrictInt|None=None
class Remove(Confirmed):
    revision:StrictInt
class Handoff(Confirmed):
    project:str=Field(min_length=1,max_length=100)
    objective:str=Field(min_length=1,max_length=1000)
    completed:list[str]=Field(max_length=30)
    remaining:list[str]=Field(max_length=30)
    files:list[str]=Field(max_length=30)
    errors:list[str]=Field(max_length=15)
    decisions:list[str]=Field(max_length=15)
    revision:StrictInt|None=None
class Plan(Strict):
    objective:str=Field(min_length=1,max_length=1000)
    task_kind:Literal["study","research","coding","project"]
    priority:Literal["speed","efficiency","cost","quality","automation","balanced"]
    offline:StrictBool=True
    tools:list[str]=Field(default_factory=list,max_length=15)
def confirm(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
@router.get("/components")
def components(project:str|None=Query(None,max_length=100),q:str=Query("",max_length=200)):
    return perform(lambda:{"success":True,"items":ComponentInventory().list(project,q)})
@router.post("/components")
def add_component(body:Component):
    confirm(body)
    return perform(lambda:{"success":True,"item":ComponentInventory().save(None,**body.model_dump(exclude={"confirmed"}))})
@router.post("/components/{identifier}/update")
def update_component(identifier:str,body:Component):
    confirm(body)
    return perform(lambda:{"success":True,"item":ComponentInventory().save(identifier,**body.model_dump(exclude={"confirmed"}))})
@router.post("/components/{identifier}/remove")
def remove_component(identifier:str,body:Remove):
    confirm(body)
    return perform(lambda:ComponentInventory().remove(identifier,body.revision))
@router.post("/handoff")
def save_handoff(body:Handoff):
    confirm(body)
    return perform(lambda:{"success":True,"checkpoint":ProjectResume().save(**body.model_dump(exclude={"confirmed"}))})
@router.get("/handoff")
def resume(project:str=Query(min_length=1,max_length=100)):
    return perform(lambda:ProjectResume().get(project))
@router.post("/approaches")
def approaches(body:Plan):
    return perform(lambda:compare_approaches(**body.model_dump()))
