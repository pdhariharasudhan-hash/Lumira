"""Deterministic, read-only W02 requirement-to-source reconciliation.

Source inspection is not runtime verification. This service never marks a
requirement VERIFIED or ACCEPTED; those states require separate evidence and
explicit owner review.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from time import monotonic
from pathlib import Path
from typing import Any

from app.services.mediator.mediator_models import MediatorEvidence, MediatorRequest


class W02ReconciliationService:
    REQUIREMENTS_FILE = "workflows/n8n/W02_ATOMIC_REQUIREMENTS.md"
    MATRIX_FILE = "workflows/n8n/W02_RECONCILIATION_MATRIX.md"
    SOURCE_MAP_FILE = "workflows/n8n/W02_SOURCE_PATH_MAP.json"
    MAX_SOURCE_FILES = 20
    SAFE_SUFFIXES = {".py", ".md", ".json", ".toml", ".ini", ".txt", ".yml",
                     ".yaml", ".ts", ".tsx", ".js", ".jsx"}
    DENIED_PARTS = {".git", "__pycache__", "node_modules", ".venv", "venv",
                    "logs", "secrets", "credentials", "memory", "data", "generated",
                    "artifacts"}
    ROOTS = ("app", "workflows/n8n", "tools", "lumira_desktop")

    def __init__(self, repository_root: str | Path):
        self.root = Path(repository_root).resolve()
        if not self.root.is_dir():
            raise ValueError("W02 repository root is unavailable")

    def _safe_path(self, relative: str) -> Path | None:
        normalized = relative.replace("\\", "/") if isinstance(relative, str) else ""
        parts = normalized.split("/")
        if (
            not normalized
            or normalized.startswith("/")
            or ":" in normalized
            or any(part in {"", ".", ".."} for part in parts)
            or not any(normalized == root or normalized.startswith(root + "/") for root in self.ROOTS)
            or any(part in self.DENIED_PARTS or part.startswith(".") for part in parts)
        ):
            return None
        current = self.root
        try:
            for part in parts:
                current = current / part
                if current.is_symlink() or (
                    hasattr(current, "is_junction") and current.is_junction()
                ):
                    return None
            path = current.resolve(strict=True)
            path.relative_to(self.root)
        except (OSError, ValueError):
            return None
        return path

    def _read_baseline(self, relative: str) -> str:
        path = self._safe_path(relative)
        if path is None or not path.is_file() or path.stat().st_size > 131_072:
            raise ValueError(f"required_w02_baseline_unavailable:{relative}")
        return path.read_text(encoding="utf-8")

    @staticmethod
    def _parse_requirements(text: str) -> list[dict[str, str]]:
        rows = []
        pattern = re.compile(
            r"^-\s+(R\d{2}\.\d+):\s+(.*?)(?:\s+Depends:\s+(.*?))?\s+Acceptance:\s+(.+)$"
        )
        for line in text.splitlines():
            match = pattern.match(line.strip())
            if match:
                req_id, description, dependencies, acceptance = match.groups()
                rows.append({
                    "requirement_id": req_id,
                    "domain_id": req_id.split(".")[0],
                    "description": description.strip(),
                    "dependencies": (dependencies or "").strip(),
                    "acceptance_criteria": acceptance.strip(),
                })
        if not rows:
            raise ValueError("no_atomic_requirements_parsed")
        return rows

    @staticmethod
    def _parse_domain_sources(text: str) -> dict[str, dict[str, Any]]:
        domains: dict[str, dict[str, Any]] = {}
        for line in text.splitlines():
            if not line.startswith("|"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if len(cells) < 4 or not re.fullmatch(r"R\d{2}", cells[0]):
                continue
            refs = re.findall(r"\b(?:app|workflows/n8n|tools)/[A-Za-z0-9_./-]+", cells[2])
            clean_refs = []
            for ref in refs:
                ref = ref.rstrip(".,;:")
                if ref not in clean_refs:
                    clean_refs.append(ref)
            domains[cells[0]] = {
                "domain": cells[1],
                "source_description": cells[2],
                "source_references": clean_refs,
                "assessment": cells[3],
            }
        return domains

    @staticmethod
    def _parse_source_map(text: str) -> dict[str, dict[str, Any]]:
        data = json.loads(text)
        if data.get("schema_version") != 1 or not isinstance(data.get("domains"), list):
            raise ValueError("invalid_w02_source_map_schema")
        mapped: dict[str, dict[str, Any]] = {}
        for item in data["domains"]:
            if not isinstance(item, dict):
                raise ValueError("invalid_w02_source_map_entry")
            domain_id = item.get("id")
            paths = item.get("paths")
            if not isinstance(domain_id, str) or not re.fullmatch(r"R\d{2}", domain_id):
                raise ValueError("invalid_w02_source_map_domain_id")
            if domain_id in mapped or not isinstance(paths, list) or not all(
                isinstance(path, str) for path in paths
            ):
                raise ValueError("invalid_w02_source_map_paths")
            mapped[domain_id] = {
                "paths": paths,
                "note": str(item.get("note", ""))[:500],
            }
        return mapped

    def _expand_reference(self, relative: str, deadline: float) -> list[Path]:
        path = self._safe_path(relative)
        if path is None:
            return []
        if path.is_file():
            return [path] if path.suffix.lower() in self.SAFE_SUFFIXES else []
        if not path.is_dir():
            return []
        found: list[Path] = []
        for base, directories, filenames in os.walk(path, followlinks=False):
            if monotonic() >= deadline:
                raise TimeoutError("w02_source_scan_timeout")
            base_path = Path(base)
            directories[:] = sorted(
                name for name in directories
                if name not in self.DENIED_PARTS
                and not name.startswith(".")
                and not (base_path / name).is_symlink()
            )
            for filename in sorted(filenames):
                if monotonic() >= deadline:
                    raise TimeoutError("w02_source_scan_timeout")
                candidate = base_path / filename
                try:
                    candidate.relative_to(self.root)
                    if candidate.is_symlink() or candidate.suffix.lower() not in self.SAFE_SUFFIXES:
                        continue
                    rel_parts = candidate.relative_to(self.root).parts
                    if any(part in self.DENIED_PARTS or part.startswith(".") for part in rel_parts):
                        continue
                    found.append(candidate)
                except (OSError, ValueError):
                    continue
                if len(found) >= self.MAX_SOURCE_FILES:
                    return found
        return found

    def reconcile(self, request: MediatorRequest) -> tuple[dict[str, Any], list[MediatorEvidence]]:
        deadline = monotonic() + request.budget.timeout_seconds
        requirements = self._parse_requirements(self._read_baseline(self.REQUIREMENTS_FILE))
        domains = self._parse_domain_sources(self._read_baseline(self.MATRIX_FILE))
        source_map = self._parse_source_map(self._read_baseline(self.SOURCE_MAP_FILE))
        if set(source_map) != set(domains):
            raise ValueError("w02_source_map_domain_coverage_mismatch")

        source_paths: dict[str, list[str]] = {}
        unresolved_paths: dict[str, list[str]] = {}
        for domain_id, mapping in source_map.items():
            resolved: list[str] = []
            unresolved: list[str] = []
            for ref in mapping["paths"]:
                path = self._safe_path(ref)
                if path is not None:
                    resolved.append(path.relative_to(self.root).as_posix())
                else:
                    unresolved.append(ref)
            source_paths[domain_id] = resolved
            unresolved_paths[domain_id] = unresolved

        inspected: dict[str, dict[str, Any]] = {}
        for domain_id in sorted(source_paths):
            if len(inspected) >= self.MAX_SOURCE_FILES:
                break
            for reference in source_paths[domain_id]:
                candidates = self._expand_reference(reference, deadline)
                selected = next(
                    (candidate for candidate in candidates
                     if candidate.relative_to(self.root).as_posix() not in inspected),
                    None,
                )
                if selected is None:
                    continue
                if monotonic() >= deadline:
                    raise TimeoutError("w02_source_scan_timeout")
                rel = selected.relative_to(self.root).as_posix()
                try:
                    if selected.stat().st_size > 131_072:
                        continue
                    raw = selected.read_bytes()
                    if len(raw) > 131_072:
                        continue
                    decoded = raw.decode("utf-8")
                except (OSError, UnicodeError):
                    continue
                inspected[rel] = {
                    "sha256": hashlib.sha256(raw).hexdigest(),
                    "size_bytes": len(raw),
                    "line_count": len(decoded.splitlines()),
                }
                break

        evidence: list[MediatorEvidence] = []
        for relative, meta in inspected.items():
            evidence.append(MediatorEvidence(
                reference=relative,
                evidence_type="source_content",
                status="observed",
                detail=f"UTF-8 source inspected; bytes={meta['size_bytes']}; "
                       f"lines={meta['line_count']}; sha256={meta['sha256']}",
            ))

        output_requirements = []
        counts = {"UNMAPPED": 0, "STRUCTURAL": 0, "SOURCE_INSPECTED": 0, "BLOCKED": 0}
        for requirement in requirements:
            domain_id = requirement["domain_id"]
            refs = source_paths.get(domain_id, [])
            inspected_refs = [
                path for path in inspected
                if any(path == ref or path.startswith(ref.rstrip("/") + "/") for ref in refs)
            ]
            domain_record = domains.get(domain_id, {})
            mapping_record = source_map.get(domain_id, {})
            source_description = domain_record.get("source_description", "")
            mapping_note = mapping_record.get("note", "")
            if inspected_refs:
                status = "SOURCE_INSPECTED"
            elif refs:
                status = "STRUCTURAL"
            elif mapping_record.get("paths"):
                status = "BLOCKED"
            elif mapping_note:
                status = "BLOCKED"
            elif source_description:
                status = "STRUCTURAL"
            else:
                status = "UNMAPPED"
            counts[status] += 1
            output_requirements.append({
                **requirement,
                "domain": domain_record.get("domain"),
                "matrix_source_description": source_description,
                "source_mapping_note": mapping_note,
                "source_references": mapping_record.get("paths", []),
                "resolved_source_paths": refs,
                "unresolved_source_paths": unresolved_paths.get(domain_id, []),
                "inspected_source_files": inspected_refs,
                "evidence_status": status,
                "verification_note": (
                    "Source content was read; behavior and acceptance criteria remain unverified."
                    if status == "SOURCE_INSPECTED" else
                    "An exact source path exists but was not inspected within the bounded file budget."
                    if status == "STRUCTURAL" else
                    "The curated source mapping could not be resolved in this checkout."
                    if status == "BLOCKED" else
                    "No source mapping was available in the W02 source map."
                ),
            })

        blockers = [
            "runtime_verification_not_performed",
            "owner_acceptance_pending",
        ]
        if len(inspected) >= self.MAX_SOURCE_FILES:
            blockers.append("source_file_budget_reached; remaining mappings are structural only")
        result = {
            "workflow": "W02",
            "audit_mode": "read_only_source_reconciliation",
            "requirements_total": len(output_requirements),
            "domains_in_matrix": len(domains),
            "domains_with_resolved_source_paths": sum(bool(paths) for paths in source_paths.values()),
            "source_map_version": 1,
            "source_map_unresolved_domains": [domain_id for domain_id, paths in source_paths.items() if not paths],
            "source_files_inspected": len(inspected),
            "evidence_status_counts": counts,
            "requirements": output_requirements,
            "source_files": [{"path": path, **meta} for path, meta in inspected.items()],
            "blockers": blockers,
            "status_policy": {
                "VERIFIED": "Never assigned by source inspection; requires reproducible runtime evidence.",
                "ACCEPTED": "Never assigned automatically; requires explicit owner review.",
                "IMPLEMENTED_UNVERIFIED": "Not inferred from file presence or broad source mapping.",
            },
        }
        return result, evidence
