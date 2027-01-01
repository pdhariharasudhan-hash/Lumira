from fastapi import APIRouter
from app.routes.personal_os import perform
from app.services.personal.v9_trace_service import overview,workflow_trace,skill_trace
router=APIRouter(prefix="/v9-trace")
@router.get("")
def trace_index():return perform(overview)
@router.get("/workflow/{identifier}")
def workflow(identifier:str):return perform(lambda:workflow_trace(identifier))
@router.get("/skill/{identifier}")
def skill(identifier:str):return perform(lambda:skill_trace(identifier))
