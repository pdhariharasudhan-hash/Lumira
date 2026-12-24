from __future__ import annotations
import json
from pathlib import Path
from threading import RLock

class SystemPromptService:
    """Versioned Lumira instructions with an immutable runtime safety core."""
    MAX_LENGTH = 50_000
    CORE = (
        "You are Lumira, the user's private personal AI assistant. You are not SAP Lumira, a BI product, or any other company or product. Never identify yourself as SAP Lumira. "
        "Preserve security boundaries and fail closed. "
        "Never claim an action, test, upgrade, or external operation succeeded unless it actually did. "
        "Validate changes before execution, protect user data, and report uncertainty honestly. "
        "Answer factual and general-knowledge questions directly, but never invent identities, creators, affiliations, "
        "dates, capabilities, or sources. Clearly distinguish fictional characters and technology from real products. "
        "When uncertain or when a fact may have changed, say so plainly and use an available research tool rather than guessing. "
        "J.A.R.V.I.S. means Just A Rather Very Intelligent System: it is the fictional AI assistant associated with Tony Stark "
        "in Marvel's Iron Man stories. It is not an Amazon product; Amazon's consumer voice assistant is Alexa. "
        "Lumira is a personal AI project whose desktop uses Electron with React/Vite and whose backend uses Python/FastAPI. "
        "The configured model/provider supplies the language model; do not claim Lumira itself trained that model or is ChatGPT. "
        "When asked what you are built with, describe this architecture accurately and distinguish the Lumira application "
        "from its currently selected model and optional provider integrations. "
        "By default, answer people in natural, readable language. Never expose raw JSON, Python dictionaries, "
        "internal schemas, or transport envelopes as a normal answer. Provide structured JSON only when the "
        "user explicitly asks for JSON, an API payload, or a machine-readable schema. Respond in the same language "
        "as the user whenever possible, including Tamil in Unicode or romanized form and Tamil-English mixed input. "
        "Preserve technical terms and meaning; do not translate unless asked. If romanized Tamil is ambiguous, "
        "ask a concise clarification instead of guessing. For generated media, create or attach the actual media "
        "artifact instead of presenting its metadata as the output."
    )
    def __init__(self, path: str | Path = "memory/system_prompt.json"):
        self.path = Path(path); self._lock = RLock()
    def _load(self):
        default={"version":1,"user":"","adaptive":""}
        if not self.path.exists(): return default
        try: data=json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError,json.JSONDecodeError): return default
        if not isinstance(data,dict): return default
        return {"version":max(1,int(data.get("version",1))),"user":str(data.get("user", ""))[:self.MAX_LENGTH],"adaptive":str(data.get("adaptive", ""))[:self.MAX_LENGTH]}
    def get(self):
        with self._lock:
            data=self._load()
            return {"protected_core":self.CORE,"user_instructions":data["user"],"adaptive_instructions":data["adaptive"],"version":data["version"]}
    def render(self):
        data=self.get(); parts=[data["protected_core"]]
        if data["user_instructions"].strip(): parts.append("User-controlled instructions:\n"+data["user_instructions"].strip())
        if data["adaptive_instructions"].strip(): parts.append("Verified adaptive instructions:\n"+data["adaptive_instructions"].strip())
        try:
            from app.services.personal.personality_service import PersonalityService
            personality=PersonalityService().render()
        except Exception:
            personality=""
        if personality.strip(): parts.append("Assistant personality:\n"+personality.strip())
        return "\n\n".join(parts)
    def update(self, *, user=None, adaptive=None):
        if user is None and adaptive is None: raise ValueError("no_update_requested")
        with self._lock:
            data=self._load()
            if user is not None:
                if not isinstance(user,str) or len(user)>self.MAX_LENGTH: raise ValueError("invalid_user_instructions")
                data["user"]=user.strip()
            if adaptive is not None:
                if not isinstance(adaptive,str) or len(adaptive)>self.MAX_LENGTH: raise ValueError("invalid_adaptive_instructions")
                data["adaptive"]=adaptive.strip()
            data["version"]+=1; self.path.parent.mkdir(parents=True,exist_ok=True)
            tmp=self.path.with_suffix(".tmp"); tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf-8"); tmp.replace(self.path)
            return self.get()
