from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,StrictInt,StrictBool
from app.routes.personal_os import perform
from app.services.creator.v9_geometry_service import mesh,export_mesh,check_evidence
router=APIRouter(prefix="/v9-creation")
class Shape(BaseModel):
    model_config=ConfigDict(extra="forbid")
    shape:Literal["cuboid","pyramid","triangular_prism"]
    width:StrictInt=Field(ge=1,le=30)
    depth:StrictInt=Field(ge=1,le=30)
    height:StrictInt=Field(ge=1,le=30)
class Export(Shape):
    confirmed:StrictBool
@router.post("/mesh")
def preview(body:Shape):
    return perform(lambda:mesh(**body.model_dump()))
@router.post("/mesh/export")
def export(body:Export):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:export_mesh(**body.model_dump(exclude={"confirmed"})))
@router.get("/evidence/{identifier}")
def evidence(identifier:str):
    return perform(lambda:check_evidence(identifier))
