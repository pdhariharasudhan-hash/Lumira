from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.documentation.project_documentation_service import ProjectDocumentationService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/project-documentation", tags=["Project Documentation"])
service = ProjectDocumentationService()

class DocumentationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    objective: str = Field(min_length=1, max_length=5000)
    components: list[str] = Field(default_factory=list, max_length=100)
    decisions: list[str] = Field(default_factory=list, max_length=100)
    session_id: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=128)

@router.post("/generate")
def generate(request: DocumentationRequest):
    authority = run_through_main_brain(
        f"Generate project documentation: {request.title}. {request.objective}",
        session_id=request.session_id,
        project_id=request.project_id,
        metadata={"operation": "documentation.generate"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={"success": False, "code": "brain_validation_failed", "final_status": "rejected", "brain": authority["brain"]})
    try:
        return {"success": True, "documentation": service.generate(**request.model_dump())}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
