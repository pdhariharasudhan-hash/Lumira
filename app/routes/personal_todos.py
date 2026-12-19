from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.personal.preference_profile_service import PreferenceProfileService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/todos", tags=["Personal To-Do"])

class TodoCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=500)
    priority: str | None = Field(default=None, max_length=20)
    project_id: str | None = Field(default=None, max_length=200)
    blocker: str | None = Field(default=None, max_length=1000)

class DeadlineUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    due_at: str | None = Field(max_length=40)

class ProgressUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    progress: StrictInt = Field(ge=0, le=100)

def perform(operation):
    try:
        return {"success": True, **operation(PersonalTodoService())}
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Personal task store unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Task not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.post("", status_code=201)
def create(request: TodoCreate):
    def create_task(service):
        values = request.model_dump()
        if values["priority"] is None:
            values["priority"] = PreferenceProfileService().task_priority()
        return {"task": service.create(**values)}
    return perform(create_task)

@router.get("")
def list_tasks(status: str | None = None):
    return perform(lambda service: {"tasks": service.list(status)})

@router.patch("/{task_id}/deadline")
def deadline(task_id: str, request: DeadlineUpdate):
    return perform(lambda service: {"task": service.set_deadline(task_id, request.due_at)})

@router.patch("/{task_id}/progress")
def progress(task_id: str, request: ProgressUpdate):
    return perform(lambda service: {"task": service.update_progress(task_id, request.progress)})

@router.post("/{task_id}/resolve-blocker")
def resolve_blocker(task_id: str):
    return perform(lambda service: {"task": service.resolve_blocker(task_id)})
