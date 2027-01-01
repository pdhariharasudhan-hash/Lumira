"""LUMIRA computer-vision pipeline.

Accepts captured image bytes (from desktop camera or file), routes them through
configured vision providers (local Ollama first, then OpenAI-compatible cloud),
and supports electronics component identification with confidence reporting.

Camera capture itself happens in the desktop UI (getUserMedia); this service
handles everything after the frame is captured. Provider failures are reported
honestly — never fabricated.
"""
import base64
import binascii
import re

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_B64_CHARS = 14_000_000
_CONFIDENCE = re.compile(r"(confidence|certain|sure)[:\s]+(high|medium|low|\d{1,3}\s*%)", re.I)


def decode_image(data):
    """Decode a base64 data-URL or raw base64 string to validated image bytes."""
    if not isinstance(data, str) or not data.strip():
        raise ValueError("image data is required")
    if len(data) > MAX_B64_CHARS:
        raise ValueError("image exceeds the 10 MB limit")
    text = data.strip()
    if "," in text[:64] and text[:5].lower().startswith("data:"):
        text = text.split(",", 1)[1]
    try:
        raw = base64.b64decode(text, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ValueError("image is not valid base64") from exc
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("image is empty or exceeds the 10 MB limit")
    if not (raw.startswith(b"\x89PNG\r\n\x1a\n") or raw.startswith(b"\xff\xd8\xff")
            or (raw.startswith(b"RIFF") and len(raw) > 12 and raw[8:12] == b"WEBP")):
        raise ValueError("image must be PNG, JPEG, or WebP")
    return raw


def _providers():
    from app.services.providers.ollama_vision_provider import OllamaVisionProvider
    from app.services.providers.openai_compatible_vision_provider import OpenAICompatibleVisionProvider
    return [("ollama", OllamaVisionProvider), ("openai_compatible", OpenAICompatibleVisionProvider)]


def analyze_image(image_bytes, prompt=None):
    """Run image analysis through configured providers, local first."""
    if not isinstance(image_bytes, bytes) or not image_bytes:
        raise ValueError("image_bytes must be non-empty bytes")
    prompt = prompt or "Describe this image and extract any readable text."
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > 4000:
        raise ValueError("prompt must be 1-4000 characters")
    errors = []
    for name, cls in _providers():
        try:
            provider = cls()
        except Exception as exc:
            errors.append(f"{name}: not configured ({exc})")
            continue
        try:
            result = provider.analyze(image_bytes, prompt.strip())
        except Exception as exc:
            errors.append(f"{name}: {exc}")
            continue
        if isinstance(result, dict) and result.get("success") and result.get("description"):
            return {"success": True, "provider": name, "model": result.get("model"),
                    "description": result["description"], "attempts": errors}
        errors.append(f"{name}: provider returned no description")
    return {"success": False, "error": "no vision provider produced an analysis",
            "attempts": errors}


_COMPONENT_PROMPT = (
    "This is an electronics component identification task. Identify any electronic "
    "components visible (resistors, capacitors, ICs, connectors, modules, etc.). "
    "For each component report: type, markings/value if legible, package, and a "
    "confidence level (HIGH/MEDIUM/LOW) based on legibility. If nothing is "
    "identifiable, say so. Do not guess values that are not legible."
)


def identify_component(image_bytes):
    """Electronics component identification via vision provider."""
    result = analyze_image(image_bytes, _COMPONENT_PROMPT)
    if not result.get("success"):
        return result
    desc = result["description"]
    conf = _CONFIDENCE.search(desc)
    return {**result, "kind": "component_identification",
            "confidence": conf.group(2).strip().upper() if conf else "UNSPECIFIED",
            "note": "Confidence is model-reported from image legibility, not measured."}


def vision_status():
    """Report which vision providers are configured (no network calls)."""
    import os
    status = {"success": True, "providers": {}}
    status["providers"]["ollama"] = {
        "configured": True,
        "endpoint": os.getenv("LUMIRA_OLLAMA_BASE_URL", "http://localhost:11434"),
        "note": "Local; requires Ollama running with a vision model loaded.",
    }
    status["providers"]["openai_compatible"] = {
        "configured": bool(os.getenv("LUMIRA_VISION_API_KEY", "").strip()),
        "endpoint": os.getenv("LUMIRA_VISION_BASE_URL", "https://api.openai.com/v1"),
        "note": "Cloud; requires LUMIRA_VISION_API_KEY.",
    }
    status["camera"] = {
        "capture": "desktop_browser_getUserMedia",
        "note": "Camera access is granted/revoked in the desktop app; frames are sent "
                "only when the user captures them. No frames are stored by default.",
    }
    return status
