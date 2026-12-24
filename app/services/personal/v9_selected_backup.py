"""Export explicitly selected, recognized local stores as a rehearsed backup.
No credentials, arbitrary paths, live restoration or external transmission.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from app.services.persistence.atomic_json_store import AtomicJsonStore
from app.services.personal.v9_health_service import SCHEMAS
from app.services.personal.v9_assurance_service import DrillBackup,backup_rehearsal

def selection(names):
    if not isinstance(names,list) or not names or len(names)>len(SCHEMAS) or any(not isinstance(n,str) or n not in SCHEMAS for n in names) or len(set(names))!=len(names):
        raise ValueError("Select distinct recognized local stores")
    return sorted(names)

def catalog():
    from app.services.personal.v9_health_service import store_health
    return {"success":True,"items":store_health(),"scope":"Only recognized local JSON stores. No credentials, unknown stores or project artifacts are included."}

def export_selected(names):
    names=selection(names)
    with TemporaryDirectory(prefix="lumira_selected_backup_") as directory:
        root=Path(directory)
        snapshot=root/"snapshot";snapshot.mkdir()
        total=0
        # This lock serializes writes using the in-process atomic store.
        with AtomicJsonStore._lock:
            for name in names:
                source=Path("memory")/name
                if source.is_symlink() or not source.is_file():
                    raise ValueError("Selected store is missing or not a regular file")
                with source.open("rb") as f:content=f.read(DrillBackup.MAX_FILE_BYTES+1)
                total+=len(content)
                if len(content)>DrillBackup.MAX_FILE_BYTES or total>DrillBackup.MAX_TOTAL_BYTES:
                    raise ValueError("Selected stores exceed backup limits")
                try:SCHEMAS[name](AtomicJsonStore._decode(content.decode("utf-8")))
                except (ValueError,UnicodeError,RecursionError) as exc:
                    raise ValueError("Selected store is invalid") from exc
                (snapshot/name).write_bytes(content)
        archive=root/"selected.zip"
        DrillBackup(snapshot).export_backup(archive)
        if archive.stat().st_size>DrillBackup.MAX_ARCHIVE_BYTES:raise ValueError("Backup exceeds archive limit")
        content=archive.read_bytes()
        check=backup_rehearsal(content)
        if check["file_count"]!=len(names) or check["schema_checked"]!=len(names) or check["unknown_schema_count"]!=0:
            raise ValueError("Selected backup rehearsal did not confirm all stores")
        return content,{"files":len(names),"sha256":hashlib.sha256(content).hexdigest(),"bytes":len(content)}
