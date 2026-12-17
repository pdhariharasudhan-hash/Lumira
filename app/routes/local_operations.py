from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from app.services.personal.local_operations_service import LocalResourceControl, inspect_python, optimize_independent_tasks
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/local-operations")

class Source(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1,max_length=24000)

class Pause(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paused: StrictBool

class SkillReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approved: StrictBool

class IndependentTasks(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tasks: list[dict[str,str]] = Field(min_length=1,max_length=3)
    independent: StrictBool

def perform(fn):
    try:
        return fn()
    except (PersistenceIntegrityError,OSError) as exc:
        raise HTTPException(503,"Local operation data unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404,"Record not found") from exc
    except ValueError as exc:
        raise HTTPException(422,"Invalid local operation input") from exc

@router.post("/python-review")
def review(request:Source):
    return perform(lambda:inspect_python(request.source))

@router.get("/resources")
def resources():
    return perform(lambda:LocalResourceControl().status())

@router.post("/resources")
def set_resources(request:Pause):
    return perform(lambda:LocalResourceControl().set_paused(request.paused))

@router.post("/agent-plan")
def agent_plan(request:IndependentTasks):
    if request.independent is not True:
        raise HTTPException(409,"Only independent tasks may be reordered")
    return perform(lambda:optimize_independent_tasks(request.tasks))

class ExecuteIndependent(IndependentTasks):
    confirmed: StrictBool
    order: list[StrictInt] = Field(min_length=1,max_length=3)

@router.post("/agent-plan/execute")
def execute_agent_plan(request:ExecuteIndependent):
    if request.confirmed is not True or request.independent is not True:
        raise HTTPException(409,"Explicit confirmation of independent tasks required")
    plan=perform(lambda:optimize_independent_tasks(request.tasks))
    if plan["state"]!="preview" or plan["order"]!=request.order:
        raise HTTPException(409,"Plan unavailable or changed; preview again")
    from app.routes.agents import collaborate_agents, CollaborationRequest
    result=collaborate_agents(CollaborationRequest(tasks=[request.tasks[i] for i in plan["order"]]))
    return {**result,"applied_order":plan["order"],"plan":plan,"policy_changed":False,
            "executed":bool(result.get("results"))}

@router.get("/skills")
def skills(q:str=""):
    from app.services.learning.learning_evolution_service import LearningEvolutionService, LearningRegistryIntegrityError
    try:
        return LearningEvolutionService().search_reviewed_skills(q)
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503,"Skill evidence unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422,"Invalid skill query") from exc

@router.post("/skills/{skill_id}/review")
def review_skill(skill_id:str,request:SkillReview):
    from app.services.learning.learning_evolution_service import LearningEvolutionService, LearningRegistryIntegrityError
    try:
        return {"success":True,"skill":LearningEvolutionService().review_skill(skill_id,request.approved)}
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503,"Skill evidence unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404,"Skill not found") from exc
    except ValueError as exc:
        raise HTTPException(422,"Review requires active verified evidence") from exc
