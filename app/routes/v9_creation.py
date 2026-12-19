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


class Primitive(BaseModel):
    model_config=ConfigDict(extra="forbid")
    instruction:str=Field(min_length=1,max_length=100)
class Revision(Export):
    name:str=Field(min_length=1,max_length=100)
    parent_id:str|None=Field(None,max_length=36)
@router.post("/primitive")
def primitive(body:Primitive):
    from app.services.creator.v9_geometry_revisions import parse_primitive
    return perform(lambda:parse_primitive(body.instruction))
@router.get("/revisions")
def revisions():
    from app.services.creator.v9_geometry_revisions import GeometryRevisions
    return perform(lambda:{"success":True,"items":GeometryRevisions().list()})
@router.get("/revisions/{identifier}")
def revision(identifier:str):
    from app.services.creator.v9_geometry_revisions import GeometryRevisions
    return perform(lambda:GeometryRevisions().get(identifier))
@router.post("/revisions")
def save_revision(body:Revision):
    from app.services.creator.v9_geometry_revisions import GeometryRevisions
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:{"success":True,"revision":GeometryRevisions().save(body.name,body.parent_id,body.model_dump(exclude={"name","parent_id","confirmed"}))})
@router.post("/mesh/stl")
def stl(body:Export):
    from app.services.creator.v9_geometry_revisions import export_stl
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:export_stl(**body.model_dump(exclude={"confirmed"})))

from app.services.creator.v11_game import Brief, Save, Garage, design


@router.post("/games/design")
def game_design(body: Brief):
    return perform(lambda: design(body))


@router.get("/games")
def game_list():
    return perform(lambda: {"success": True, "items": Garage().list()})


@router.post("/games")
def game_save(body: Save):
    if not body.confirmed:
        raise HTTPException(409, "Confirm the local save.")
    return perform(lambda: {"success": True, "item": Garage().save(body)})
