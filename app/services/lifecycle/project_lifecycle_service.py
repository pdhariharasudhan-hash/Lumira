from pathlib import Path
import json

from app.services.projects.project_discovery_service import (
    ProjectDiscoveryService
)

from app.services.workspace.workspace_service import (
    WorkspaceService
)

from app.services.projects.project_paths import resolve_project_path, is_link
from app.services.persistence.atomic_json_store import AtomicJsonStore


class ProjectLifecycleService:

    def __init__(
        self
    ):

        self.discovery = (
            ProjectDiscoveryService()
        )

        self.workspace = (
            WorkspaceService()
        )

    def list_projects(
        self
    ):

        return {

            "success":
            True,

            "projects":
            self.discovery.get_projects()
        }

    def get_project(
        self,
        project_name: str
    ):

        project = (
            self.discovery.get_project(
                project_name
            )
        )

        if not project:

            return {

                "success":
                False,

                "message":
                "project not found"
            }

        return {

            "success":
            True,

            "project":
            project
        }

    def get_versions(
        self,
        project_name: str
    ):

        return {

            "success":
            True,

            "versions":
            self.discovery.get_versions(
                project_name
            )
        }

    def get_workspace_projects(
        self
    ):

        return (
            self.workspace
            .list_projects()
        )

    def get_project_version(
        self,
        project_name: str,
        version: str
    ):

        project_folder = resolve_project_path(project_name, version)

        if project_folder is None or not project_folder.is_dir():

            return {

                "success":
                False,

                "message":
                "project not found"
            }

        result = {}
        total_bytes = 0
        files = {}
        seen_names = {"metadata.json"}
        try:
            metadata_file = project_folder / "metadata.json"
            if is_link(metadata_file):
                return {"success": False, "message": "Project metadata is outside the version directory"}
            if metadata_file.exists():
                if not metadata_file.is_file() or metadata_file.stat().st_size > 100_000:
                    return {"success": False, "message": "Project metadata exceeds the read limit or is invalid"}
                with metadata_file.open("rb") as stream:
                    raw = stream.read(100_001)
                if len(raw) > 100_000:
                    return {"success": False, "message": "Project metadata exceeds the read limit"}
                metadata = AtomicJsonStore._decode(raw.decode("utf-8"))
                if not isinstance(metadata, dict) or metadata.get("version", version) != version:
                    return {"success": False, "message": "Project metadata is invalid or identifies a different version"}
                result["metadata"] = {**metadata, "version": version}

            for file in sorted(project_folder.iterdir(), key=lambda path: path.name):
                if file.name == "metadata.json":
                    continue
                if not file.is_file() or is_link(file):
                    continue
                resolved = resolve_project_path(project_name, version, file.name)
                if resolved is None or resolved.parent != project_folder:
                    continue
                # Do not load runtime credentials into project context or previews.
                lower_name = file.name.casefold()
                if lower_name in {".env", "secrets.json", "credentials.json"} or lower_name.startswith(".env.") and lower_name != ".env.example":
                    continue
                if lower_name in seen_names:
                    return {"success": False, "message": "Project contains ambiguous file names"}
                seen_names.add(lower_name)
                budget = min(2_000_000, 10_000_000 - total_bytes)
                if len(files) >= 100 or file.stat().st_size > budget:
                    return {"success": False, "message": "Project version exceeds the read limit"}
                with resolved.open("rb") as stream:
                    raw = stream.read(budget + 1)
                if len(raw) > budget:
                    return {"success": False, "message": "Project version exceeds the read limit"}
                files[file.name] = raw.decode("utf-8")
                total_bytes += len(raw)
        except (OSError, ValueError, RecursionError):
            return {"success": False, "message": "Project version contains unreadable or invalid data"}

        result["files"] = files

        return {

            "success":
            True,

            "project":
            project_name,

            "version":
            version,

            "data":
            result
        }

    def continue_latest_project(
        self,
        project_name: str,
        instruction: str,
    ):
        project = self.discovery.get_project(project_name)
        if not isinstance(project, dict):
            return {
                "success": False,
                "status": "reject",
                "code": "project_not_found",
                "error": "Project not found.",
            }
        latest = project.get("latest")
        version = latest.get("version") if isinstance(latest, dict) else None
        if not isinstance(version, str):
            return {
                "success": False,
                "status": "reject",
                "code": "latest_project_version_missing",
                "error": "The project has no valid saved version to continue.",
            }
        return self.continue_project_version(project_name, version, instruction)

    def continue_project_version(
        self,
        project_name: str,
        version: str,
        instruction: str,
    ):
        existing = self.get_project_version(project_name, version)
        if not existing.get("success"):
            return {
                "success": False,
                "status": "reject",
                "code": "project_version_not_found",
                "error": existing.get("message", "Project version not found."),
            }

        data = existing.get("data")
        if not isinstance(data, dict):
            return {
                "success": False,
                "status": "reject",
                "code": "project_version_invalid",
                "error": "Project version data is invalid.",
            }

        from app.services.projects.project_continuation_service import ProjectContinuationService

        return ProjectContinuationService().continue_version(
            project_name=project_name,
            version=version,
            metadata=data.get("metadata"),
            files=data.get("files"),
            instruction=instruction,
        )

    def continue_project(self, metadata: dict, instruction: str, files: dict | None = None):
        if not isinstance(metadata, dict) or not isinstance(files, dict):
            return {
                "success": False,
                "status": "reject",
                "code": "source_files_required",
                "error": "Project continuation requires the saved source files, not metadata alone.",
            }
        project_name = metadata.get("project")
        version = metadata.get("version")
        if not isinstance(project_name, str) or not isinstance(version, str):
            return {
                "success": False,
                "status": "reject",
                "code": "project_version_required",
                "error": "Project metadata must identify its project and saved version.",
            }
        from app.services.projects.project_continuation_service import ProjectContinuationService
        return ProjectContinuationService().continue_version(
            project_name=project_name,
            version=version,
            metadata=metadata,
            files=files,
            instruction=instruction,
        )