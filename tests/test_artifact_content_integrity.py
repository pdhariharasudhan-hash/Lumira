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
