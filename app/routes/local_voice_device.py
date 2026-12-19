from fastapi import APIRouter,HTTPException,UploadFile,File,Form
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt
from typing import Literal
from app.services.voice.offline_voice_session_service import OfflineSpeech,VoiceSession
from app.services.devices.laptop_bridge_service import LaptopBridge
from app.services.resources.local_inference_gate import LocalInferenceDeferred
from app.services.providers.provider_access_policy_service import ProviderAccessDenied
from app.routes.local_operations import perform

router=APIRouter(prefix="/local-voice-device")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
class Start(Confirm):
    language:Literal["en","hi","ta","es","fr"]
class SensorRule(Confirm):
    threshold:StrictInt=Field(ge=1,le=100)

def require(confirmed):
    if confirmed is not True:raise HTTPException(409,"Explicit confirmation required")
def voice(fn):
    try:return fn()
    except ProviderAccessDenied as exc:raise HTTPException(403,exc.user_message) from exc
    except LocalInferenceDeferred as exc:raise HTTPException(503,str(exc)) from exc
    except (ImportError,RuntimeError) as exc:raise HTTPException(503,"Cached local speech model unavailable") from exc
    except KeyError as exc:raise HTTPException(404,"Voice session not found") from exc
    except ValueError as exc:raise HTTPException(422,"Invalid audio or voice session") from exc
    except OSError as exc:raise HTTPException(503,"Local speech data unavailable") from exc
async def read_audio(audio):
    if not (audio.filename or "").lower().endswith(".wav"):raise HTTPException(422,"Select a PCM WAV")
    return await audio.read(2_000_001)

@router.post("/recognize")
async def recognize(audio:UploadFile=File(...),language:Literal["en","hi","ta","es","fr"]=Form(...),confirmed:bool=Form(...)):
    require(confirmed)
    data=await read_audio(audio)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(lambda:voice(lambda:OfflineSpeech().recognize(data,language)))

@router.post("/sessions")
def start(body:Start):
    require(body.confirmed)
    return perform(lambda:{"success":True,"session":VoiceSession.start(body.language)})
@router.get("/sessions/{identifier}")
def status(identifier:str):
    return perform(lambda:{"success":True,"session":VoiceSession.get(identifier)})
@router.post("/sessions/{identifier}/turn")
async def turn(identifier:str,audio:UploadFile=File(...),confirmed:bool=Form(...)):
    require(confirmed)
    data=await read_audio(audio)
    from starlette.concurrency import run_in_threadpool
    return await run_in_threadpool(lambda:voice(lambda:VoiceSession.turn(identifier,data)))
@router.post("/sessions/{identifier}/stop")
def stop(identifier:str,body:Confirm):
    require(body.confirmed)
    return perform(lambda:VoiceSession.stop(identifier))
@router.post("/device/read")
def read_device(body:Confirm):
    require(body.confirmed)
    return perform(LaptopBridge.exchange)
@router.post("/device/rule")
def rule(body:SensorRule):
    require(body.confirmed)
    return perform(lambda:LaptopBridge.exchange(body.threshold))

@router.post("/shapes")
async def shapes(image:UploadFile=File(...),confirmed:bool=Form(...)):
    require(confirmed)
    if not (image.filename or "").lower().endswith(".png"):
        raise HTTPException(422,"Select a PNG image")
    data=await image.read(2_000_001)
    from starlette.concurrency import run_in_threadpool
    from app.services.image.educational_shape_recognition_service import recognize_shapes
    return await run_in_threadpool(lambda:perform(lambda:recognize_shapes(data)))
