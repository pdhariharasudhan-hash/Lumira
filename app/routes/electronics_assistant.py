from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from app.services.inventor.electronics_assistant_service import ElectronicsAssistantService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/electronics", tags=["Electronics Assistant"])
service = ElectronicsAssistantService()

class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    category: str = Field(min_length=1, max_length=32)
    objective: str = Field(min_length=1, max_length=5000)
    components: list[str] = Field(default_factory=list, max_length=100)

class BomRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    components: list[str] = Field(default_factory=list, max_length=100)

    inventory: dict[str, StrictInt] | None = Field(default=None, max_length=100)

class CalcRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1, max_length=32)
    params: dict = Field(default_factory=dict, max_length=10)

class PinoutRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: str = Field(min_length=1, max_length=64)

class CircuitRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    nodes: list[str] = Field(min_length=2, max_length=20)
    elements: list[dict] = Field(min_length=1, max_length=30)

class FirmwareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    platform: str = Field(min_length=1, max_length=64)
    params: dict = Field(default_factory=dict, max_length=20)

@router.post("/plan")
def create_plan(request: PlanRequest):
    authority = run_through_main_brain(
        f"Plan electronics project {request.title}: {request.objective}",
        metadata={"operation": "electronics.plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try: return {"success": True, "plan": service.create_plan(**request.model_dump())}
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/bom-template")
def bom_template(request: BomRequest):
    authority = run_through_main_brain(
        f"Create a bill-of-materials template for {len(request.components)} components",
        metadata={"operation": "electronics.bom_template"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try:
        result = {"success": True, "items": service.bom_template(request.components)}
        if request.inventory is not None:
            result["stock"] = service.component_stock(request.components, request.inventory)
        return result
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/calculations")
def calculations(request: CalcRequest):
    authority = run_through_main_brain(
        f"Run electronics calculation {request.kind}",
        metadata={"operation": "electronics.plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try: return {"success": True, "result": service.calculations(request.kind, request.params)}
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/pinout")
def pinout(request: PinoutRequest):
    authority = run_through_main_brain(
        f"Look up pinout reference for {request.platform}",
        metadata={"operation": "electronics.plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try: return service.pinout(request.platform)
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/firmware")
def firmware(request: FirmwareRequest):
    from app.services.inventor.firmware_service import generate
    authority = run_through_main_brain(
        f"Generate firmware scaffold for {request.platform}",
        metadata={"operation": "electronics.microcontroller.scaffold"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try: return generate(request.platform, request.params)
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc

@router.post("/spice-netlist")
def spice_netlist(request: CircuitRequest):
    from app.services.inventor.spice_service import netlist
    authority = run_through_main_brain(
        "Generate a SPICE netlist for a circuit",
        metadata={"operation": "electronics.circuit.plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False,
            "code": "brain_validation_failed",
            "final_status": "rejected",
            "brain": authority["brain"],
        })
    try:
        return {"success": True, "netlist": netlist(request.model_dump(), "lumira_circuit")}
    except ValueError as exc: raise HTTPException(status_code=422, detail=str(exc)) from exc
