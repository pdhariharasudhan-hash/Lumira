from fastapi import APIRouter
from pathlib import Path
from app.services.projects.project_paths import resolve_project_path

router = APIRouter()


@router.get(
    "/projects/{project}/{version}/files"
)
def get_project_files(
    project: str,
    version: str
):

    folder = resolve_project_path(project, version)

    if folder is None or not folder.is_dir():

        return {

            "success":
            False,

            "message":
            "Project version not found"
        }


    files = []


    for file in folder.iterdir():

        if file.is_file() and folder.resolve() in file.resolve().parents:

            files.append(

                file.name
            )


    return {

        "success":
        True,

        "project":
        project,

        "version":
        version,

        "files":
        files
    }


@router.post("/projects/{project}/{version}/export-text")
def export_project_text(project: str, version: str):
    from fastapi import HTTPException
    from app.services.projects.project_export_service import ProjectExportService
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    from app.routes.artifacts import _public_artifact
    from app.services.brain.brain_authority import run_through_main_brain
    authority = run_through_main_brain("Create a local copy of selected generated project text files", metadata={"operation": "project.export_text"})
    if authority.get("authorized") is not True:
        raise HTTPException(409, "Project export not authorized")
    try:
        result = ProjectExportService().export(project, version)
        result["artifact"] = _public_artifact(result["artifact"])
        return result
    except FileNotFoundError as exc:
        raise HTTPException(404, "Project version not found") from exc
    except (PersistenceIntegrityError, OSError) as exc:
        raise HTTPException(503, "Project export unavailable") from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
