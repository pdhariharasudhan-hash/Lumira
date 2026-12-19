"""Explicit production wiring for project execution inside Windows Sandbox.

The default is disabled. Opting in selects a real sandbox provider, but the
service still verifies its current availability for every execution.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

from app.services.workspace.project_terminal_service import ProjectTerminalService


def create_project_terminal_service(
    root: str | Path = "memory/project_terminal_runs.json",
) -> ProjectTerminalService:
    """Opt-in only on Windows; never fall back to host-process execution."""
    if (
        sys.platform == "win32"
        and os.environ.get("LUMIRA_WINDOWS_SANDBOX_TERMINAL_ENABLED") == "1"
    ):
        from app.services.workspace.windows_sandbox_provider import WindowsSandboxProvider

        return ProjectTerminalService(
            root,
            sandbox=WindowsSandboxProvider(),
            execution_opt_in=True,
        )
    return ProjectTerminalService(root)
