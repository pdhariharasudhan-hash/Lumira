from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from app.services.creator.creator_os_service import CreatorOSService
from app.services.brain.brain_authority import run_through_main_brain

router = APIRouter(prefix="/creator", tags=["Creator OS"])
service = CreatorOSService()


class CreatorRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kind: str = Field(min_length=1, max_length=32)
    title: str = Field(min_length=1, max_length=160)
    brief: str = Field(min_length=1, max_length=12000)
    audience: str = Field(default="General", max_length=160)
    slides: list[str] | None = Field(default=None, max_length=30)
    session_id: str | None = Field(default=None, max_length=128)
    project_id: str | None = Field(default=None, max_length=128)


@router.get("/status")
def creator_status():
    return {"success": True, "capabilities": sorted(service.KINDS),
            "outputs": ["SVG poster/logo concepts", "HTML presentations", "JSON storyboards", "Markdown documents and scripts", "provider-backed WAV or MP3 narration", "provider-backed MP4/WebM video when configured"],
            "provider_media_rendering": "separate configured image/video providers are required for raster/video rendering"}


class CreatorAudioRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1, max_length=20000)
    language: str = Field(default="en", pattern=r"^(en|ta|ta-en)$")
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/audio")
def create_creator_audio(request: CreatorAudioRequest):
    authority = run_through_main_brain(
        "Create a narrated audio artifact",
        session_id=request.session_id,
        metadata={"operation": "creator.audio"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={"success": False, "code": "brain_validation_failed", "final_status": "rejected", "brain": authority["brain"]})
    try:
        result = service.synthesize_audio(text=request.text, language=request.language)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result.get("code") == "speech_provider_unavailable":
        raise HTTPException(status_code=501, detail=result)
    if result.get("code") in {"external_provider_consent_required", "local_provider_blocked"}:
        raise HTTPException(status_code=403, detail=result)
    if result.get("code") in {"provider_policy_unavailable", "provider_policy_invalid"}:
        raise HTTPException(status_code=503, detail=result)
    if result.get("code") == "speech_provider_error":
        raise HTTPException(status_code=503, detail=result)
    if result.get("success") is not True:
        raise HTTPException(status_code=502, detail=result)
    return result


class CreatorVideoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    prompt: str = Field(min_length=1, max_length=12000)
    duration_seconds: int = Field(default=5, ge=1, le=60)
    aspect_ratio: str = Field(default="16:9", pattern=r"^(16:9|9:16|1:1)$")
    session_id: str | None = Field(default=None, max_length=128)


@router.post("/video")
def create_creator_video(request: CreatorVideoRequest):
    authority = run_through_main_brain(
        request.prompt,
        session_id=request.session_id,
        metadata={"operation": "creator.video"},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={"success": False, "code": "brain_validation_failed", "final_status": "rejected", "brain": authority["brain"]})
    try:
        result = service.generate_video(**request.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result.get("code") == "video_provider_unavailable":
        raise HTTPException(status_code=501, detail=result)
    if result.get("code") in {"external_provider_consent_required", "local_provider_blocked"}:
        raise HTTPException(status_code=403, detail=result)
    if result.get("success") is not True:
        raise HTTPException(status_code=503, detail=result)
    return result


@router.post("/create")
def create_creator_artifact(request: CreatorRequest):
    authority = run_through_main_brain(
        f"Create {request.kind}: {request.title}. {request.brief}",
        session_id=request.session_id,
        project_id=request.project_id,
        metadata={"operation": "creator.artifact", "kind": request.kind},
    )
    if authority["authorized"] is not True:
        raise HTTPException(status_code=409, detail={"success": False, "code": "brain_validation_failed", "final_status": "rejected", "brain": authority["brain"]})
    try:
        return service.create(**request.model_dump(exclude={"session_id", "project_id"}))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Creator artifact could not be stored") from exc


class LocalSoundRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    style: str = Field(pattern="^(soft_chime|gentle_bell|page_turn)$")
    duration_seconds: int = Field(ge=1, le=3)


class LocalMusicRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    style: str = Field(pattern="^(bright|gentle|curious)$")
    tempo: int = Field(ge=60, le=140)
    repeats: int = Field(ge=1, le=3)


class LocalModelRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    shape: str = Field(pattern="^(cube|pyramid|triangular_prism)$")
    size: int = Field(ge=1, le=10)


def _local_media(action, request):
    from app.services.creator.local_media_service import LocalMediaService
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    from app.routes.artifacts import _public_artifact
    authority = run_through_main_brain("Create a local educational " + action + " artifact",
        metadata={"operation": "creator.local_media", "kind": action})
    if authority.get("authorized") is not True:
        raise HTTPException(409, "Main Brain did not authorize media creation")
    try:
        result = getattr(LocalMediaService(), action)(**request.model_dump())
        result["artifact"] = _public_artifact(result["artifact"])
        return result
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Local media storage unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/local-sound")
def local_sound(request: LocalSoundRequest):
    return _local_media("sound", request)


@router.post("/local-music")
def local_music(request: LocalMusicRequest):
    return _local_media("music", request)


@router.post("/local-model")
def local_model(request: LocalModelRequest):
    return _local_media("model", request)
