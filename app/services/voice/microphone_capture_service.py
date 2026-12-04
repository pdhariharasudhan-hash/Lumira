from __future__ import annotations

import os
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.resources.resource_budget_service import ResourceBudgetService


class MicrophoneCaptureService:
    """Opt-in bounded microphone recording; no model download or inference."""

    MAX_DURATION_SECONDS = 60
    SAMPLE_RATE = 16000

    def __init__(self, artifacts: ArtifactManagerService | None = None) -> None:
        self.artifacts = artifacts or ArtifactManagerService()

    def devices(self) -> dict[str, Any]:
        try:
            import sounddevice as sd
        except ImportError:
            return {"success": False, "code": "microphone_dependency_unavailable", "devices": []}
        try:
            devices = sd.query_devices()
            default_input = sd.default.device[0]
            input_devices = []
            for index, device in enumerate(devices):
                if isinstance(device, dict) and int(device.get("max_input_channels", 0)) > 0:
                    input_devices.append({"index": index, "name": str(device.get("name", "")), "max_input_channels": int(device["max_input_channels"])})
            return {
                "success": True,
                "devices": input_devices,
                "default_input": default_input if isinstance(default_input, int) else None,
            }
        except Exception as exc:
            return {"success": False, "code": "microphone_discovery_failed", "error": type(exc).__name__, "devices": []}

    def record(self, duration_seconds: float = 5.0, device_index: int | None = None) -> dict[str, Any]:
        if isinstance(duration_seconds, bool) or not isinstance(duration_seconds, (int, float)):
            return {"success": False, "code": "invalid_recording_duration"}
        duration = min(float(duration_seconds), float(self.MAX_DURATION_SECONDS))
        if duration < 0.25:
            return {"success": False, "code": "invalid_recording_duration"}
        guidance = ResourceBudgetService().execution_guidance()
        resource_pressure = guidance.get("resource_pressure")
        if resource_pressure not in {"normal", "constrained", "critical"}:
            return {
                "success": False,
                "state": "deferred",
                "code": "resource_pressure_unknown",
                "message": "Microphone capture was deferred because available system memory could not be verified.",
            }
        if resource_pressure in {"constrained", "critical"}:
            return {
                "success": False,
                "state": "deferred",
                "code": f"resource_pressure_{resource_pressure}",
                "message": f"Microphone capture was deferred under {resource_pressure} memory pressure.",
            }
        try:
            import sounddevice as sd
            import numpy as np
        except ImportError:
            return {"success": False, "code": "microphone_dependency_unavailable"}
        fd, temporary = tempfile.mkstemp(prefix="lumira-mic-", suffix=".wav")
        os.close(fd)
        path = Path(temporary)
        try:
            data = sd.rec(
                int(duration * self.SAMPLE_RATE),
                samplerate=self.SAMPLE_RATE,
                channels=1,
                dtype="int16",
                device=device_index,
            )
            try:
                sd.wait(timeout=duration + 5)
            except Exception:
                sd.stop()
                raise
            with wave.open(str(path), "wb") as wav:
                wav.setnchannels(1)
                wav.setsampwidth(2)
                wav.setframerate(self.SAMPLE_RATE)
                wav.writeframes(data.tobytes())
            content = path.read_bytes()
            artifact = self.artifacts.create_binary_artifact(
                "audio",
                content,
                "microphone_capture",
                "wav",
            )
            return {
                "success": True,
                "artifact": artifact,
                "duration_seconds": duration,
                "sample_rate": self.SAMPLE_RATE,
                "captured_at": datetime.now(timezone.utc).isoformat(),
            }
        except Exception as exc:
            return {"success": False, "code": "microphone_recording_failed", "error": type(exc).__name__, "message": "Microphone capture failed; no transcription or memory action was started."}
        finally:
            path.unlink(missing_ok=True)
