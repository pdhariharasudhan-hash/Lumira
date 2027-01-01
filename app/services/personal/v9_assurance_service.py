"""Bounded local assurance and productivity review, with no arbitrary execution."""
from datetime import UTC,datetime,timedelta,timezone
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import zipfile
from app.services.data.data_backup_service import DataBackupService,BackupIntegrityError
from app.services.personal.personal_os_service import DailyAssistant
from app.services.tasks.personal_todo_service import PersonalTodoService
from app.services.personal.v9_learning_privacy_service import StudyReview
from app.services.personal.project_workshop_service import compare_approaches
from app.services.personal.grid_puzzle_service import solve_board
from app.services.desktop.revision_app_builder import RevisionAppBuilder
from app.services.persistence.atomic_json_store import AtomicJsonStore

class DrillBackup(DataBackupService):
    MAX_FILES=200
    MAX_ARCHIVE_BYTES=5*1024*1024
    MAX_FILE_BYTES=2*1024*1024
    MAX_TOTAL_BYTES=20*1024*1024

def backup_rehearsal(content):
    if not isinstance(content,bytes) or not 1<=len(content)<=DrillBackup.MAX_ARCHIVE_BYTES:
        raise ValueError("Select a backup ZIP up to 5 MB")
    try:
        with TemporaryDirectory(prefix="lumira_backup_drill_") as directory:
            root=Path(directory)
            archive=root/"selected.zip"
            archive.write_bytes(content)
            target=root/"rehearsal"
            report=DrillBackup(target).restore_backup(archive)
            files=[p for p in target.rglob("*") if p.is_file()]
            if len(files)!=report["file_count"]:raise BackupIntegrityError("Rehearsal file count mismatch")
            from app.services.personal.v9_health_service import SCHEMAS
            parsed=0;schema_checked=0;unknown_schema=0
            for path in files:
                if path.suffix.lower()==".json":
                    decoded=AtomicJsonStore._decode(path.read_text(encoding="utf-8"))
                    validator=SCHEMAS.get(path.relative_to(target).as_posix())
                    if validator:
                        validator(decoded)
                        schema_checked+=1
                    else:unknown_schema+=1
                    parsed+=1
                else:
                    unknown_schema+=1
                    for line in path.read_text(encoding="utf-8").splitlines():
                        if line.strip():AtomicJsonStore._decode(line)
                    parsed+=1
            result={"success":True,"file_count":len(files),"json_documents_checked":parsed,"total_bytes":report["total_bytes"],
                    "schema_checked":schema_checked,"unknown_schema_count":unknown_schema,
                    "archive_sha256":hashlib.sha256(content).hexdigest(),"live_data_modified":False,
                    "scope":"Restored in a temporary directory and parsed JSON/JSONL. Known top-level local schemas checked; other schemas not checked. No live restore or authenticity guarantee."}
        return result
    except (zipfile.BadZipFile,BackupIntegrityError,UnicodeError,ValueError,RecursionError) as exc:
        raise ValueError("Backup rehearsal failed integrity or JSON validation") from exc

def weekly_review(offset_minutes=330,now=None):
    if type(offset_minutes) is not int or not -840<=offset_minutes<=840:raise ValueError("Invalid timezone offset")
    tz=timezone(timedelta(minutes=offset_minutes))
    stamp=(now or datetime.now(UTC)).astimezone(tz)
    start=stamp.replace(hour=0,minute=0,second=0,microsecond=0)
    end=start+timedelta(days=7)
    tasks=PersonalTodoService().list()
    status=Counter(t["status"] for t in tasks)
    due=[];overdue=[]
    for task in tasks:
        if task["status"]=="completed" or not task.get("due_at"):continue
        value=task["due_at"]
        deadline=DailyAssistant.deadline(value,tz)
        local_day=datetime.fromisoformat(value).date() if len(value)==10 else deadline.date()
        row={"id":task["task_id"],"title":task["title"],"due_at":value,"status":task["status"]}
        if deadline<=stamp:overdue.append(row)
        elif start.date()<=local_day<end.date():due.append(row)
    due.sort(key=lambda t:t["due_at"])
    study=StudyReview().list()["subjects"]
    suggestions=[]
    if overdue:suggestions.append("Review overdue tasks and choose a realistic next step or reschedule.")
    if status.get("blocked"):suggestions.append("Review one blocked task and identify the missing dependency.")
    if any(s["due"] for s in study):suggestions.append("Choose a short review session for a due study card.")
    if not suggestions:suggestions.append("Choose a manageable priority and leave time for breaks.")
    from app.services.sessions.session_manager_service import redact_sensitive_value
    return redact_sensitive_value({"success":True,"start":start.date().isoformat(),"end_exclusive":end.date().isoformat(),"current_status_counts":dict(status),
        "due_next_seven_days":due[:100],"overdue":overdue[:100],"due_count":len(due),"overdue_count":len(overdue),
        "study_all_time":study,"suggestions":suggestions,"scope":"Current saved task status and deadlines; study totals are all-time, not weekly activity or productivity scores."})

def local_self_checks():
    """Fixed built-in test cases, not arbitrary test commands or a full test suite."""
    def grid():
        r=solve_board(["A#..","...a","...."])
        return r["state"]=="solved" and r["moves"]==4 and r["frames"][-1]["A"]==[1,3]
    def planning():
        r=compare_approaches("Review notes","study","quality",True,["notes"])
        return len(r["approaches"])==6 and r["recommendation"]=="highest_quality"
    def revision():
        builder=RevisionAppBuilder()
        cards=[{"subject":"Math","question":"2+2?","answer":"4"}]
        markup=builder.render("Study",cards,True)
        return all(builder.verify(markup,"Study",cards,True).values())
    def persistence():
        with TemporaryDirectory(prefix="lumira_check_") as directory:
            store=AtomicJsonStore(Path(directory)/"fixture.json")
            store.write({"version":1})
            store.update(lambda row:row.update(version=2))
            return store.read()=={"version":2}
    tests=[]
    for name,fn in (("grid_path",grid),("planning_priority",planning),("revision_markup",revision),("temporary_atomic_storage",persistence)):
        try:
            passed=fn() is True
            tests.append({"name":name,"status":"passed" if passed else "failed"})
        except Exception as exc:
            tests.append({"name":name,"status":"failed","error_type":type(exc).__name__})
    return {"success":all(t["status"]=="passed" for t in tests),"checks":tests,
            "scope":"Four fixed local smoke checks only; no shell, repository changes, network, or claim of full application acceptance."}
