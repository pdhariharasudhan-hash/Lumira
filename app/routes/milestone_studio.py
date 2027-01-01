from fastapi import APIRouter, HTTPException, UploadFile, File
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from typing import Literal
from subprocess import TimeoutExpired
from app.services.creator.visual_studio_service import VisualStudio
from app.services.voice.voice_activity_service import analyze_voice_activity
from app.services.personal.diagnostic_recovery_service import DiagnosticRecovery
from app.routes.local_operations import perform

router=APIRouter(prefix="/milestone-studio")
class Visual(BaseModel):
    model_config=ConfigDict(extra="forbid")
    scene:Literal["orbit","waves","geometric"]
    palette:Literal["ocean","sunset","forest"]
class Animation(Visual):
    seconds:StrictInt=Field(ge=1,le=3)
class Source(BaseModel):
    model_config=ConfigDict(extra="forbid")
    source:str=Field(min_length=1,max_length=24000)
class Retry(Source):
    confirmed:StrictBool

@router.post("/image")
def image(request:Visual):
    return perform(lambda:VisualStudio().image(**request.model_dump()))

@router.post("/video")
def video(request:Animation):
    try:
        return perform(lambda:VisualStudio().video(**request.model_dump()))
    except (ImportError,TimeoutExpired) as exc:
        raise HTTPException(503,"Local encoder unavailable") from exc

@router.post("/voice-activity")
async def voice_activity(audio:UploadFile=File(...)):
    if not (audio.filename or "").lower().endswith(".wav"):
        raise HTTPException(422,"Select a PCM WAV file")
    data=await audio.read(6_000_001)
    try:
        return perform(lambda:analyze_voice_activity(data))
    except ImportError as exc:
        raise HTTPException(503,"Local voice activity detector unavailable") from exc

@router.post("/checkpoints")
def checkpoint(request:Source):
    return perform(lambda:{"success":True,"checkpoint":DiagnosticRecovery().create(request.source)})

@router.get("/checkpoints")
def checkpoints():
    return perform(lambda:{"success":True,"items":DiagnosticRecovery().list()})

@router.get("/checkpoints/{identifier}")
def checkpoint_status(identifier:str):
    return perform(lambda:{"success":True,**DiagnosticRecovery().status(identifier)})

@router.post("/checkpoints/{identifier}/run")
def checkpoint_run(identifier:str,request:Retry):
    if request.confirmed is not True: raise HTTPException(409,"Confirm the diagnostic run")
    return perform(lambda:{"success":True,**DiagnosticRecovery().run(identifier,request.source)})
