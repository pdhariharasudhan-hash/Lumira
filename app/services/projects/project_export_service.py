"""Explicit read-only export of a bounded generated-project text snapshot."""
from io import BytesIO
from pathlib import Path
import zipfile

from app.services.projects.project_paths import resolve_project_path
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.sessions.session_manager_service import redact_sensitive_text


class ProjectExportService:
    ALLOWED_EXTENSIONS = {".py", ".js", ".ts", ".tsx", ".jsx", ".html", ".css", ".md", ".txt", ".json", ".csv", ".sql", ".yaml", ".yml"}
    MAX_FILES = 100
    MAX_FILE_BYTES = 2_000_000
    MAX_TOTAL_BYTES = 5_000_000

    @classmethod
    def public_name(cls, name):
        if not isinstance(name, str) or name.startswith(".") or Path(name).suffix.lower() not in cls.ALLOWED_EXTENSIONS:
            return False
        lowered = name.casefold()
        return not any(term in lowered for term in ("credential", "secret", "password", "token", "signing_key", "api_key"))

    def export(self, project, version):
        folder = resolve_project_path(project, version)
        if folder is None or not folder.is_dir():
            raise FileNotFoundError("Project version not found")
        selected = []
        total = 0
        for candidate in sorted(folder.iterdir(), key=lambda path: path.name.casefold()):
            if not self.public_name(candidate.name):
                continue
            safe = resolve_project_path(project, version, candidate.name)
            if safe is None or not safe.is_file():
                continue
            if len(selected) >= self.MAX_FILES:
                raise ValueError("Project exceeds export file count limit")
            with safe.open("rb") as handle:
                content = handle.read(self.MAX_FILE_BYTES + 1)
            if len(content) > self.MAX_FILE_BYTES:
                raise ValueError("Project exceeds per-file export limit")
            try:
                decoded = content.decode("utf-8")
            except UnicodeError:
                continue
            # Exclude files that contain recognized secret assignments, rather
            # than silently exporting modified code or known credentials.
            if redact_sensitive_text(decoded) != decoded:
                continue
            total += len(content)
            if total > self.MAX_TOTAL_BYTES:
                raise ValueError("Project exceeds export size limit")
            selected.append((candidate.name, content))
        if not selected:
            raise ValueError("No eligible project text files to export")
        output = BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in selected:
                archive.writestr(name, content)
        record = ArtifactManagerService().create_binary_artifact("generated_files", output.getvalue(), "generated_project_text_snapshot", "zip")
        return {"success": True, "project": project, "version": version,
                "files": [name for name, _ in selected], "file_count": len(selected),
                "source_modified": False, "scope": "eligible_top_level_generated_text_files_only",
                "artifact": record}
