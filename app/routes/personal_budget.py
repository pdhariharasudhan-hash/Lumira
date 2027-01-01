from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, StrictInt
from app.services.personal.budget_service import BudgetService
from app.services.persistence.atomic_json_store import PersistenceIntegrityError

router = APIRouter(prefix="/personal-budget", tags=["Personal Budget"])


class BudgetEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(max_length=10)
    amount_minor: StrictInt = Field(ge=1, le=100000000)
    category: str = Field(max_length=20)
    day: str = Field(min_length=10, max_length=10)
    note: str = Field(default="", max_length=300)


def perform(operation):
    try:
        return {"success": True, **operation(BudgetService())}
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Local budget unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Budget entry not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("")
def monthly_budget(month: str = Query(min_length=7, max_length=7)):
    return perform(lambda service: {"budget": service.month(month)})


@router.post("", status_code=201)
def add_entry(entry: BudgetEntry):
    return perform(lambda service: {"entry": service.add(**entry.model_dump())})


@router.post("/{entry_id}/void")
def void_entry(entry_id: str):
    return perform(lambda service: {"entry": service.void(entry_id)})
