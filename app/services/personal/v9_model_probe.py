"""Explicit synthetic local inference probe with provider-reported usage only."""
import json
from http.client import HTTPConnection
from time import monotonic
from threading import Lock
from app.services.personal.v9_local_readiness import ENDPOINTS,model_readiness
from app.services.providers.provider_access_policy_service import ProviderAccessPolicyService,ProviderAccessDenied
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.resources.local_inference_gate import LocalInferenceGate,LocalInferenceDeferred

_slot=Lock()
class LocalProbe:
    provider_scope="local"

def _request(port,model):
    body=json.dumps({"model":model,"messages":[{"role":"user","content":"Reply with the word ready."}],"max_tokens":8,"temperature":0,"stream":False}).encode("utf-8")
    conn=HTTPConnection("127.0.0.1",port,timeout=15)
    try:
        conn.request("POST","/v1/chat/completions",body,{"Content-Type":"application/json","Connection":"close"})
        response=conn.getresponse()
        if response.status!=200:raise ValueError("Unexpected status")
        raw=response.read(65537)
        if len(raw)>65536:raise ValueError("Response too large")
        return json.loads(raw)
    finally:conn.close()

def probe(provider,model):
    if provider not in ENDPOINTS or not isinstance(model,str) or not model.strip() or len(model)>160:
        raise ValueError("Invalid local provider or model")
    model=model.strip()
    base={"provider":provider,"model":model,"inference_verified":False,"duration_ms":None,"usage":None,"spending":None,
          "scope":"One synthetic prompt to fixed localhost only. Usage is provider-reported, not global accounting; no personal context or credentials."}
    try:ProviderAccessPolicyService().authorize(LocalProbe(),"synthetic local model probe")
    except ProviderAccessDenied as e:return {**base,"status":e.code}
    if ResourceBudgetService().execution_guidance().get("resource_pressure") in {"critical","constrained"}:
        return {**base,"status":"deferred_memory_pressure"}
    if not _slot.acquire(False):return {**base,"status":"busy"}
    try:
        if not model_readiness(provider,model)["model_listed"]:return {**base,"status":"model_not_confirmed_listed"}
        start=monotonic()
        try:
            def invoke():
                ProviderAccessPolicyService().authorize(LocalProbe(),"synthetic local model probe")
                return _request(ENDPOINTS[provider][0],model)
            data=LocalInferenceGate.run("synthetic_probe",provider,invoke)
            choice = data["choices"][0]
            message = choice["message"]
            content = message["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("Empty response")
            if (data.get("error") is not None or message.get("refusal")
                    or message.get("role", "assistant") != "assistant"
                    or choice.get("finish_reason") not in (None, "stop")
                    or content.strip().casefold().removesuffix(".") != "ready"):
                return {**base, "status": "unexpected_probe_reply",
                        "duration_ms": round((monotonic() - start) * 1000, 2)}
            usage=data.get("usage")
            usage={k:usage[k] for k in ("prompt_tokens","completion_tokens","total_tokens") if type(usage.get(k)) is int and 0<=usage[k]<=1000000} if isinstance(usage,dict) else {}
            return {**base,"status":"responded","inference_verified":True,"duration_ms":round((monotonic()-start)*1000,2),"usage":usage or None}
        except ProviderAccessDenied as e:return {**base,"status":e.code}
        except LocalInferenceDeferred:return {**base,"status":"deferred_by_local_inference_gate"}
        except Exception:return {**base,"status":"inference_unavailable_or_invalid","duration_ms":round((monotonic()-start)*1000,2)}
    finally:_slot.release()
