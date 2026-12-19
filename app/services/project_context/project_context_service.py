from pathlib import Path
from datetime import datetime

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError
from app.services.project_context.project_history_service import ProjectHistoryService
from app.services.projects.project_paths import PROJECT_VERSION_PATTERN, valid_project_name


class ProjectContextService:
    """Durable project metadata with atomic in-process updates."""

    def __init__(self):
        self.registry_file = Path("memory/project_registry.json")
        if not self.registry_file.exists():
            self._store().update(self._validate, {})

    def _store(self):
        return AtomicJsonStore(self.registry_file)

    @staticmethod
    def _validate(data):
        if not isinstance(data, dict) or any(
            not isinstance(name, str) or not name.strip() or not isinstance(record, dict)
            for name, record in data.items()
        ):
            raise PersistenceIntegrityError("Project registry must map names to records")
        return data

    def _read(self):
        return self._validate(self._store().read({}))

    def _write(self, data):
        self._store().write(self._validate(data))

    def create_project(self, project_name: str, goal: str, workspace: str = "default"):
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def create(data):
            self._validate(data)
            if project_name in data:
                return {"success": False, "message": "project exists"}
            data[project_name] = {
                "goal": goal,
                "workspace": workspace,
                "path": f"generated/{project_name}",
                "latest_version": "v1",
                "created": timestamp,
                "updated": timestamp,
                "status": "active",
                "features": [],
            }
            self._validate(data)
            return {"success": True, "project": project_name}

        result = self._store().update(create, {})
        if result["success"]:
            ProjectHistoryService().log_event(project_name, "project_created", {"goal": goal})
        return result

    def record_saved_version(self, project_name: str, version: str, *, goal: str = ""):
        """Register a saved project, or advance its version without losing context."""
        if not valid_project_name(project_name) or not isinstance(version, str) or not PROJECT_VERSION_PATTERN.fullmatch(version):
            raise ValueError("Invalid saved project or version")
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def record(data):
            self._validate(data)
            created = project_name not in data
            project = data.setdefault(project_name, {
                "goal": goal if isinstance(goal, str) else "",
                "workspace": "default",
                "path": f"generated/{project_name}",
                "created": timestamp,
                "status": "active",
                "features": [],
            })
            previous = project.get("latest_version")
            if not isinstance(previous, str) or not PROJECT_VERSION_PATTERN.fullmatch(previous) or int(version[1:]) >= int(previous[1:]):
                project["latest_version"] = version
            project["updated"] = timestamp
            return {"success": True, "created": created, "latest_version": project["latest_version"]}

        return self._store().update(record, {})

    def get_project(self, project_name: str):
        data = self._read()
        if project_name not in data:
            return {"success": False, "message": "project not found"}
        return {"success": True, "project": data[project_name]}

    def update_project(self, project_name: str, updates: dict):
        if not isinstance(updates, dict):
            raise ValueError("Project updates must be an object")
        changes = dict(updates)
        changes["updated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        def update(data):
            self._validate(data)
            if project_name not in data:
                return {"success": False, "message": "project not found"}
            data[project_name].update(changes)
            return {"success": True}

        return self._store().update(update, {})

    def delete_project(self, project_name: str):
        def remove(data):
            self._validate(data)
            if project_name not in data:
                return {"success": False, "message": "project not found"}
            del data[project_name]
            return {"success": True}

        return self._store().update(remove, {})

    def list_projects(self):
        data = self._read()
        return {"success": True, "count": len(data), "projects": list(data)}
