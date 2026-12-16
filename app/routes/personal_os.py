from typing import Literal
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt
from app.services.personal.personal_os_service import PersonalMemory, DailyAssistant
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/personal-os")

class MemoryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: Literal["conversation","goal","project","preference","habit","event","study"]
    title: str = Field(min_length=1, max_length=160)
    text: str = Field(min_length=1, max_length=2000)
    tags: list[str] = Field(default_factory=list, max_length=8)
    recall: StrictBool = False

class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: StrictBool

class CheckIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    offset_minutes: StrictInt = Field(default=330, ge=-840, le=840)
    hour: StrictInt = Field(default=7, ge=0, le=23)

def perform(fn):
    try:
        return fn()
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Local data unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Record not found") from exc
    except ValueError as exc:
        raise HTTPException(422, "Invalid personal OS input or data") from exc

@router.get("/memory")
def list_memories(q: str = Query(default="", max_length=500)):
    return perform(lambda: {"success": True, "items": PersonalMemory().list(q)})

@router.post("/memory", status_code=201)
def add_memory(request: MemoryInput):
    return perform(lambda: {"success": True, "item": PersonalMemory().add(**request.model_dump())})

@router.post("/memory/{identifier}/remove")
def remove_memory(identifier: str, request: Confirmation):
    if request.confirmed is not True:
        raise HTTPException(409, "Confirmation required")
    return perform(lambda: {"success": True, **PersonalMemory().remove(identifier)})

@router.get("/graph")
def graph():
    return perform(lambda: {"success": True, **PersonalMemory().graph()})

@router.get("/briefing")
def briefing(offset_minutes: int = Query(default=330, ge=-840, le=840)):
    return perform(lambda: DailyAssistant().build(offset_minutes))

@router.post("/check-in")
def check_in(request: CheckIn):
    return perform(lambda: DailyAssistant().check_in(**request.model_dump()))
