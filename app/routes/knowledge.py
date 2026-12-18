from typing import Any, Literal

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.knowledge.document_generation_service import (
    DocumentGenerationService,
    OfficeDocumentUnavailable,
)
from app.services.knowledge.document_ingestion_service import DocumentIngestionService
from app.services.knowledge.knowledge_library_service import KnowledgeLibraryService

router = APIRouter(prefix="/knowledge", tags=["Knowledge Library"])
document_ingestion = DocumentIngestionService()


@router.post("/documents")
async def ingest_document(
    file: UploadFile = File(...),
    project_id: str | None = Query(default=None, max_length=200),
):
    try:
        content = await file.read(DocumentIngestionService.MAX_BYTES + 1)
        result = document_ingestion.ingest(file.filename or "", content, project_id=project_id)
        if not result["success"]:
            status = 413 if result["code"] == "document_too_large" else 503 if result["code"] == "document_storage_failed" else 422
            raise HTTPException(status_code=status, detail=result)
        return result
    except HTTPException:
        raise
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Document ingestion is unavailable") from exc

@router.get("/overview")
def knowledge_overview():
    try:
        return {"success": True, "overview": KnowledgeLibraryService().overview()}
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Knowledge library is unavailable") from exc

@router.get("/recent")
def recent_knowledge(
    note_limit: int = Query(default=10, ge=0, le=100),
    research_limit: int = Query(default=10, ge=0, le=100),
):
    try:
        return {"success": True, "recent": KnowledgeLibraryService().recent(note_limit, research_limit)}
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Knowledge library is unavailable") from exc

@router.get("/digest")
def knowledge_digest(q: str = Query(min_length=1, max_length=500), limit: int = Query(default=10, ge=1, le=50)):
    try:
        return {"success": True, "digest": KnowledgeLibraryService().digest(q, limit)}
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Knowledge library is unavailable") from exc


@router.get("/search")
def search_knowledge(q: str = Query(min_length=1, max_length=500), limit: int = Query(default=50, ge=0, le=100)):
    try:
        return {"success": True, **KnowledgeLibraryService().search(q, limit)}
    except (ValueError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Knowledge library is unavailable") from exc



class OfficeDocumentGenerationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format: Literal["docx", "xlsx", "pptx"]
    title: str = Field(min_length=1, max_length=200)
    paragraphs: list[str] = Field(default_factory=list, max_length=500)
    tables: list[list[list[str]]] = Field(default_factory=list, max_length=20)
    sheets: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
    slides: list[dict[str, Any]] = Field(default_factory=list, max_length=100)


@router.post("/documents/generate", status_code=201)
def generate_office_document(request: OfficeDocumentGenerationRequest):
    try:
        generated = DocumentGenerationService().generate(
            request.model_dump(exclude_unset=True)
        )
    except OfficeDocumentUnavailable as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "office_generator_unavailable", "message": str(exc)},
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "invalid_document_request", "message": str(exc)}) from exc

    try:
        artifact = ArtifactManagerService().create_binary_artifact(
            "generated_files",
            generated.content,
            "knowledge.office_generation",
            generated.extension,
        )
    except (OSError, ValueError) as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "office_artifact_storage_failed", "message": "Generated document could not be stored."},
        ) from exc

    return {
        "success": True,
        "document": {
            "artifact_id": artifact["artifact_id"],
            "filename": generated.filename,
            "format": generated.extension,
            "content_type": generated.content_type,
            "content_bytes": len(generated.content),
            "download_url": f"/artifacts/{artifact['artifact_id']}/content",
        },
    }
