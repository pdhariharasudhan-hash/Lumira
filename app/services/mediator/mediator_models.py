"""Typed, fail-closed request and result contracts for the W02 Mediator.

Requester identity is deliberately NOT accepted from the request body. The API
layer must derive it from the authenticated request principal.
"""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


MediatorOperation = Literal[
    "inventory_read",
    "evidence_review",
    "reconcile",
    "report",
]


class MediatorBudget(BaseModel):
    """Hard upper bounds for the initial read-only W02 prototype."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    max_files: int = Field(default=20, ge=1, le=20)
    max_file_bytes: int = Field(default=131_072, ge=1, le=131_072)
    timeout_seconds: float = Field(default=5.0, gt=0, le=5.0)


class MediatorRequest(BaseModel):
    """Untrusted client request; authorization is performed separately."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    request_id: str = Field(min_length=1, max_length=64, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$")
    operation: MediatorOperation
    target: Literal["W02"]
    evidence_scope: list[str] = Field(default_factory=list, max_length=20)
    budget: MediatorBudget = Field(default_factory=MediatorBudget)

    @field_validator("evidence_scope")
    @classmethod
    def validate_evidence_scope(cls, values: list[str]) -> list[str]:
        """Accept only repository-relative file identifiers, never arbitrary paths."""
        normalized: list[str] = []
        seen: set[str] = set()
        for value in values:
            if not isinstance(value, str):
                raise ValueError("evidence_scope entries must be strings")
            item = value.strip().replace("\\", "/")
            parts = item.split("/")
            if (
                not item
                or len(item) > 240
                or item.startswith("/")
                or ":" in item
                or any(part in {"", ".", ".."} for part in parts)
            ):
                raise ValueError("evidence_scope entries must be safe relative paths")
            if item not in seen:
                normalized.append(item)
                seen.add(item)
        return normalized


class MediatorEvidence(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: str = Field(min_length=1, max_length=240)
    evidence_type: Literal["file_metadata", "source_content", "static_check", "runtime_check"]
    status: Literal["observed", "passed", "failed", "unavailable"]
    detail: str = Field(default="", max_length=500)


class MediatorResult(BaseModel):
    """Stable result envelope; success must never be inferred from status alone."""

    model_config = ConfigDict(extra="forbid")

    request_id: str = Field(min_length=1, max_length=64)
    status: Literal["accepted", "rejected", "completed", "blocked", "failed"]
    operation: MediatorOperation
    result: dict[str, Any] = Field(default_factory=dict)
    evidence: list[MediatorEvidence] = Field(default_factory=list, max_length=100)
    blockers: list[str] = Field(default_factory=list, max_length=50)
    errors: list[str] = Field(default_factory=list, max_length=20)
    audit_reference: str | None = Field(default=None, max_length=128)
