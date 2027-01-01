"""AI model settings: per-role local model selection for LUMIRA.

Roles: chat, coding, vision. Selections persist across restarts in an
atomic JSON store. Model lists come from the local Ollama /api/tags
endpoint; RAM is read from the OS. Connection tests verify reachability
and model presence — they do not claim inference quality.
"""
import json
import urllib.request
from pathlib import Path

ROLES = ("chat", "coding", "vision")
DEFAULTS = {"chat": "qwen2.5:1.5b", "coding": "qwen2.5-coder:3b", "vision": "moondream:latest"}
OLLAMA_TAGS = "http://127.0.0.1:11434/api/tags"
MAX_MODELS = 100


def _ram_status():
    try:
        import psutil
        vm = psutil.virtual_memory()
        return {"total_mb": round(vm.total / 1e6), "available_mb": round(vm.available / 1e6),
                "percent_used": vm.percent, "source": "psutil"}
    except ImportError:
        pass
    try:
        import ctypes
        class MEMSTATUSEX(ctypes.Structure):
            _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                        ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                        ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                        ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                        ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
        st = MEMSTATUSEX(); st.dwLength = ctypes.sizeof(MEMSTATUSEX)
        ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(st))
        return {"total_mb": round(st.ullTotalPhys / 1e6), "available_mb": round(st.ullAvailPhys / 1e6),
                "percent_used": st.dwMemoryLoad, "source": "windows_api"}
    except Exception:
        return {"total_mb": None, "available_mb": None, "percent_used": None, "source": "unavailable"}


def ollama_tags(timeout=4):
    """Return (reachable, [model names]) from local Ollama."""
    try:
        with urllib.request.urlopen(OLLAMA_TAGS, timeout=timeout) as r:
            data = json.loads(r.read(1_000_000).decode("utf-8"))
        names = [m.get("name") for m in data.get("models", [])
                 if isinstance(m, dict) and isinstance(m.get("name"), str)]
        return True, sorted(set(names))[:MAX_MODELS]
    except Exception:
        return False, []


class AISettings:
    PATH = "memory/ai_model_settings.json"

    def __init__(self, path=None):
        from app.services.persistence.atomic_json_store import AtomicJsonStore
        self.store = AtomicJsonStore(Path(path) if path else Path(self.PATH))

    @staticmethod
    def _default():
        return {"schema_version": 1, "roles": {r: {"provider": "ollama", "model": None} for r in ROLES}}

    def _validate(self, d):
        if not isinstance(d, dict) or d.get("schema_version") != 1 or not isinstance(d.get("roles"), dict):
            from app.services.persistence.atomic_json_store import PersistenceIntegrityError
            raise PersistenceIntegrityError("Invalid AI model settings")
        for role, entry in d["roles"].items():
            if role not in ROLES or not isinstance(entry, dict):
                raise PersistenceIntegrityError("Invalid AI model settings")
            m = entry.get("model")
            if m is not None and (not isinstance(m, str) or not m.strip() or len(m) > 160):
                raise PersistenceIntegrityError("Invalid AI model settings")
        return d

    def current(self):
        return self._validate(self.store.read(self._default()))

    def model_for(self, role):
        if role not in ROLES:
            raise ValueError(f"unknown role; supported: {', '.join(ROLES)}")
        entry = self.current()["roles"].get(role, {})
        model = entry.get("model")
        return model if isinstance(model, str) and model.strip() else None

    def select(self, role, model):
        if role not in ROLES:
            raise ValueError(f"unknown role; supported: {', '.join(ROLES)}")
        if not isinstance(model, str) or not model.strip() or len(model) > 160:
            raise ValueError("model must be a non-empty string up to 160 chars")
        model = model.strip()
        reachable, names = ollama_tags()
        if not reachable:
            raise RuntimeError("Ollama is not reachable at 127.0.0.1:11434")
        if model not in names and f"{model}:latest" not in names:
            raise ValueError(f"model '{model}' is not installed in Ollama")

        def mutate(d):
            self._validate(d)
            d["roles"][role] = {"provider": "ollama", "model": model}
            return {"role": role, "provider": "ollama", "model": model}
        self.store.update(mutate, self._default())
        return {"success": True, "role": role, "model": model}

    def clear(self, role):
        if role not in ROLES:
            raise ValueError(f"unknown role; supported: {', '.join(ROLES)}")

        def mutate(d):
            self._validate(d)
            d["roles"][role] = {"provider": "ollama", "model": None}
            return {"role": role, "model": None}
        self.store.update(mutate, self._default())
        return {"success": True, "role": role, "model": None}

    def status(self):
        reachable, names = ollama_tags()
        current = self.current()
        roles = {}
        for role in ROLES:
            saved = current["roles"].get(role, {}).get("model")
            effective = saved or DEFAULTS[role]
            roles[role] = {
                "saved_model": saved,
                "effective_model": effective,
                "installed": effective in names or f"{effective}:latest" in names if reachable else None,
                "recommended_default": DEFAULTS[role],
            }
        return {"success": True, "ollama": {"reachable": reachable, "endpoint": "http://127.0.0.1:11434"},
                "installed_models": names, "roles": roles, "ram": _ram_status(),
                "note": "Connection test verifies Ollama reachability and model presence; "
                        "inference quality is not measured."}

    def test(self, role):
        """Per-role connection test: reachability + model listed + optional tiny generate."""
        if role not in ROLES:
            raise ValueError(f"unknown role; supported: {', '.join(ROLES)}")
        reachable, names = ollama_tags()
        if not reachable:
            return {"success": False, "role": role, "error": "Ollama unreachable at 127.0.0.1:11434"}
        model = self.model_for(role) or DEFAULTS[role]
        listed = model in names or f"{model}:latest" in names
        result = {"success": listed, "role": role, "model": model, "ollama_reachable": True,
                  "model_listed": listed, "inference_tested": False}
        if listed and role == "chat":
            # Real inference smoke test: 1-token generate, bounded.
            try:
                payload = json.dumps({"model": model, "prompt": "hi", "stream": False,
                                      "options": {"num_predict": 1}}).encode()
                req = urllib.request.Request("http://127.0.0.1:11434/api/generate",
                                             data=payload, headers={"Content-Type": "application/json"})
                with urllib.request.urlopen(req, timeout=30) as r:
                    gen = json.loads(r.read(100000).decode("utf-8"))
                result["inference_tested"] = True
                result["inference_ok"] = bool(gen.get("response"))
            except Exception as exc:
                result["inference_tested"] = True
                result["inference_ok"] = False
                result["inference_error"] = type(exc).__name__
        return result
