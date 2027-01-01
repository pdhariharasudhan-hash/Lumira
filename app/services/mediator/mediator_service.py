"""Read-only, W02-scoped Mediator service.

This prototype performs bounded repository evidence collection only. It does
not execute shell commands, invoke arbitrary tools, mutate source files, or
write feature/memory registries. Audit persistence is mandatory and fail-closed.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from time import monotonic
from typing import Any

from app.services.mediator.mediator_models import (
    MediatorEvidence,
    MediatorRequest,
    MediatorResult,
)
from app.services.security.security_audit_log_service import SecurityAuditLogService
from app.services.mediator.w02_reconciliation_service import W02ReconciliationService


class MediatorPolicyError(ValueError):
    """Raised when a request exceeds the Mediator's fixed W02 authority."""


class MediatorService:
    """Collect a small set of allowlisted W02/source evidence records."""

    MAX_FILES = 20
    MAX_FILE_BYTES = 131_072
    ALLOWED_SUFFIXES = {".md", ".json", ".py"}
    ALLOWED_ROOTS = ("workflows/n8n", "app", "tools")
    DENIED_PARTS = {
        ".git", "__pycache__", "node_modules", ".venv", "venv",
        "logs", "secrets", "credentials",
    }
    DENIED_NAMES = {
        ".env", ".env.local", ".env.production",
        "security_audit_log.json", "project_memory.json",
    }

    def __init__(
        self,
        *,
        repository_root: str | Path | None = None,
        audit_log: SecurityAuditLogService | None = None,
    ) -> None:
        self.repository_root = (
            Path(repository_root).resolve()
            if repository_root is not None
            else Path(__file__).resolve().parents[3]
        )
        if not self.repository_root.is_dir():
            raise ValueError("Mediator repository root is unavailable")
        self.audit_log = audit_log or SecurityAuditLogService()

    def _resolve_scoped_file(self, relative_path: str, max_bytes: int) -> Path:
        if not isinstance(relative_path, str) or not relative_path:
            raise MediatorPolicyError("invalid_evidence_path")
        candidate = (self.repository_root / relative_path).resolve(strict=True)
        if not candidate.is_file():
            raise MediatorPolicyError("evidence_target_not_file")
        try:
            rel = candidate.relative_to(self.repository_root).as_posix()
        except ValueError as exc:
            raise MediatorPolicyError("evidence_path_outside_repository") from exc

        if not any(rel == root or rel.startswith(root + "/") for root in self.ALLOWED_ROOTS):
            raise MediatorPolicyError("evidence_path_outside_allowlist")
        parts = set(candidate.relative_to(self.repository_root).parts)
        if parts.intersection(self.DENIED_PARTS) or candidate.name.lower() in self.DENIED_NAMES:
            raise MediatorPolicyError("evidence_path_denied")
        if candidate.suffix.lower() not in self.ALLOWED_SUFFIXES:
            raise MediatorPolicyError("evidence_file_type_denied")
        if candidate.stat().st_size > min(max_bytes, self.MAX_FILE_BYTES):
            raise MediatorPolicyError("evidence_file_too_large")
        return candidate

    def _collect(self, request: MediatorRequest) -> tuple[list[MediatorEvidence], dict[str, Any]]:
        if len(request.evidence_scope) > min(request.budget.max_files, self.MAX_FILES):
            raise MediatorPolicyError("file_budget_exceeded")

        deadline = monotonic() + request.budget.timeout_seconds
        evidence: list[MediatorEvidence] = []
        summaries: list[dict[str, Any]] = []
        for relative in request.evidence_scope:
            if monotonic() >= deadline:
                raise MediatorPolicyError("request_time_budget_exceeded")
            path = self._resolve_scoped_file(relative, request.budget.max_file_bytes)
            stat = path.stat()
            digest = hashlib.sha256()
            chunks: list[bytes] = []
            total = 0
            with path.open("rb") as stream:
                while True:
                    if monotonic() >= deadline:
                        raise MediatorPolicyError("request_time_budget_exceeded")
                    chunk = stream.read(16_384)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > min(request.budget.max_file_bytes, self.MAX_FILE_BYTES):
                        raise MediatorPolicyError("evidence_file_too_large")
                    digest.update(chunk)
                    chunks.append(chunk)
            raw = b"".join(chunks)
            detail = f"bytes={total}; sha256={digest.hexdigest()}"
            evidence.append(MediatorEvidence(
                reference=relative,
                evidence_type="file_metadata",
                status="observed",
                detail=detail,
            ))
            summaries.append({
                "reference": relative,
                "size_bytes": total,
                "modified_ns": stat.st_mtime_ns,
                "sha256": digest.hexdigest(),
            })
            if request.operation in {"evidence_review", "reconcile", "report"}:
                try:
                    text = raw.decode("utf-8")
                except UnicodeDecodeError:
                    evidence.append(MediatorEvidence(
                        reference=relative,
                        evidence_type="source_content",
                        status="unavailable",
                        detail="File is not valid UTF-8 text; content was not interpreted.",
                    ))
                else:
                    evidence.append(MediatorEvidence(
                        reference=relative,
                        evidence_type="source_content",
                        status="observed",
                        detail=f"UTF-8 content inspected; {len(text.splitlines())} lines.",
                    ))

        return evidence, {"files_inspected": len(summaries), "files": summaries}

    def handle(self, request: MediatorRequest, *, actor: str) -> MediatorResult:
        """Audit request, enforce W02 scope, then perform read-only evidence collection."""
        if not isinstance(actor, str) or not actor.strip() or len(actor) > 100:
            raise MediatorPolicyError("invalid_actor")
        try:
            self.audit_log.append(
                event_type="mediator_request",
                action="mediator.w02",
                outcome="started",
                actor=actor.strip(),
                details={
                    "request_id": request.request_id,
                    "operation": request.operation,
                    "target": request.target,
                    "scope_count": len(request.evidence_scope),
                },
            )
        except Exception:
            return MediatorResult(
                request_id=request.request_id,
                operation=request.operation,
                status="blocked",
                blockers=["security_audit_unavailable"],
                errors=["Request blocked because the security audit could not be persisted."],
            )

        try:
            if request.operation in {"reconcile", "report"}:
                if request.evidence_scope:
                    raise MediatorPolicyError("reconcile_uses_fixed_w02_baseline")
                result, evidence = W02ReconciliationService(self.repository_root).reconcile(request)
            else:
                evidence, result = self._collect(request)
            status = "completed"
            blockers: list[str] = []
            errors: list[str] = []
            outcome = "completed"
        except (MediatorPolicyError, OSError, UnicodeError, ValueError) as exc:
            evidence = []
            result = {}
            status = "rejected" if isinstance(exc, MediatorPolicyError) else "failed"
            blockers = [str(exc)[:120]]
            errors = ["Evidence collection stopped; no further files were processed."]
            outcome = "rejected" if status == "rejected" else "failed"

        try:
            event = self.audit_log.append(
                event_type="mediator_result",
                action="mediator.w02",
                outcome=outcome,
                actor=actor.strip(),
                details={
                    "request_id": request.request_id,
                    "operation": request.operation,
                    "status": status,
                    "evidence_count": len(evidence),
                    "blockers": blockers,
                },
            )
        except Exception:
            return MediatorResult(
                request_id=request.request_id,
                operation=request.operation,
                status="blocked",
                evidence=evidence,
                blockers=blockers + ["result_audit_unavailable"],
                errors=errors + ["Final audit persistence failed; result is not certified."],
            )

        return MediatorResult(
            request_id=request.request_id,
            operation=request.operation,
            status=status,
            result=result,
            evidence=evidence,
            blockers=blockers,
            errors=errors,
            audit_reference=str(event.get("event_id", "")) or None,
        )
