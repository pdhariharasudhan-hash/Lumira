from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,StrictBool
from app.routes.personal_os import perform
from app.services.personal.v9_skills_service import LocalSkills,memory_spaces,cross_project_search,handoff_index
router=APIRouter(prefix="/v9-skills")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
class Register(Confirm):
    name:str=Field(min_length=1,max_length=100)
    operation:str=Field(min_length=1,max_length=40)
class Run(Confirm):
    inputs:dict
class Search(Confirm):
    projects:list[str]=Field(min_length=1,max_length=10)
    query:str=Field(min_length=1,max_length=500)
def require(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
@router.get("")
def overview():return perform(LocalSkills().overview)
@router.post("/register")
def register(body:Register):
    require(body)
    return perform(lambda:{"success":True,"skill":LocalSkills().register(body.name,body.operation)})
@router.post("/{identifier}/remove")
def remove(identifier:str,body:Confirm):
    require(body)
    return perform(lambda:LocalSkills().remove(identifier))
@router.post("/{identifier}/run")
def run(identifier:str,body:Run):
    require(body)
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    def execute():
        AutonomyPermissionService().require_local_level(3)
        return LocalSkills().execute(identifier,body.inputs)
    return perform(execute)
@router.get("/project-spaces")
def spaces():return perform(lambda:{"success":True,"projects":memory_spaces()})
@router.post("/project-search")
def search(body:Search):
    require(body)
    return perform(lambda:cross_project_search(body.projects,body.query))
@router.get("/handoffs")
def handoffs():return perform(lambda:{"success":True,"items":handoff_index()})
