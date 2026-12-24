from pathlib import Path
from typing import Dict, List, Optional

from app.services.persistence.atomic_json_store import AtomicJsonStore
from app.services.projects.project_paths import is_link, resolve_project_path


class ProjectDiscoveryService:
    """Discover saved projects using bounded reads and validated version paths."""

    MAX_METADATA_BYTES = 100_000

    def __init__(self):
        self.generated_path = Path("generated")

    def get_projects(self) -> List[Dict]:
        if is_link(self.generated_path) or not self.generated_path.is_dir():
            return []
        projects = []
        for project_folder in sorted(self.generated_path.iterdir(), key=lambda path: path.name):
            safe_project = resolve_project_path(project_folder.name, root=self.generated_path)
            if safe_project is None or not safe_project.is_dir():
                continue
            versions = self.get_versions(project_folder.name)
            projects.append({
                "project": project_folder.name,
                "versions": len(versions),
                "latest": versions[-1] if versions else None,
            })
        return projects

    def get_project(self, project_name: str) -> Optional[Dict]:
        path = resolve_project_path(project_name, root=self.generated_path)
        if path is None or not path.is_dir():
            return None
        versions = self.get_versions(project_name)
        return {
            "project": project_name,
            "versions": len(versions),
            "latest": versions[-1] if versions else None,
        }

    def _read_version_metadata(self, project_name: str, version: str) -> Optional[Dict]:
        path = resolve_project_path(project_name, version, "metadata.json", root=self.generated_path)
        if path is None:
            return None
        try:
            if not path.is_file() or path.stat().st_size > self.MAX_METADATA_BYTES:
                return None
            with path.open("rb") as stream:
                raw = stream.read(self.MAX_METADATA_BYTES + 1)
            if len(raw) > self.MAX_METADATA_BYTES:
                return None
            metadata = AtomicJsonStore._decode(raw.decode("utf-8"))
            if not isinstance(metadata, dict):
                return None
            # Legacy records without a version use their actual directory name.
            # A conflicting stored version must not redirect discovery elsewhere.
            if "version" in metadata and metadata["version"] != version:
                return None
            return {**metadata, "version": version}
        except (OSError, ValueError, RecursionError):
            return None

    def get_versions(self, project_name: str) -> List[Dict]:
        project_folder = resolve_project_path(project_name, root=self.generated_path)
        if project_folder is None or not project_folder.is_dir():
            return []
        version_folders = []
        for folder in project_folder.iterdir():
            safe_version = resolve_project_path(project_name, folder.name, root=self.generated_path)
            if safe_version is not None and safe_version.is_dir():
                version_folders.append(folder.name)
        version_folders.sort(key=lambda name: int(name[1:]))
        versions = []
        for version in version_folders:
            metadata = self._read_version_metadata(project_name, version)
            if metadata is not None:
                versions.append(metadata)
        return versions

    def project_summary(self, project_name: str) -> Dict:
        project = self.get_project(project_name)
        if project is None:
            raise KeyError("project not found")
        latest = project.get("latest") or {}
        return {
            "project": project_name,
            "versions": project.get("versions", 0),
            "status": latest.get("status", "unknown"),
            "latest_version": latest.get("version"),
            "created": latest.get("created"),
        }

    def get_metadata(self, project_name: str):
        project = self.get_project(project_name)
        return project.get("latest") if project else None
