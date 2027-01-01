from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from app.services.autonomous_development.development_backlog_service import DevelopmentBacklogService
from app.services.autonomous_development.feature_matrix_queue import FeatureMatrixQueueSeeder
from app.services.autonomous_development.local_development_state import LocalDevelopmentStateStore
from app.services.autonomous_development.local_git_checkpoint_service import (
    GitCheckpointError,
    LocalGitCheckpointService,
)


def _git(repo: Path, *args: str) -> str:
    result = subprocess.run(
        ["git", *args],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def test_local_development_state_store_lifecycle(tmp_path: Path) -> None:
    store = LocalDevelopmentStateStore(tmp_path / "worker.sqlite")
    initial = store.snapshot()
    assert initial["status"] == "idle"

    started = store.begin_run(
        run_id="run-123",
        mode="full_development",
        program_id="prog-1",
        duration_seconds=3600,
        branch_name="lumira/local-dev-run123",
        worktree_path=str(tmp_path / "wt"),
        base_commit="abc123",
    )
    assert started["status"] == "starting"
    assert started["run_id"] == "run-123"
    assert started["last_checkpoint"] == "abc123"

    with pytest.raises(RuntimeError, match="local_worker_already_active"):
        store.begin_run(
            run_id="run-456",
            mode="fix_bugs",
            program_id="prog-2",
            duration_seconds=600,
        )

    updated = store.update(status="running", pid=4242)
    assert updated["status"] == "running"
    assert updated["pid"] == 4242

    with pytest.raises(ValueError, match="Unsupported worker state fields"):
        store.update(nonexistent_field="x")

    store.append_event("info", "step_ok", "Checked module", {"module": "M01"})
    events = store.recent_events(limit=10)
    assert len(events) >= 2
    assert events[-1]["event"] == "step_ok"
    assert events[-1]["details"] == {"module": "M01"}

    store.update(status="stopped")
    restarted = store.begin_run(
        run_id="run-789",
        mode="test_application",
        program_id="prog-3",
        duration_seconds=1800,
    )
    assert restarted["run_id"] == "run-789"


def test_feature_matrix_queue_seeder_parses_and_is_idempotent(tmp_path: Path) -> None:
    matrix = tmp_path / "LUMIRA_FEATURE_MATRIX.md"
    matrix.write_text(
        "\n".join(
            [
                "# Matrix",
                "",
                "### M01 — Core AI intelligence (12%)",
                "",
                "- [ ] **M01-01 Conversation:** Complete real multi-turn chats.",
                "- [ ] **M01-02 Resilience:** Verify model fallback.",
                "",
                "### M02 — Long-term memory (8%)",
                "",
                "- [ ] **M02-01 Lifecycle:** Persist across restart.",
            ]
        ),
        encoding="utf-8",
    )
    backlog = DevelopmentBacklogService(tmp_path / "backlog.json")
    seeder = FeatureMatrixQueueSeeder(tmp_path, backlog)

    first = seeder.seed()
    assert first["module_count"] == 2
    assert first["criteria_count"] == 3
    assert first["task_count"] == 2
    assert first["added_tasks"] == 2

    second = seeder.seed()
    assert second["program_id"] == first["program_id"]
    assert second["task_count"] == 2
    assert second["added_tasks"] == 0


def test_local_git_checkpoint_worktree_excludes_private_paths_and_rolls_back(tmp_path: Path) -> None:
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init")
    _git(repo, "config", "user.email", "lumira-test@example.local")
    _git(repo, "config", "user.name", "Lumira Test")
    (repo / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    _git(repo, "add", "app.py")
    _git(repo, "commit", "-m", "initial")

    service = LocalGitCheckpointService(repo)
    wt = service.create_run_worktree("run-alpha")
    wt_path = Path(wt["worktree_path"])
    branch = wt["branch_name"]
    base_commit = wt["base_commit"]
    assert branch.startswith("lumira/local-dev-")
    assert wt_path.is_dir()

    # Forbidden files must not be staged by checkpointing.
    (wt_path / "memory").mkdir()
    (wt_path / "memory" / "private.json").write_text('{"secret": true}\n', encoding="utf-8")
    (wt_path / ".env").write_text("TOKEN=secret\n", encoding="utf-8")
    (wt_path / "app.py").write_text("VALUE = 2\n", encoding="utf-8")

    checkpoint = service.checkpoint(wt_path, branch, "Update value")
    assert checkpoint["created"] is True
    committed_commit = checkpoint["head_commit"]
    assert committed_commit != base_commit
    assert checkpoint["changed_files"] == ["app.py"]

    changed_files = _git(wt_path, "show", "--name-only", "--pretty=format:", committed_commit).splitlines()
    assert changed_files == ["app.py"]

    # Primary checkout must remain unchanged.
    assert (repo / "app.py").read_text(encoding="utf-8") == "VALUE = 1\n"

    # Roll back isolated worktree cleanly to base commit.
    rolled = service.rollback_last_checkpoint(wt_path, branch, base_commit)
    assert rolled["rolled_back"] is True
    assert rolled["head_commit"] == base_commit
    assert (wt_path / "app.py").read_text(encoding="utf-8") == "VALUE = 1\n"

    # Invalid branch verification fails closed.
    with pytest.raises(GitCheckpointError):
        service.verify_worktree(wt_path, "main")
