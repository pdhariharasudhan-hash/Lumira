"""Bounded local operations; no arbitrary code execution or OS-wide process control."""
from __future__ import annotations

import ast
import os
from pathlib import Path
from statistics import median
from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError


class LocalResourceControl:
    def __init__(self, path="memory/local_resource_control.json"):
        self.store = AtomicJsonStore(Path(path))

    @staticmethod
    def validate(data):
        if not isinstance(data, dict) or set(data) != {"paused"} or type(data["paused"]) is not bool:
            raise PersistenceIntegrityError("Invalid local resource control")
        return data

    def paused(self):
        return self.validate(self.store.read({"paused": False}))["paused"]

    def set_paused(self, paused):
        if type(paused) is not bool:
            raise ValueError("Invalid pause value")
        def update(data):
            self.validate(data)
            data["paused"] = paused
            return {"success": True, "paused": paused}
        return self.store.update(update, {"paused": False})

    def status(self):
        from app.services.resources.local_inference_gate import LocalInferenceGate
        from app.services.resources.resource_budget_service import ResourceBudgetService
        resources = ResourceBudgetService().snapshot()
        return {"success": True, "pid": os.getpid(), "memory": resources["memory"],
                "resource_pressure": resources["resource_pressure"], "paused": self.paused(),
                "inference": LocalInferenceGate.status(),
                "scope": "Lumira backend and new local inference only; running requests are not terminated"}


def inspect_python(source):
    if not isinstance(source, str) or not source.strip() or len(source) > 24000:
        raise ValueError("Provide 1 to 24000 characters of Python")
    try:
        tree = ast.parse(source)
        # Compilation checks semantic syntax (e.g. return outside function), never executes.
        compile(tree, "<review>", "exec")
    except SyntaxError as exc:
        return {"success": True, "valid": False, "executed": False, "diagnostics": [
            {"line": exc.lineno, "column": exc.offset, "kind": "syntax", "message": "Python syntax or compilation error; inspect this line."}]}
    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append({"line": node.lineno, "kind": "debugging", "message": "A bare except may hide unexpected errors. Consider specific exception types."})
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "list" and len(node.args) == 1 and isinstance(node.args[0], ast.List) and not node.keywords:
            findings.append({"line": node.lineno, "kind": "optimization", "message": "If list is the built-in, copying a fresh list literal is redundant. Consider using the literal directly."})
        if isinstance(node, ast.Assert):
            findings.append({"line": node.lineno, "kind": "debugging", "message": "Assertions can be disabled in optimized Python; do not use them as required input validation."})
    return {"success": True, "valid": True, "executed": False, "diagnostics": sorted(findings, key=lambda x:x["line"])[:100],
            "scope": "Static syntax and heuristic review, not runtime debugging or benchmark evidence"}


def optimize_independent_tasks(tasks):
    from app.agents.agent_outcome_review_service import AgentOutcomeReviewService
    service = AgentOutcomeReviewService()
    if not isinstance(tasks, list) or not 1 <= len(tasks) <= 3:
        raise ValueError("Select one to three independent tasks")
    seen = set()
    for item in tasks:
        if not isinstance(item, dict) or set(item) != {"agent", "task"} or item["agent"] not in service.AGENTS or not isinstance(item["task"], str) or not item["task"].strip() or len(item["task"]) > 10000:
            raise ValueError("Invalid task")
        key = (item["agent"], item["task"].strip())
        if key in seen:
            raise ValueError("Duplicate task")
        seen.add(key)
    rows = service._validate(service.store.read(service._default()))
    estimates = {}
    for agent in service.AGENTS:
        samples = [r for r in rows if r["agent"] == agent][-20:]
        times = [r["duration_ms"] for r in samples if r["assessment"] == "accepted" and r["duration_ms"] is not None]
        if len(samples) >= 3 and len(times) >= 3 and all(r["assessment"] == "accepted" for r in samples):
            estimates[agent] = round(median(times), 2)
    # Shortest estimated duration first minimizes mean completion time on one
    # worker for independent jobs. Preserve order if evidence is incomplete.
    ready = all(t["agent"] in estimates for t in tasks)
    indices = sorted(range(len(tasks)), key=lambda i: estimates[tasks[i]["agent"]]) if ready else list(range(len(tasks)))
    def total_wait(order):
        elapsed = total = 0
        for i in order:
            elapsed += estimates[tasks[i]["agent"]]
            total += elapsed
        return round(total / len(order), 2)
    return {"success": True, "order": indices, "estimated_duration_ms": estimates,
            "baseline_mean_completion_ms": total_wait(list(range(len(tasks)))) if ready else None,
            "proposed_mean_completion_ms": total_wait(indices) if ready else None,
            "basis": "recent accepted dispatcher durations; estimates not guarantees",
            "state": "preview" if ready else "insufficient_evidence", "executed": False, "policy_changed": False}
