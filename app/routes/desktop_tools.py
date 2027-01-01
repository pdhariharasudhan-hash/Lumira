from fastapi import APIRouter,HTTPException
from pydantic import BaseModel,ConfigDict,Field,StrictBool,StrictInt
from typing import Literal
from fastapi.responses import HTMLResponse
from subprocess import TimeoutExpired
from app.services.desktop.companion_service import Companion
from app.services.desktop.local_release_service import LocalRelease
from app.routes.local_operations import perform

router=APIRouter(prefix="/desktop-tools")
class Confirm(BaseModel):
    model_config=ConfigDict(extra="forbid")
    confirmed:StrictBool
class Interaction(Confirm):
    action:Literal["set","append","count"]
    text:str|None=Field(default=None,max_length=8000)
class Automation(Confirm):
    steps:list[dict]=Field(min_length=1,max_length=8)
class Release(Confirm):
    title:str=Field(min_length=1,max_length=120)
    notes:str=Field(min_length=1,max_length=8000)

def require(body):
    if body.confirmed is not True:raise HTTPException(409,"Explicit confirmation required")

@router.post("/companion")
def start(body:Confirm):
    require(body)
    return perform(Companion.start)
@router.get("/companion")
def current():
    return perform(Companion.current)
@router.get("/companion/{identifier}")
def observe(identifier:str):
    return perform(lambda:Companion.observe(identifier))
@router.post("/companion/{identifier}/interact")
def interact(identifier:str,body:Interaction):
    require(body)
    return perform(lambda:Companion.interact(identifier,body.action,body.text))
@router.post("/companion/{identifier}/automate")
def automate(identifier:str,body:Automation):
    require(body)
    return perform(lambda:Companion.automate(identifier,body.steps))
@router.post("/companion/{identifier}/close")
def close(identifier:str,body:Confirm):
    require(body)
    return perform(lambda:Companion.close(identifier))
@router.post("/release")
def release(body:Release):
    require(body)
    try:
        return perform(lambda:LocalRelease().build(body.title,body.notes))
    except TimeoutExpired as exc:
        raise HTTPException(503,"Local release stage timed out") from exc

@router.get("/release/{identifier}/preview")
def preview_release(identifier:str):
    markup=perform(lambda:LocalRelease().preview(identifier))
    return HTMLResponse(markup,headers={"Content-Security-Policy":"default-src 'none'; style-src 'unsafe-inline'; sandbox","X-Content-Type-Options":"nosniff","Cache-Control":"no-store"})


class BatteryRule(Confirm):
    threshold:StrictInt=Field(ge=1,le=100)

@router.post("/companion/{identifier}/battery-rule")
def battery_rule(identifier:str,body:BatteryRule):
    require(body)
    from app.services.devices.local_battery_rule import evaluate_battery_rule
    return perform(lambda:evaluate_battery_rule(identifier,body.threshold))
