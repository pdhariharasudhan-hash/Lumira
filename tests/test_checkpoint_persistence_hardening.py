import os
import time
import pytest
from app.services.persistence.atomic_json_store import AtomicJsonStore
from app.services.personal.diagnostic_recovery_service import DiagnosticRecovery
from app.services.personal.local_workbench_service import DiagnosticJobs
from app.services.resources.resource_budget_service import ResourceBudgetService

def sharing_error():
    e=OSError("temporary sharing violation")
    e.winerror=32
    return e

def test_replace_retries_transient_sharing_violation(tmp_path,monkeypatch):
    store=AtomicJsonStore(tmp_path/"data.json")
    store.write({"version":1})
    original=os.replace
    attempts=[]
    def replace(src,dst):
        attempts.append(dst)
        if len(attempts)<3:
            raise sharing_error()
        return original(src,dst)
    monkeypatch.setattr(os,"replace",replace)
    store.write({"version":2})
    assert len(attempts)==3
    assert store.read()=={"version":2}
    assert len(list(tmp_path.iterdir()))==1

def test_permanent_replace_failure_keeps_previous_document(tmp_path,monkeypatch):
    store=AtomicJsonStore(tmp_path/"data.json")
    store.write({"version":1})
    calls=[]
    def denied(*args):
        calls.append(1)
        raise PermissionError("permanent permission failure")
    monkeypatch.setattr(os,"replace",denied)
    with pytest.raises(PermissionError):
        store.write({"version":2})
    assert len(calls)==1 and store.read()=={"version":1}
    assert len(list(tmp_path.iterdir()))==1

def test_failed_checkpoint_commit_cancels_only_launched_job(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    recovery=DiagnosticRecovery()
    row=recovery.create("x=1")
    captured=[]
    original=DiagnosticJobs.start
    def capture(source):
        result=original(source)
        captured.append(result["id"])
        return result
    monkeypatch.setattr(DiagnosticJobs,"start",capture)
    def reject(value):
        raise OSError("simulated checkpoint commit failure")
    monkeypatch.setattr(recovery.store,"_write_unlocked",reject)
    with pytest.raises(OSError):
        recovery.run(row["id"],"x=1")
    assert len(captured)==1
    deadline=time.monotonic()+20
    job=DiagnosticJobs.get(captured[0])
    while job["state"]=="running" and time.monotonic()<deadline:
        time.sleep(.05)
        job=DiagnosticJobs.get(captured[0])
    # Worker may already have completed before cancellation, but cannot
    # be left running without a durable checkpoint.
    assert job["state"] in {"cancelled","completed","failed"}
    saved=recovery.store.read([])[0]
    assert saved["state"]=="pending" and saved["job_id"] is None
