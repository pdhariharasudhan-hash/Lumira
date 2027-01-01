from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any


class GitCheckpointError(RuntimeError):
    """Raised when an isolated local development branch cannot be verified."""


class LocalGitCheckpointService:
    """Create a dedicated Git worktree/branch for worker edits and reversible checkpoints."""

    TIMEOUT_SECONDS = 30
    FORBIDDEN_PARTS = {
        ".git", ".env", ".venv", "venv", "node_modules", "__pycache__",
        ".pytest_cache", ".mypy_cache", ".ruff_cache", "artifacts", "memory",
        "data", "generated", "release", "dist", "build", "coverage",
    }
    FORBIDDEN_NAMES = {
        ".env", ".env.local", ".env.production", "credentials.json",
        "secrets.json", "service-account.json", "id_rsa", "id_ed25519",
    }

    def __init__(self, repository: str | Path) -> None:
        self.repository = Path(repository).resolve()
        self.git = shutil.which("git")
        if not self.git:
            raise GitCheckpointError("git_executable_not_found")
        self.worktrees_root = self.repository.parent / f"{self.repository.name}_local_worktrees"

    def _run(
        self,
        arguments: list[str],
        *,
        cwd: Path,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        try:
            result = subprocess.run(
                [self.git, *arguments],
                cwd=cwd,
                capture_output=True,
                text=True,
                timeout=self.TIMEOUT_SECONDS,
                shell=False,
                env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
            )
        except (OSError, subprocess.SubprocessError) as exc:
            raise GitCheckpointError(f"git_command_failed:{arguments[0]}") from exc
        if check and result.returncode != 0:
            reason = (result.stderr or result.stdout or "git command failed").strip()
            raise GitCheckpointError(f"git_command_failed:{arguments[0]}:{reason[:500]}")
        return result

    def _repo_root(self) -> Path:
        root = self._run(["rev-parse", "--show-toplevel"], cwd=self.repository).stdout.strip()
        resolved = Path(root).resolve()
        if resolved != self.repository:
            raise GitCheckpointError("repository_root_mismatch")
        return resolved

    @staticmethod
    def _safe_token(value: str) -> str:
        token = "".join(character for character in str(value).lower() if character.isalnum())
        if not token:
            raise ValueError("run_id must contain alphanumeric characters")
        return token[:24]

    def create_run_worktree(self, run_id: str) -> dict[str, Any]:
        self._repo_root()
        token = self._safe_token(run_id)
        branch = f"lumira/local-dev-{token}"
        path = (self.worktrees_root / token).resolve()
        try:
            path.relative_to(self.worktrees_root.resolve())
        except ValueError as exc:
            raise GitCheckpointError("worktree_path_outside_managed_root") from exc
        if path.exists():
            raise GitCheckpointError("worktree_path_already_exists")
        branch_check = self._run(["show-ref", "--verify", "--quiet", f"refs/heads/{branch}"], cwd=self.repository, check=False)
        if branch_check.returncode == 0:
            raise GitCheckpointError("worktree_branch_already_exists")

        self.worktrees_root.mkdir(parents=True, exist_ok=True)
        base_commit = self._run(["rev-parse", "HEAD"], cwd=self.repository).stdout.strip()
        self._run(["worktree", "add", "-b", branch, str(path), base_commit], cwd=self.repository)
        self.verify_worktree(path, branch)
        return {
            "branch_name": branch,
            "worktree_path": str(path),
            "base_commit": base_commit,
            "head_commit": base_commit,
        }

    def verify_worktree(self, worktree: str | Path, expected_branch: str) -> dict[str, str]:
        path = Path(worktree).resolve()
        if not path.is_dir():
            raise GitCheckpointError("worktree_directory_missing")
        top = Path(self._run(["rev-parse", "--show-toplevel"], cwd=path).stdout.strip()).resolve()
        if top != path:
            raise GitCheckpointError("worktree_root_mismatch")
        branch = self._run(["branch", "--show-current"], cwd=path).stdout.strip()
        if branch != expected_branch or not branch.startswith("lumira/local-dev-"):
            raise GitCheckpointError("worker_branch_mismatch")
        common_raw = self._run(["rev-parse", "--git-common-dir"], cwd=path).stdout.strip()
        common = Path(common_raw)
        if not common.is_absolute():
            common = (path / common).resolve()
        expected_common_raw = self._run(["rev-parse", "--git-common-dir"], cwd=self.repository).stdout.strip()
        expected_common = Path(expected_common_raw)
        if not expected_common.is_absolute():
            expected_common = (self.repository / expected_common).resolve()
        if common.resolve() != expected_common.resolve():
            raise GitCheckpointError("worktree_git_common_dir_mismatch")
        head = self._run(["rev-parse", "HEAD"], cwd=path).stdout.strip()
        return {"branch_name": branch, "worktree_path": str(path), "head_commit": head}

    def checkpoint(self, worktree: str | Path, expected_branch: str, message: str) -> dict[str, Any]:
        path = Path(worktree).resolve()
        identity = self.verify_worktree(path, expected_branch)
        changed = self._changed_paths(path)
        if not changed:
            return {**identity, "created": False, "changed_files": [], "message": "No source changes to checkpoint."}

        self._run(["add", "--", *changed], cwd=path)
        self._run(["diff", "--cached", "--check"], cwd=path)
        staged = self._run(["diff", "--cached", "--name-only", "-z"], cwd=path).stdout
        staged_paths = [value for value in staged.split("\x00") if value]
        if not staged_paths:
            return {**identity, "created": False, "changed_files": [], "message": "No eligible source changes to checkpoint."}

        with tempfile.TemporaryDirectory(prefix="lumira-empty-git-hooks-") as hooks:
            safe_message = " ".join(str(message).split())[:160] or "bounded autonomous development"
            self._run(
                [
                    "-c", "user.name=Lumira Local Worker",
                    "-c", "user.email=lumira-worker@localhost",
                    "-c", "core.hooksPath=" + hooks,
                    "-c", "commit.gpgsign=false",
                    "commit", "-m", f"checkpoint: {safe_message}",
                ],
                cwd=path,
            )
        updated = self.verify_worktree(path, expected_branch)
        return {
            **updated,
            "created": True,
            "changed_files": staged_paths,
            "message": "Local checkpoint committed on the isolated Lumira worker branch.",
        }

    def rollback_last_checkpoint(self, worktree: str | Path, expected_branch: str, base_commit: str) -> dict[str, Any]:
        path = Path(worktree).resolve()
        identity = self.verify_worktree(path, expected_branch)
        if identity["head_commit"] == base_commit:
            return {**identity, "rolled_back": False, "message": "The worker branch has no checkpoint to roll back."}
        parent = self._run(["rev-parse", "HEAD^"], cwd=path).stdout.strip()
        is_ancestor = self._run(["merge-base", "--is-ancestor", base_commit, parent], cwd=path, check=False)
        if is_ancestor.returncode != 0:
            raise GitCheckpointError("rollback_would_cross_run_base")
        self._run(["reset", "--hard", parent], cwd=path)
        self._run(["clean", "-fd"], cwd=path)
        updated = self.verify_worktree(path, expected_branch)
        return {**updated, "rolled_back": True, "message": "The latest local worker checkpoint was rolled back."}

    def rollback_to_base(self, worktree: str | Path, expected_branch: str, base_commit: str) -> dict[str, Any]:
        path = Path(worktree).resolve()
        self.verify_worktree(path, expected_branch)
        ancestor = self._run(["merge-base", "--is-ancestor", base_commit, "HEAD"], cwd=path, check=False)
        if ancestor.returncode != 0:
            raise GitCheckpointError("run_base_not_ancestor")
        self._run(["reset", "--hard", base_commit], cwd=path)
        self._run(["clean", "-fd"], cwd=path)
        updated = self.verify_worktree(path, expected_branch)
        return {**updated, "rolled_back": True, "message": "The isolated worker worktree was restored to its run-start commit."}

    def _changed_paths(self, worktree: Path) -> list[str]:
        tracked = self._run(["diff", "--name-only", "-z", "HEAD"], cwd=worktree).stdout
        untracked = self._run(["ls-files", "--others", "--exclude-standard", "-z"], cwd=worktree).stdout
        candidates = sorted({item for item in (tracked + "\x00" + untracked).split("\x00") if item})
        accepted = []
        for relative in candidates:
            candidate = Path(relative)
            if candidate.is_absolute() or any(part.casefold() in self.FORBIDDEN_PARTS for part in candidate.parts):
                continue
            if candidate.name.casefold() in self.FORBIDDEN_NAMES or candidate.name.casefold().startswith(".env"):
                continue
            resolved = (worktree / candidate).resolve()
            try:
                resolved.relative_to(worktree)
            except ValueError:
                continue
            if resolved.is_file():
                accepted.append(relative)
        return accepted
