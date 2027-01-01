from __future__ import annotations

import os
import time
from urllib.parse import urlparse

import requests


class OpenAICompatibleVideoProvider:
    """Bounded video-generation adapter for OpenAI-compatible /videos APIs
    (e.g. Sora-style endpoints). Generates a job, polls until done or timeout.
    No paid dependency is required — configure via env vars only."""

    provider_scope = "external"
    MAX_PROMPT_CHARS = 4_000
    MAX_POLL_SECONDS = 600
    POLL_INTERVAL = 5

    def __init__(self, *, api_key=None, base_url=None, model=None, timeout=60):
        self.api_key = api_key if api_key is not None else os.getenv("LUMIRA_VIDEO_API_KEY", "")
        self.base_url = (base_url or os.getenv("LUMIRA_VIDEO_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.model = model or os.getenv("LUMIRA_VIDEO_MODEL", "sora-2")
        self.timeout = max(5, min(int(timeout), 120))
        parsed = urlparse(self.base_url)
        self.provider_scope = "local" if parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"} else "external"

    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, prompt: str, seconds: int = 4, size: str = "1280x720") -> dict:
        """Submit a video job and poll for completion. Returns metadata with
        status; video bytes are downloaded only when requested."""
        if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > self.MAX_PROMPT_CHARS:
            raise ValueError("prompt must be 1-4000 characters")
        if not self.configured():
            return {"success": False, "status": "unconfigured",
                    "detail": "Set LUMIRA_VIDEO_API_KEY to enable video generation."}
        seconds = max(1, min(int(seconds), 60))
        if size not in {"720x1280", "1280x720", "1024x1792", "1792x1024"}:
            raise ValueError("unsupported size")
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        try:
            resp = requests.post(f"{self.base_url}/videos", headers=headers, timeout=self.timeout,
                                 json={"model": self.model, "prompt": prompt.strip(),
                                       "seconds": str(seconds), "size": size})
            resp.raise_for_status()
            job = resp.json()
        except requests.RequestException as exc:
            return {"success": False, "status": "request_failed", "detail": str(exc)[:300]}
        job_id = job.get("id")
        if not job_id:
            return {"success": False, "status": "no_job_id", "detail": str(job)[:300]}
        deadline = time.time() + self.MAX_POLL_SECONDS
        status = job.get("status", "queued")
        while status in {"queued", "in_progress", "processing"} and time.time() < deadline:
            time.sleep(self.POLL_INTERVAL)
            try:
                poll = requests.get(f"{self.base_url}/videos/{job_id}", headers=headers,
                                    timeout=self.timeout)
                poll.raise_for_status()
                job = poll.json()
                status = job.get("status", status)
            except requests.RequestException:
                continue
        result = {"success": status in {"completed", "succeeded", "done"}, "job_id": job_id,
                  "status": status, "model": self.model, "seconds": seconds, "size": size,
                  "content_url": job.get("content_url") or job.get("url"),
                  "scope": "External provider job; download and storage are separate steps."}
        return result
