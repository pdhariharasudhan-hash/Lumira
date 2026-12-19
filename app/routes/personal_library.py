from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from app.services.knowledge.personal_library_service import PersonalLibraryService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/personal-library", tags=["Personal Library"])

class LibraryItemCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    item_type: str = Field(min_length=1, max_length=32)
    content: str = Field(default="", max_length=100000)
    project_id: str | None = Field(default=None, max_length=200)
    source: str | None = Field(default=None, max_length=2000)

class RenameRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)

def perform(operation):
    try:
        return {"success": True, **operation(PersonalLibraryService())}
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Personal library unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Library item not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc

@router.post("", status_code=201)
def add_item(request: LibraryItemCreate):
    return perform(lambda service: {"item": service.add(**request.model_dump())})

@router.get("")
def list_items(item_type: str | None = None, project_id: str | None = None, limit: int = Query(default=100, ge=0, le=200)):
    return perform(lambda service: {"items": service.list(item_type, project_id, limit)})

@router.get("/search")
def search_items(q: str = Query(min_length=1, max_length=500), limit: int = Query(default=50, ge=1, le=200), item_type: str | None = None):
    return perform(lambda service: {"items": service.search(q, limit, item_type)})

@router.get("/{item_id}")
def get_item(item_id: str):
    def get(service):
        item = service.get(item_id)
        if item is None:
            raise KeyError()
        return {"item": item}
    return perform(get)

@router.patch("/{item_id}")
def rename_item(item_id: str, request: RenameRequest):
    return perform(lambda service: {"item": service.rename(item_id, request.title)})
