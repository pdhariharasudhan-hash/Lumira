from typing import Literal
from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,StrictInt,StrictBool
from app.routes.personal_os import perform
from app.services.creator.v9_geometry_service import mesh,export_mesh,check_evidence
router=APIRouter(prefix="/v9-creation")
class Shape(BaseModel):
    model_config=ConfigDict(extra="forbid")
    shape:Literal["cuboid","pyramid","triangular_prism","cylinder","cone","sphere","torus"]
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
class AssemblyPart(BaseModel):
    model_config=ConfigDict(extra="forbid")
    shape:Literal["cuboid","pyramid","triangular_prism","cylinder","cone","sphere","torus"]
    width:StrictInt=Field(ge=1,le=30)
    depth:StrictInt=Field(ge=1,le=30)
    height:StrictInt=Field(ge=1,le=30)
    offset:list[StrictInt]=Field(default_factory=lambda:[0,0,0],min_length=3,max_length=3)
class AssemblyRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    parts:list[AssemblyPart]=Field(min_length=1,max_length=8)
class AssemblyExport(AssemblyRequest):
    confirmed:StrictBool
class MatesRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    mates:list[dict]=Field(default_factory=list,max_length=24)
class AssemblyWithMates(AssemblyRequest,MatesRequest):
    pass
class AssemblyExportMates(AssemblyWithMates):
    confirmed:StrictBool
class SimulateRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    kind:str=Field(min_length=1,max_length=40)
    params:dict=Field(default_factory=dict,max_length=30)
class SimPlotRequest(SimulateRequest):
    confirmed:StrictBool
class ImportRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    format:Literal["obj","stl"]
    content:str=Field(min_length=1,max_length=50_000_000)
    save:StrictBool=False
    name:str|None=Field(default=None,max_length=100)
class DesignRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    template:str=Field(min_length=1,max_length=40)
    params:dict=Field(default_factory=dict,max_length=20)
class NlCadRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    instruction:str=Field(min_length=1,max_length=300)
class RevisionRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    kind:Literal["assembly","import","design","nl_cad"]
    name:str=Field(min_length=1,max_length=100)
    payload:dict
class CollisionRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    parts:list[AssemblyPart]=Field(min_length=1,max_length=8)
class PrintCheckRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    mesh:dict|None=None
    assembly_parts:list[dict]|None=Field(default=None,max_length=8)
@router.post("/assembly/mated")
def assembly_mated(body:AssemblyWithMates):
    from app.services.creator.v9_cad_service import assembly
    return perform(lambda:assembly([p.model_dump() for p in body.parts],body.mates))
@router.post("/assembly/mated/export")
def assembly_mated_export(body:AssemblyExportMates):
    from app.services.creator.v9_cad_service import export_assembly
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:export_assembly([p.model_dump() for p in body.parts],body.mates))
@router.post("/simulate")
def simulate(body:SimulateRequest):
    from app.services.creator.v9_simulation_service import simulate as run
    return perform(lambda:run(body.kind,body.params))
@router.post("/simulate/plot")
def simulate_plot(body:SimPlotRequest):
    from app.services.creator.v9_simulation_service import simulate as run,svg_plot
    from app.services.artifacts.artifact_manager_service import ArtifactManagerService
    import hashlib
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    def go():
        result=run(body.kind,body.params)
        content=svg_plot(result)
        artifact=ArtifactManagerService().create_artifact("exports",content,"v9_simulation_plot","svg")
        return {"success":True,"kind":result["kind"],"artifact":artifact,
                "generated_sha256":hashlib.sha256(content.encode("utf-8")).hexdigest(),
                "result_summary":{k:result[k] for k in result if k not in ("trajectory","trace","displacement")}}
    return perform(go)
@router.post("/interference")
def interference_check(body:AssemblyRequest):
    from app.services.creator.v9_cad_service import interference
    return perform(lambda:interference([p.model_dump() for p in body.parts]))
@router.post("/import")
def cad_import(body:ImportRequest):
    from app.services.creator.v9_cad_service import import_obj,import_stl,save_import
    def go():
        result=(import_obj if body.format=="obj" else import_stl)(body.content)
        if body.save:
            result["saved"]=save_import(body.content,body.name or "imported_model",body.format)
        return result
    return perform(go)
@router.post("/design")
def design_template(body:DesignRequest):
    from app.services.creator.v9_cad_service import design_template as build
    return perform(lambda:build(body.template,body.params))
@router.post("/nl-cad")
def nl_cad(body:NlCadRequest):
    from app.services.creator.v9_cad_service import nl_cad as parse
    return perform(lambda:parse(body.instruction))
@router.post("/collision")
def collision(body:CollisionRequest):
    from app.services.creator.v9_cad_service import collision as check
    return perform(lambda:check([p.model_dump() for p in body.parts]))
@router.post("/cad-revisions")
def cad_revision(body:RevisionRequest):
    from app.services.creator.v9_cad_service import CadRevisionStore
    return perform(lambda:{"success":True,"revision":CadRevisionStore().record(body.kind,body.name,body.payload)})
@router.get("/cad-revisions")
def cad_revisions(kind:str|None=None):
    from app.services.creator.v9_cad_service import CadRevisionStore
    return perform(lambda:{"success":True,"items":CadRevisionStore().list(kind)})
@router.post("/interference-mesh")
def interference_mesh(body:AssemblyRequest):
    from app.services.creator.v9_cad_service import interference_mesh as check
    return perform(lambda:check([p.model_dump() for p in body.parts]))
@router.post("/print-check")
def print_check(body:PrintCheckRequest):
    from app.services.creator.v9_cad_service import print_check as check,assembly
    if body.mesh is not None:
        return perform(lambda:check(body.mesh))
    if body.assembly_parts is not None:
        return perform(lambda:check(assembly([{"shape":p.get("shape","cuboid"),"width":p.get("width",1),"depth":p.get("depth",1),"height":p.get("height",1),"offset":p.get("offset",[0,0,0])} for p in body.assembly_parts])))
    raise HTTPException(422,"Provide mesh or assembly_parts")
class DrawingRequest(Shape):
    view:Literal["front","top","side","iso"]="front"
    confirmed:StrictBool
@router.post("/assembly")
def assembly_preview(body:AssemblyRequest):
    from app.services.creator.v9_cad_service import assembly
    return perform(lambda:assembly([p.model_dump() for p in body.parts]))
@router.post("/assembly/export")
def assembly_export(body:AssemblyExport):
    from app.services.creator.v9_cad_service import export_assembly
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:export_assembly([p.model_dump() for p in body.parts]))
@router.post("/drawing")
def drawing(body:DrawingRequest):
    from app.services.creator.v9_cad_service import drawing as draw
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    return perform(lambda:draw(**body.model_dump(exclude={"confirmed"})))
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


class GameGenRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    genre:Literal["platformer","racing","exploration"]
    params:dict=Field(default_factory=dict,max_length=20)
    save:StrictBool=False
class GameModifyRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    params:dict=Field(min_length=1,max_length=20)
@router.post("/games/engine/generate")
def game_engine_generate(body:GameGenRequest):
    from app.services.creator.game_engine import generate,GameProjectStore
    if body.save is not True:raise HTTPException(409,"Set save=true to persist a game project")
    def go():
        result=generate(body.genre,body.params)
        from app.services.artifacts.artifact_manager_service import ArtifactManagerService
        artifacts=ArtifactManagerService()
        artifact=artifacts.create_artifact("exports",result["content"],f"game_engine:{body.genre}:{result['filename']}","html")
        rec=GameProjectStore().save(body.genre,result["name"],body.params,artifact.get("id"))
        return {"success":True,"game_id":rec["game_id"],"genre":body.genre,"name":result["name"],"filename":result["filename"],"content_length":len(result["content"])}
    return perform(go)
@router.get("/games/engine/projects")
def game_engine_projects():
    from app.services.creator.game_engine import GameProjectStore
    return perform(lambda:{"success":True,"items":GameProjectStore().list()})
@router.post("/games/engine/projects/{game_id}/modify")
def game_engine_modify(game_id:str,body:GameModifyRequest):
    from app.services.creator.game_engine import GameProjectStore,generate
    def go():
        store=GameProjectStore();game=store.get(game_id)
        merged=store.modify(game_id,body.params)
        result=generate(game["genre"],merged["params"])
        return {"success":True,"game_id":game_id,"revisions":merged["revisions"],"filename":result["filename"],"content_length":len(result["content"])}
    return perform(go)

class StepExport(Shape):
    confirmed:StrictBool
class StepImport(BaseModel):
    model_config=ConfigDict(extra="forbid")
    content:str=Field(min_length=20,max_length=50_000_000)
@router.post("/step-export")
def step_export(body:StepExport):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    from app.services.creator.v9_step_service import export_step
    return perform(lambda:export_step(body.model_dump()))
@router.post("/step-import")
def step_import(body:StepImport):
    from app.services.creator.v9_step_service import import_step
    return perform(lambda:import_step(body.content))

class StepAssembly(BaseModel):
    model_config=ConfigDict(extra="forbid")
    parts:list=Field(min_length=1,max_length=25)
    confirmed:StrictBool
@router.post("/step-assembly")
def step_assembly(body:StepAssembly):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
    from app.services.creator.v9_step_service import export_assembly_step
    return perform(lambda:export_assembly_step(body.parts))
