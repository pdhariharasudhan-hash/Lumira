from fastapi import APIRouter, HTTPException, Query
from app.services.memory.memory_service import MemoryService
from app.services.system.outcome_pattern_service import OutcomePatternService
from app.services.system.learning_recommendation_service import LearningRecommendationService
from app.services.system.adaptive_execution_service import AdaptiveExecutionService
from app.services.system.execution_policy_service import ExecutionPolicyService
from app.services.work_items.next_action_service import NextActionService
from app.services.work_items.blocker_queue_service import BlockerQueueService
from app.services.system.execution_readiness_service import ExecutionReadinessService
from app.services.briefing.personal_briefing_service import PersonalBriefingService
from app.services.briefing.briefing_priority_service import BriefingPriorityService
from app.services.system.core_attention_service import CoreAttentionService
from app.services.system.decision_snapshot_service import DecisionSnapshotService
from app.services.learning.learning_evolution_service import LearningEvolutionService, LearningRegistryIntegrityError
from pydantic import BaseModel, ConfigDict, Field, StrictBool

router = APIRouter(prefix="/system/learning", tags=["learning"])
_memory = MemoryService()
_pattern = OutcomePatternService(_memory)
_learning = LearningRecommendationService(_pattern)
_readiness = ExecutionReadinessService(NextActionService(), BlockerQueueService())
_attention = CoreAttentionService(PersonalBriefingService(), BriefingPriorityService())
_decision = DecisionSnapshotService(_readiness, _attention)
_policy = ExecutionPolicyService(_pattern)
_adaptive = AdaptiveExecutionService(_decision, _learning, _policy)
_evolution = LearningEvolutionService()


class SkillRegistration(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=200)
    evidence: list[str] = Field(min_length=1, max_length=20)
    approved: StrictBool = False
    source_experience_ids: list[str] = Field(default_factory=list, max_length=20)


class KnowledgeUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    topic: str = Field(min_length=1, max_length=200)
    observation: str = Field(min_length=1, max_length=5000)
    source: str = Field(min_length=1, max_length=1000)
    approved: StrictBool = False
    source_experience_ids: list[str] = Field(default_factory=list, max_length=20)

@router.get("/patterns")
def patterns(project_id: str | None = Query(default=None, max_length=128)):
    return _pattern.summary(project_id)

@router.get("/recommendation")
def recommendation(project_id: str | None = Query(default=None, max_length=128)):
    return _learning.recommend(project_id)

@router.get("/guidance")
def guidance(project_id: str | None = Query(default=None, max_length=128)):
    return _adaptive.guidance(project_id)

@router.get("/policy")
def policy(project_id: str | None = Query(default=None, max_length=128)):
    decision = _decision.snapshot(project_id)
    return _policy.evaluate(decision["recommendation"], project_id)


@router.post("/skills")
def register_skill(request: SkillRegistration):
    try:
        return {"success": True, "skill": _evolution.register_skill(**request.model_dump())}
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503, "Learning registry unavailable or corrupt") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.post("/knowledge")
def improve_knowledge(request: KnowledgeUpdate):
    try:
        return {"success": True, "knowledge": _evolution.improve_knowledge(**request.model_dump())}
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503, "Learning registry unavailable or corrupt") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/registry")
def learning_registry(limit: int = Query(default=100, ge=1, le=200), offset: int = Query(default=0, ge=0, le=1000)):
    try:
        return _evolution.registry(limit=limit, offset=offset)
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503, "Learning registry unavailable or corrupt") from exc


class KnowledgeReview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    approved: StrictBool


@router.post("/knowledge/{update_id}/review")
def review_knowledge(update_id: str, request: KnowledgeReview):
    try:
        return {"success": True, "knowledge": _evolution.review_knowledge(update_id, request.approved)}
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503, "Learning registry unavailable") from exc
    except KeyError as exc:
        raise HTTPException(404, "Knowledge proposal not found") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/knowledge/reviewed")
def reviewed_knowledge(q: str = Query(min_length=1, max_length=500), limit: int = Query(default=20, ge=1, le=50)):
    try:
        return _evolution.search_reviewed_knowledge(q, limit)
    except LearningRegistryIntegrityError as exc:
        raise HTTPException(503, "Learning registry unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
