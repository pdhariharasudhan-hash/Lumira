from typing import Dict
from pathlib import Path
import re
import json
import os
import shutil
import uuid
from datetime import datetime
from threading import RLock

from app.services.project_context.project_context_service import (
    ProjectContextService
)

from app.services.project_context.project_history_service import (
    ProjectHistoryService
)
from app.services.sessions.session_manager_service import redact_sensitive_value
from app.services.projects.project_paths import PROJECT_VERSION_PATTERN, resolve_project_path, valid_project_filename, valid_project_name, is_link
from app.services.persistence.atomic_json_store import AtomicJsonStore


class ProjectWriter:
    _save_lock = RLock()

    def save(self, project_name: str, files: Dict[str, str], metadata: Dict):
        # Version allocation, publication and registry update are serialized
        # within this process. This is not a cross-process transaction.
        with self._save_lock:
            return self._save_locked(project_name, files, metadata)

    def _save_locked(
        self,
        project_name: str,
        files: Dict[str, str],
        metadata: Dict
    ):

        project_name = str(project_name).strip()
        if not project_name or "/" in project_name or "\\" in project_name or project_name in {".", ".."}:
            raise ValueError("project_name must be a single safe path component")

        project_name = re.sub(r"[^A-Za-z0-9_-]+", "_", project_name).strip("_-")
        if not valid_project_name(project_name):
            raise ValueError("project_name must be a supported safe path component")

        if not isinstance(files, dict) or not files:
            raise ValueError("files must be a non-empty mapping")
        if len(files) > 100:
            raise ValueError("generated projects may contain at most 100 files")
        total_bytes = 0
        seen_names = {"metadata.json"}
        for filename, content in files.items():
            if not valid_project_filename(filename):
                raise ValueError("generated filenames must be safe path components")
            canonical_name = filename.casefold()
            if canonical_name in seen_names:
                raise ValueError("generated filenames must be unique and may not replace project metadata")
            seen_names.add(canonical_name)
            if not isinstance(content, str):
                raise ValueError("generated file contents must be text")
            file_bytes = len(content.encode("utf-8"))
            total_bytes += file_bytes
            if file_bytes > 2_000_000 or total_bytes > 10_000_000:
                raise ValueError("generated project exceeds the 10000000-byte write limit")

        base_folder = resolve_project_path(project_name)
        if base_folder is None:
            raise ValueError("project path escapes or redirects the generated directory")
        base_folder.mkdir(parents=True, exist_ok=True)

        version = max((int(path.name[1:]) for path in base_folder.iterdir()
                       if PROJECT_VERSION_PATTERN.fullmatch(path.name)), default=0) + 1
        if not PROJECT_VERSION_PATTERN.fullmatch(f"v{version}"):
            raise ValueError("Project version limit reached")

        project_version = f"v{version}"
        folder = base_folder / project_version
        staging_folder = base_folder / f".{project_version}.{uuid.uuid4().hex}.tmp"

        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("project metadata must be an object")
        project_metadata = dict(metadata or {})
        project_metadata.update({
            "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "version": project_version,
            "status": "generated",
        })
        project_metadata = redact_sensitive_value(project_metadata)
        try:
            metadata_bytes = json.dumps(project_metadata, ensure_ascii=False, indent=4, allow_nan=False).encode("utf-8")
            AtomicJsonStore._decode(metadata_bytes.decode("utf-8"))
        except (TypeError, ValueError, RecursionError) as exc:
            raise ValueError("project metadata must contain finite JSON data") from exc
        if len(metadata_bytes) > 100_000:
            raise ValueError("project metadata exceeds the 100000-byte write limit")

        # Detect existing persistence corruption before publishing new files.
        registry = ProjectContextService()
        history = ProjectHistoryService()
        registry._read()
        history._read()
        staging_folder.mkdir(parents=False, exist_ok=False)
        try:
            for filename, content in files.items():
                (staging_folder / filename).write_bytes(content.encode("utf-8"))
            (staging_folder / "metadata.json").write_bytes(metadata_bytes)
            if folder.exists() or is_link(folder):
                raise FileExistsError(f"Project version already exists: {folder}")
            os.replace(staging_folder, folder)
        except Exception:
            shutil.rmtree(staging_folder, ignore_errors=True)
            raise

        registry.record_saved_version(project_name, project_version,
                                      goal=project_metadata.get("goal", project_metadata.get("idea", "")))

        history_event = "project_continued" if isinstance(project_metadata.get("continued_from"), str) else "version_created"
        history_details = {"version": project_version}
        if history_event == "project_continued":
            history_details.update({
                "previous_version": project_metadata.get("continued_from"),
                "instruction": project_metadata.get("continuation_instruction", ""),
                "summary": project_metadata.get("continuation_summary", ""),
                "changed_files": project_metadata.get("changed_files", []),
            })
        history.log_event(
            project_name,
            history_event,
            history_details,
        )

        return str(
            folder
        )
