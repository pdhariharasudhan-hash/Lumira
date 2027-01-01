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
    routed: bool = False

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


class KicadProjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="lumira_design", min_length=1, max_length=60)

@router.post("/kicad-project")
def kicad_project(request: KicadProjectRequest):
    from app.services.inventor.spice_service import kicad_project as _kp
    authority = run_through_main_brain(
        "Generate a KiCad project file",
        metadata={"operation": "electronics.kicad.project"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    return {"success": True, "kicad_pro": _kp(request.title)}


class FirmwareValidateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=200_000)
    board: str = Field(default="arduino_uno", min_length=1, max_length=64)

@router.post("/firmware/validate")
def firmware_validate(request: FirmwareValidateRequest):
    from app.services.inventor.firmware_pipeline import validate_sketch
    authority = run_through_main_brain(
        "Validate a firmware sketch",
        metadata={"operation": "electronics.firmware.validate"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    result = validate_sketch(request.source, request.board)
    return {"success": True, **result}

@router.get("/firmware/toolchains")
def firmware_toolchains():
    from app.services.inventor.firmware_pipeline import toolchain_status
    return toolchain_status()

@router.post("/firmware/flash-plan")
def firmware_flash_plan(request: FirmwareRequest):
    from app.services.inventor.firmware_pipeline import flash_plan
    authority = run_through_main_brain(
        f"Plan firmware flashing for {request.platform}",
        metadata={"operation": "electronics.firmware.flash_plan"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    port = request.params.get("port") if isinstance(request.params, dict) else None
    if port is not None and not isinstance(port, str):
        raise HTTPException(status_code=422, detail="port must be a string")
    return flash_plan(request.platform, port)


class FirmwareBuildRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: str = Field(min_length=1, max_length=200_000)
    board: str = Field(default="arduino_uno", pattern="^(arduino_uno|esp32)$")

class SerialMonitorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    port: str = Field(min_length=1, max_length=32)
    baudrate: int = Field(default=115200, ge=300, le=4000000)
    duration_s: int = Field(default=5, ge=1, le=30)

@router.post("/firmware/build")
def firmware_build(request: FirmwareBuildRequest):
    from app.services.inventor.firmware_pipeline import build_arduino, build_esp32, validate_sketch
    authority = run_through_main_brain(
        f"Compile firmware for {request.board}",
        metadata={"operation": "electronics.firmware.build"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    check = validate_sketch(request.source)
    if not check["valid"]:
        raise HTTPException(status_code=422, detail={"success": False, "issues": check["issues"]})
    if request.board == "esp32":
        return build_esp32(request.source)
    return build_arduino(request.source)

@router.get("/firmware/devices")
def firmware_devices():
    from app.services.inventor.firmware_pipeline import detect_serial_devices
    return detect_serial_devices()

@router.post("/firmware/serial-monitor")
def firmware_serial_monitor(request: SerialMonitorRequest):
    from app.services.inventor.firmware_pipeline import serial_monitor
    authority = run_through_main_brain(
        f"Open serial monitor on {request.port}",
        metadata={"operation": "electronics.firmware.serial"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    return serial_monitor(request.port, request.baudrate, request.duration_s)

@router.post("/kicad-schematic")
def kicad_schematic(request: CircuitRequest):
    from app.services.inventor.spice_service import kicad_sch
    authority = run_through_main_brain(
        "Generate a KiCad schematic",
        metadata={"operation": "electronics.kicad.schematic"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    try:
        return {"success": True, "kicad_sch": kicad_sch(request.model_dump(), "lumira_circuit")}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/kicad-pcb")
def kicad_pcb_route(request: CircuitRequest):
    from app.services.inventor.spice_service import kicad_pcb, kicad_pcb_routed
    authority = run_through_main_brain(
        "Generate a KiCad PCB file",
        metadata={"operation": "electronics.kicad.pcb"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={
            "success": False, "code": "brain_validation_failed",
            "final_status": "rejected", "brain": authority["brain"],
        })
    routed = request.model_dump().get("routed", False)
    fn = kicad_pcb_routed if routed else kicad_pcb
    try:
        return {"success": True, "kicad_pcb": fn(request.model_dump(), "lumira_board")}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
