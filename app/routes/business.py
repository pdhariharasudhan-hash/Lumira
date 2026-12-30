"""AI Business Empire routes: 16 disclosed business methods, reserved
Method 17, idea evaluator and unified project persistence."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from app.services.business.business_studio_service import BusinessStudioService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/business", tags=["AI Business Empire"])
service = BusinessStudioService()


class BrainGuard:
    @staticmethod
    def check(message: str, session_id: str | None, operation: str) -> None:
        authority = run_through_main_brain(
            message,
            session_id=session_id,
            metadata={"operation": operation},
        )
        if authority["authorized"] is not True:
            raise HTTPException(status_code=409, detail={
                "success": False,
                "code": "brain_validation_failed",
                "final_status": "rejected",
                "brain": authority["brain"],
            })


@router.get("/methods")
def list_methods():
    return {"success": True, "methods": service.methods(),
            "reserved_slot": "Method 17 — Not disclosed"}


class EvaluateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    idea: str = Field(min_length=3, max_length=2000)
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/evaluate")
def evaluate_idea(request: EvaluateRequest):
    BrainGuard.check(request.idea, request.session_id, "business.evaluate")
    try:
        return service.evaluate(request.idea)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    method: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    brief: str = Field(min_length=1, max_length=12000)
    audience: str = Field(default="General", max_length=160)
    extra: dict[str, Any] | None = Field(default=None)
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/projects")
def generate_project(request: GenerateRequest):
    BrainGuard.check(f"{request.method}: {request.title}", request.session_id, "business.generate")
    try:
        return service.generate(
            method=request.method,
            title=request.title,
            brief=request.brief,
            audience=request.audience,
            extra=request.extra or {},
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/projects")
def list_projects(limit: int = 50):
    return {"success": True, "projects": service.list_projects(min(max(limit, 1), 200))}


@router.get("/projects/{project_id}")
def get_project(project_id: str):
    try:
        return {"success": True, "project": service.get_project(project_id)}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


class ApproveRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=1, max_length=64)
    confirmed: bool = False


@router.post("/projects/{project_id}/approve")
def approve_action(project_id: str, request: ApproveRequest):
    try:
        return service.approve(project_id, request.action, request.confirmed)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/projects/{project_id}/export")
def export_project(project_id: str):
    try:
        return service.export_project(project_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
