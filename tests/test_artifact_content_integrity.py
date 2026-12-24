import stat
from pathlib import Path
from types import SimpleNamespace

from app.services.artifacts.artifact_manager_service import ArtifactManagerService


def test_artifact_content_integrity_detects_missing_and_corrupt_files(tmp_path):
    manager = ArtifactManagerService(
        tmp_path / "artifacts",
        tmp_path / "memory" / "artifact_index.json",
    )
    record = manager.create_artifact("summaries", "verified content", "test")

    assert manager.verify_artifact_content(record["artifact_id"])["success"] is True
    path = manager.get_artifact_path(record["artifact_id"])
    path.write_text("changed content", encoding="utf-8")
    assert manager.verify_artifact_content(record["artifact_id"])["code"] == "artifact_content_corrupt"

    path.unlink()
    assert manager.verify_artifact_content(record["artifact_id"])["code"] == "artifact_content_missing"


def test_artifact_integrity_metadata_is_persisted_for_binary_content(tmp_path):
    manager = ArtifactManagerService(
        tmp_path / "artifacts",
        tmp_path / "memory" / "artifact_index.json",
    )
    record = manager.create_binary_artifact(
        "audio",
        b"RIFF" + b"\x00\x00\x00\x00" + b"WAVE" + b"\x00" * 4,
        "test",
        "wav",
    )

    assert len(record["content_sha256"]) == 64
    assert record["content_bytes"] == 16
    assert manager.verify_artifact_content(record["artifact_id"])["success"] is True


def test_artifact_integrity_rejects_oversized_files_before_reading(tmp_path, monkeypatch):
    manager = ArtifactManagerService(
        tmp_path / "artifacts",
        tmp_path / "memory" / "artifact_index.json",
    )
    record = manager.create_artifact("summaries", "small content", "test")
    path = manager.get_artifact_path(record["artifact_id"])
    manager.get_artifact_path = lambda artifact_id: path
    original_stat = Path.stat
    original_open = Path.open

    def oversized_stat(candidate, *args, **kwargs):
        if candidate == path:
            return SimpleNamespace(
                st_mode=stat.S_IFREG,
                st_size=manager.MAX_BINARY_CONTENT_BYTES + 1,
            )
        return original_stat(candidate, *args, **kwargs)

    def guarded_open(candidate, *args, **kwargs):
        if candidate == path:
            raise AssertionError("oversized content must not be opened")
        return original_open(candidate, *args, **kwargs)

    monkeypatch.setattr(Path, "stat", oversized_stat)
    monkeypatch.setattr(Path, "open", guarded_open)

    result = manager.verify_artifact_content(record["artifact_id"])

    assert result == {"success": False, "code": "artifact_content_oversized"}


def test_multiline_unicode_artifact_checksum_matches_written_bytes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / 'artifacts', tmp_path / 'index.json')
    text = 'வணக்கம்\nHello\n'
    record = manager.create_artifact('summaries', text, 'test')
    assert manager.get_artifact_path(record['artifact_id']).read_bytes() == text.encode('utf-8')
    assert manager.verify_artifact_content(record['artifact_id'])['success'] is True


def test_integrity_report_zero_limit_checks_no_artifacts(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / 'artifacts', tmp_path / 'index.json')
    manager.create_artifact('summaries', 'test', 'test')
    assert manager.integrity_report(limit=0)['checked'] == 0


def test_duplicate_index_ids_are_rejected_without_mutation(tmp_path, monkeypatch):
    import pytest
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / 'artifacts', tmp_path / 'index.json')
    manager.create_artifact('summaries', 'test', 'test')
    def duplicate(index):
        index['artifacts'].append(dict(index['artifacts'][0]))
    manager.store.update(duplicate)
    before = manager.index_path.read_bytes()
    with pytest.raises(PersistenceIntegrityError, match='duplicate identifiers'):
        manager.get_all_artifacts()
    assert manager.index_path.read_bytes() == before


def test_full_artifact_index_rejects_insert_without_corrupting_index(tmp_path, monkeypatch):
    import pytest
    from app.services.persistence.atomic_json_store import PersistenceIntegrityError
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / 'artifacts', tmp_path / 'index.json')
    monkeypatch.setattr(ArtifactManagerService, 'MAX_ARTIFACTS', 1)
    first = manager.create_artifact('summaries', 'first', 'test')
    before = manager.index_path.read_bytes()
    with pytest.raises(PersistenceIntegrityError, match='retention limit'):
        manager.create_artifact('summaries', 'second', 'test')
    assert manager.index_path.read_bytes() == before
    assert manager.get_all_artifacts() == [first]
    assert len(list((manager.base_path / 'summaries').iterdir())) == 1


def test_artifact_reports_use_single_index_snapshot(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService(tmp_path / 'artifacts', tmp_path / 'index.json')
    manager.create_artifact('summaries', 'first', 'test')
    manager.create_artifact('summaries', 'second', 'test')
    original = manager.store.read
    reads = []
    def read(*args, **kwargs):
        reads.append(1)
        return original(*args, **kwargs)
    monkeypatch.setattr(manager.store, 'read', read)
    assert manager.availability_summary() == {'total': 2, 'available': 2, 'unavailable': 0}
    assert len(reads) == 1
    reads.clear()
    assert manager.integrity_report(limit=2)['checked'] == 2
    assert len(reads) == 1


def test_memory_failure_preserves_artifact_and_reconciles_after_restart(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService()
    def unavailable(record):
        raise OSError("simulated secondary-store failure")
    monkeypatch.setattr(manager.memory, "add_artifact", unavailable)
    record = manager.create_artifact("summaries", "durable text", "test")
    assert record["memory_sync_pending"] is True
    assert manager.get_artifact(record["artifact_id"])["memory_sync_pending"] is True
    assert manager.verify_artifact_content(record["artifact_id"])["success"] is True
    restarted = ArtifactManagerService()
    assert restarted.reconcile_pending_memory() == {"attempted": 1, "synced": 1, "remaining": 0}
    assert "memory_sync_pending" not in restarted.get_artifact(record["artifact_id"])
    assert restarted.reconcile_pending_memory()["attempted"] == 0
    assert len([item for item in restarted.memory.get_artifacts() if item["artifact_id"] == record["artifact_id"]]) == 1


def test_memory_replay_is_idempotent_even_if_marker_clear_fails(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService()
    original = manager.store.update
    def failing_clear(mutator, *args, **kwargs):
        if mutator.__name__ == "clear_marker":
            raise OSError("simulated marker write failure")
        return original(mutator, *args, **kwargs)
    monkeypatch.setattr(manager.store, "update", failing_clear)
    record = manager.create_artifact("summaries", "replay safe", "test")
    assert record["memory_sync_pending"] is True
    restarted = ArtifactManagerService()
    assert restarted.reconcile_pending_memory()["synced"] == 1
    matches = [item for item in restarted.memory.get_artifacts() if item["artifact_id"] == record["artifact_id"]]
    assert len(matches) == 1


def test_reconciliation_preserves_latest_archive_state(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    manager = ArtifactManagerService()
    record = manager.create_artifact("summaries", "content", "test")
    artifact_id = record["artifact_id"]
    def unavailable(record):
        raise OSError("simulated memory unavailable")
    monkeypatch.setattr(manager.memory, "add_artifact", unavailable)
    assert manager.archive_artifact(artifact_id)
    assert manager.get_artifact(artifact_id)["memory_sync_pending"]
    assert manager.restore_artifact(artifact_id)
    restarted = ArtifactManagerService()
    assert restarted.reconcile_pending_memory()["synced"] == 1
    assert restarted.get_artifact(artifact_id)["archived"] is False
    mirrored = next(item for item in restarted.memory.get_artifacts() if item["artifact_id"] == artifact_id)
    assert mirrored["archived"] is False
    assert restarted.verify_artifact_content(artifact_id)["success"] is True


def test_voice_upload_persists_integrity_metadata(tmp_path, monkeypatch):
    import hashlib
    from io import BytesIO
    from app.services.voice.voice_capture_service import VoiceCaptureService
    monkeypatch.chdir(tmp_path)
    audio = b"RIFF" + b"\x00" * 4 + b"WAVE" + b"test-audio"
    record = VoiceCaptureService().save_audio(SimpleNamespace(filename="demo.wav", file=BytesIO(audio)))["artifact"]
    assert record["content_sha256"] == hashlib.sha256(audio).hexdigest()
    assert record["content_bytes"] == len(audio)
    assert ArtifactManagerService().verify_artifact_content(record["artifact_id"])["success"] is True


def test_artifact_reconciliation_route_reports_partial_then_recovery(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app
    from app.services.memory.memory_service import MemoryService
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    manager = ArtifactManagerService()
    original = MemoryService.add_artifact
    def unavailable(self, record):
        raise OSError("test mirror unavailable")
    monkeypatch.setattr(MemoryService, "add_artifact", unavailable)
    first = manager.create_artifact("summaries", "first", "test")
    second = manager.create_artifact("summaries", "second", "test")
    assert client.get("/artifacts/stats").json()["stats"]["memory_sync_pending"] == 2
    failed = client.post("/artifacts/reconcile-memory?limit=1").json()
    assert failed == {"success": False, "attempted": 1, "synced": 0, "remaining": 2}
    monkeypatch.setattr(MemoryService, "add_artifact", original)
    partial = client.post("/artifacts/reconcile-memory?limit=1").json()
    assert partial == {"success": False, "attempted": 1, "synced": 1, "remaining": 1}
    complete = client.post("/artifacts/reconcile-memory").json()
    assert complete == {"success": True, "attempted": 1, "synced": 1, "remaining": 0}
    assert client.get("/artifacts/stats").json()["stats"]["memory_sync_pending"] == 0
    assert {item["artifact_id"] for item in manager.memory.get_artifacts()} == {first["artifact_id"], second["artifact_id"]}
    assert client.post("/artifacts/reconcile-memory?limit=501").status_code == 422
