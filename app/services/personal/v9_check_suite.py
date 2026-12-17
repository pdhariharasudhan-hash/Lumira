"""Fixed local acceptance checks: only trusted functions and temporary fixtures."""
from datetime import UTC,datetime
from importlib.metadata import version,PackageNotFoundError
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from threading import Lock
from app.services.personal.v9_assurance_service import local_self_checks,backup_rehearsal
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.context_import_service import ContextImport
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.creator.v9_geometry_service import mesh
from app.services.data.data_backup_service import DataBackupService

_lock=Lock()

def smoke():
    result=local_self_checks()
    return [{"name":r["name"],"passed":r["status"]=="passed"} for r in result["checks"]]

def memory_roundtrip():
    with TemporaryDirectory(prefix="lumira_acceptance_") as directory:
        memory=PersonalMemory(Path(directory)/"memory.json")
        importer=ContextImport(memory)
        body={"project":"Fixture","source":"Local test","records":[{"kind":"study","title":"Angles","text":"Review triangles","historical":True}]}
        preview=importer.preview(**body)
        empty=memory.list()==[]
        saved=importer.apply(**body,preview_token=preview["preview_token"],selected=[0])
        reopened=PersonalMemory(Path(directory)/"memory.json")
        row=reopened.list(project_id="fixture")[0]
        scoped=row["id"]==saved["items"][0]["id"] and not row["recall"]
        duplicate=importer.preview(**body)["items"][0]["status"]=="duplicate"
        return [{"name":"Preview is nonpersistent","passed":empty},{"name":"Historical scope persists","passed":scoped},{"name":"Duplicate is detected","passed":duplicate}]

def study_roundtrip():
    with TemporaryDirectory(prefix="lumira_acceptance_") as directory:
        path=Path(directory)/"study.json"
        card=StudyReview(path).add("Math","2+2","4")
        result=StudyReview(path).attempt(card["id"],1,"4")
        rows=StudyReview(path).list()["cards"]
        return [{"name":"Correct answer recognized","passed":result["matched"] is True},{"name":"Attempt persisted","passed":len(rows)==1 and rows[0]["attempts"]==1 and rows[0]["revision"]==2}]

def geometry():
    return [{"name":shape,"passed":mesh(shape,3,4,6)["volume"]==expected} for shape,expected in (("cuboid",72),("pyramid",24),("triangular_prism",36))]

def backup_roundtrip():
    with TemporaryDirectory(prefix="lumira_acceptance_") as directory:
        root=Path(directory)
        data=root/"data"
        PersonalMemory(data/"personal_os_memories.json").add("study","Fixture","Review shapes",[],False)
        archive=root/"fixture.zip"
        DataBackupService(data).export_backup(archive)
        before=(data/"personal_os_memories.json").read_bytes()
        report=backup_rehearsal(archive.read_bytes())
        return [{"name":"Manifest and known schema verified","passed":report["schema_checked"]==1},{"name":"Source unchanged","passed":before==(data/"personal_os_memories.json").read_bytes()}]

def dependencies():
    pinned={"fastapi":"0.115.12","httpx":"0.28.1","httpcore":"1.0.9","pydantic":"2.11.3","uvicorn":"0.34.0"}
    results=[]
    for name,expected in pinned.items():
        try:actual=version(name)
        except PackageNotFoundError:actual=None
        results.append({"name":name,"passed":actual==expected,"expected":expected,"actual":actual})
    return results

CHECKS={
    "smoke":("Core smoke checks","unit",smoke),
    "geometry":("Geometry regression","unit",geometry),
    "memory":("Memory import and persistence","integration",memory_roundtrip),
    "study":("Study review persistence","integration",study_roundtrip),
    "backup":("Temporary backup recovery","integration",backup_roundtrip),
    "dependencies":("Pinned core dependency versions","dependency",dependencies),
}

def catalog():
    return {"success":True,"checks":[{"id":k,"title":v[0],"kind":v[1]} for k,v in CHECKS.items()],
            "scope":"Fixed built-in unit, integration and dependency checks; not a full repository test runner. No commands or user-supplied code."}

def run_check(identifier):
    if identifier not in CHECKS:raise KeyError("Unknown fixed check")
    from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService
    AutonomyPermissionService().require_local_level(3)
    if not _lock.acquire(False):raise ValueError("A local check is already running")
    start=monotonic()
    title,kind,fn=CHECKS[identifier]
    try:
        try:
            cases=fn()
            passed=bool(cases) and all(r["passed"] is True for r in cases)
            error=None
        except Exception as exc:
            cases=[];passed=False;error=type(exc).__name__
        return {"success":True,"id":identifier,"title":title,"kind":kind,"status":"passed" if passed else "failed","cases":cases,"error":error,"duration_ms":round((monotonic()-start)*1000,2),"finished_at":datetime.now(UTC).isoformat()}
    finally:_lock.release()
