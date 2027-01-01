from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService


class FeatureMatrixQueueSeeder:
    """Seed one durable task per incomplete module, preserving the acceptance text."""

    MODULE_HEADING = re.compile(r"^### (M\d{2})\s+—\s+(.+?)\s+\((\d+)%\)\s*$")
    CRITERION = re.compile(r"^- \[ \] \*\*(M\d{2}-\d{2} [^*]+)\*\*\s*(.*)$")
    MATRIX_NAME = "LUMIRA_FEATURE_MATRIX.md"

    def __init__(self, workspace: str | Path, backlog: DevelopmentBacklogService) -> None:
        self.workspace = Path(workspace).resolve()
        self.backlog = backlog

    def _modules(self) -> list[dict[str, Any]]:
        path = self.workspace / self.MATRIX_NAME
        if not path.is_file():
            raise FileNotFoundError(f"Acceptance matrix is missing: {self.MATRIX_NAME}")
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        modules: list[dict[str, Any]] = []
        current: dict[str, Any] | None = None

        for line in lines:
            heading = self.MODULE_HEADING.match(line.strip())
            if heading:
                if current is not None:
                    modules.append(current)
                current = {
                    "module_id": heading.group(1),
                    "name": heading.group(2).strip(),
                    "weight": int(heading.group(3)),
                    "criteria": [],
                }
                continue
            if current is None:
                continue
            criterion = self.CRITERION.match(line.strip())
            if criterion:
                current["criteria"].append(
                    f"{criterion.group(1).strip()}: {criterion.group(2).strip()}"
                )
        if current is not None:
            modules.append(current)
        return [item for item in modules if item["criteria"]]

    def seed(self) -> dict[str, Any]:
        modules = self._modules()
        if not modules:
            raise ValueError("No unchecked module acceptance criteria were found.")

        active = next(
            (
                program
                for program in self.backlog.list_programs()
                if isinstance(program.get("audit"), dict)
                and program["audit"].get("queue_kind") == "feature_matrix"
                and program.get("status") in {"planned", "in_progress", "blocked"}
            ),
            None,
        )
        tasks: list[dict[str, Any]] = []
        for module in modules:
            module_id = module["module_id"]
            objective = (
                f"Complete {module_id} — {module['name']} "
                "against every unchecked acceptance criterion in the 14-module matrix."
            )
            criteria = list(module["criteria"]) + [
                "Retain the existing module scope and evidence policy.",
                "Run only the approved validation commands inside a verified Windows Sandbox.",
                "Record exact test evidence; do not mark a criterion VERIFIED from source inspection alone.",
            ]
            tasks.append({
                "objective": objective,
                "category": "feature_matrix",
                "priority": min(100, 40 + module["weight"] * 4),
                "dependencies": [],
                "relevant_files": [self.MATRIX_NAME],
                "acceptance_criteria": criteria,
                "validation_commands": [["python", "-m", "pytest", "-q"]],
                "audit_evidence": {
                    "module_id": module_id,
                    "weight": module["weight"],
                    "unchecked_criteria": module["criteria"],
                    "source": self.MATRIX_NAME,
                },
            })

        if active is None:
            program = self.backlog.create_program(
                "Complete the remaining Lumira V1.0 14-module acceptance matrix",
                tasks,
                audit={
                    "source": self.MATRIX_NAME,
                    "queue_kind": "feature_matrix",
                    "module_count": len(modules),
                    "criteria_count": sum(len(item["criteria"]) for item in modules),
                    "evidence_policy": "Only real acceptance tests may mark work VERIFIED.",
                },
            )
            created = len(program["tasks"])
        else:
            before = len(active["tasks"])
            program = self.backlog.append_tasks(active["program_id"], tasks)
            created = max(0, len(program["tasks"]) - before)

        return {
            "program_id": program["program_id"],
            "task_count": len(program["tasks"]),
            "added_tasks": created,
            "module_count": len(modules),
            "criteria_count": sum(len(item["criteria"]) for item in modules),
            "modules": [
                {
                    "module_id": item["module_id"],
                    "name": item["name"],
                    "weight": item["weight"],
                    "criteria_count": len(item["criteria"]),
                }
                for item in modules
            ],
        }
