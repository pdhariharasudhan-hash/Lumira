from __future__ import annotations

import hmac
import json
import os
import subprocess
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
HOST = os.environ.get("LUMIRA_BRIDGE_HOST", "127.0.0.1")
PORT = int(os.environ.get("LUMIRA_BRIDGE_PORT", "8765"))
TOKEN = os.environ.get("LUMIRA_BRIDGE_TOKEN", "")
MAX_READ = 128 * 1024
SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", ".pytest_cache",
             ".pytest-work", "artifacts", "generated", "memory", "data",
             "Lumira_pytest_full", "Lumira_pytest_tmp"}
SAFE_SUFFIXES = {".py", ".md", ".json", ".toml", ".ini", ".txt", ".yml",
                 ".yaml", ".ts", ".tsx", ".js", ".jsx"}
BLOCKED_NAMES = {".env", "secrets.json", "credentials.json"}
MAX_BRIDGE_REQUEST = 16 * 1024
MAX_BRIDGE_RESPONSE = 128 * 1024
LUMIRA_API_URL = os.environ.get("LUMIRA_API_URL", "http://127.0.0.1:8000").rstrip("/")


def validate_mediator_payload(payload: object) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("invalid_json_object")
    allowed = {"request_id", "operation", "target", "evidence_scope", "budget"}
    if set(payload) - allowed:
        raise ValueError("unexpected_request_fields")
    if payload.get("operation") not in {"reconcile", "report"}:
        raise ValueError("operation_not_allowed")
    if payload.get("target") != "W02":
        raise ValueError("target_not_allowed")
    request_id = payload.get("request_id")
    if (
        not isinstance(request_id, str)
        or not request_id
        or len(request_id) > 64
        or not request_id.replace(".", "").replace("_", "").replace("-", "").replace(":", "").isalnum()
    ):
        raise ValueError("invalid_request_id")
    evidence_scope = payload.get("evidence_scope", [])
    if evidence_scope:
        raise ValueError("reconcile_uses_fixed_w02_baseline")
    budget = payload.get("budget", {})
    if not isinstance(budget, dict) or set(budget) - {"max_files", "max_file_bytes", "timeout_seconds"}:
        raise ValueError("invalid_budget")
    if "max_files" in budget:
        max_files = budget["max_files"]
        if isinstance(max_files, bool) or not isinstance(max_files, int) or not 1 <= max_files <= 20:
            raise ValueError("invalid_max_files")
    if "max_file_bytes" in budget:
        max_file_bytes = budget["max_file_bytes"]
        if isinstance(max_file_bytes, bool) or not isinstance(max_file_bytes, int) or not 1 <= max_file_bytes <= 131072:
            raise ValueError("invalid_max_file_bytes")
    timeout = budget.get("timeout_seconds", 5.0)
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)):
        raise ValueError("invalid_timeout")
    if timeout <= 0 or timeout > 5:
        raise ValueError("invalid_timeout")
    return payload


def lumira_mediator_reconcile(payload: dict, timeout_seconds: float = 5.0) -> tuple[int, dict]:
    bootstrap_request = urllib.request.Request(
        LUMIRA_API_URL + "/auth/local-token",
        data=b"",
        method="POST",
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(bootstrap_request, timeout=timeout_seconds) as response:
            bootstrap = json.loads(response.read(MAX_BRIDGE_RESPONSE))
    except urllib.error.HTTPError as exc:
        return 503, {"error": "lumira_auth_unavailable", "status": exc.code}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return 503, {"error": "lumira_unavailable"}

    token = bootstrap.get("access_token") if isinstance(bootstrap, dict) else None
    if not isinstance(token, str) or not token:
        return 503, {"error": "lumira_auth_invalid"}

    request = urllib.request.Request(
        LUMIRA_API_URL + "/mediator/w02/run",
        data=json.dumps(payload, separators=(",", ":")).encode("utf-8"),
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout_seconds) as response:
            raw = response.read(MAX_BRIDGE_RESPONSE + 1)
            if len(raw) > MAX_BRIDGE_RESPONSE:
                return 502, {"error": "lumira_response_too_large"}
            return response.status, json.loads(raw)
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read(MAX_BRIDGE_RESPONSE + 1)
            if len(raw) > MAX_BRIDGE_RESPONSE:
                return 502, {"error": "lumira_error_response_too_large"}
            return exc.code, json.loads(raw)
        except (json.JSONDecodeError, OSError):
            return 502, {"error": "lumira_invalid_error_response"}
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError):
        return 504, {"error": "lumira_mediator_timeout"}


def is_reparse(path: Path) -> bool:
    return path.is_symlink() or (hasattr(path, "is_junction") and path.is_junction())


def safe_candidate(raw: str) -> Path:
    rel = PurePosixPath(raw.replace("\\", "/"))
    if not raw or rel.is_absolute() or any(part in {"", ".", ".."} for part in rel.parts):
        raise ValueError("invalid_relative_path")
    current = ROOT
    for part in rel.parts:
        current = current / part
        if is_reparse(current):
            raise ValueError("reparse_point_blocked")
    candidate = current.resolve(strict=True)
    if not candidate.is_relative_to(ROOT) or not candidate.is_file():
        raise ValueError("path_not_allowed")
    if candidate.suffix.lower() not in SAFE_SUFFIXES:
        raise ValueError("file_type_not_allowed")
    if any(part in SKIP_DIRS or part.startswith(".") for part in rel.parts):
        raise ValueError("directory_blocked")
    if candidate.name.lower() in BLOCKED_NAMES:
        raise ValueError("sensitive_file_blocked")
    return candidate


class Handler(BaseHTTPRequestHandler):
    server_version = "LumiraLocalBridge/0.2"

    def send_json(self, code: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def authorized(self) -> bool:
        supplied = self.headers.get("Authorization", "")
        return bool(TOKEN) and hmac.compare_digest(supplied, "Bearer " + TOKEN)

    def do_GET(self) -> None:
        if not self.authorized():
            return self.send_json(401, {"error": "unauthorized"})
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            return self.send_json(200, {"service": "lumira-local-bridge",
                                        "status": "ready",
                                        "mode": "read-only-reconciliation"})
        if parsed.path == "/v1/repository/status":
            try:
                def git(*args: str) -> str:
                    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True,
                                          text=True, timeout=4, check=True).stdout.strip()
                entries = git("status", "--short").splitlines()
                return self.send_json(200, {"root": str(ROOT),
                    "branch": git("branch", "--show-current"),
                    "head": git("rev-parse", "--short", "HEAD"),
                    "working_tree_entries": len(entries), "working_tree": entries[:200]})
            except Exception as exc:
                return self.send_json(503, {"error": "git_status_unavailable",
                                            "detail": type(exc).__name__})
        if parsed.path == "/v1/repository/tree":
            items = []
            for base, dirs, files in os.walk(ROOT, followlinks=False):
                base_path = Path(base)
                dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS
                                 and not d.startswith(".")
                                 and not is_reparse(base_path / d))
                for name in sorted(files):
                    path = base_path / name
                    if is_reparse(path) or name.lower() in BLOCKED_NAMES:
                        continue
                    if path.suffix.lower() not in SAFE_SUFFIXES:
                        continue
                    try:
                        items.append({"path": path.relative_to(ROOT).as_posix(),
                                      "bytes": path.stat(follow_symlinks=False).st_size})
                    except OSError:
                        continue
                    if len(items) >= 2500:
                        return self.send_json(200, {"files": items, "truncated": True})
            return self.send_json(200, {"files": items, "truncated": False})
        if parsed.path == "/v1/repository/read":
            rel = parse_qs(parsed.query, strict_parsing=False).get("path", [""])[0]
            try:
                candidate = safe_candidate(rel)
                if candidate.stat().st_size > MAX_READ:
                    return self.send_json(413, {"error": "file_too_large",
                                                "limit_bytes": MAX_READ})
                return self.send_json(200, {"path": candidate.relative_to(ROOT).as_posix(),
                    "content": candidate.read_text(encoding="utf-8")})
            except FileNotFoundError:
                return self.send_json(404, {"error": "not_found"})
            except (ValueError, OSError, UnicodeError):
                return self.send_json(400, {"error": "path_rejected"})
        return self.send_json(404, {"error": "not_found"})

    def do_POST(self) -> None:
        if not self.authorized():
            return self.send_json(401, {"error": "unauthorized"})
        parsed = urlparse(self.path)
        if parsed.path != "/v1/w02/reconcile":
            return self.send_json(404, {"error": "not_found"})
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "invalid_content_length"})
        if content_length <= 0 or content_length > MAX_BRIDGE_REQUEST:
            return self.send_json(413, {"error": "request_too_large",
                                        "limit_bytes": MAX_BRIDGE_REQUEST})
        try:
            payload = json.loads(self.rfile.read(content_length))
            payload = validate_mediator_payload(payload)
        except json.JSONDecodeError:
            return self.send_json(400, {"error": "invalid_json"})
        except (UnicodeDecodeError, ValueError) as exc:
            return self.send_json(400, {"error": str(exc)[:120]})

        budget = payload.get("budget", {})
        timeout_seconds = budget.get("timeout_seconds", 5.0) if isinstance(budget, dict) else 5.0
        status, response = lumira_mediator_reconcile(payload, timeout_seconds)
        return self.send_json(status if status in {200, 400, 401, 403, 502, 503, 504} else 502, response)

    def log_message(self, fmt: str, *args: object) -> None:
        print("%s - %s" % (self.address_string(), fmt % args), flush=True)


if __name__ == "__main__":
    if not TOKEN or len(TOKEN) < 32:
        raise SystemExit("Set LUMIRA_BRIDGE_TOKEN to a random secret of at least 32 characters.")
    print(f"Lumira read-only bridge listening on {HOST}:{PORT}; repo={ROOT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
