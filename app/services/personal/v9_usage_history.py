"""Opt-in metadata-only synthetic model probe history."""
from datetime import UTC,datetime
from statistics import median
from math import isfinite
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.context_import_service import fingerprint
from app.services.personal.v9_local_readiness import ENDPOINTS
from app.services.resources.local_inference_gate import LocalInferenceGate

FIELDS=("prompt_tokens","completion_tokens","total_tokens")
class Usage:
    LIMIT=200
    def __init__(self,path="memory/v9_probe_usage.json"):self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"items":[]}
    @classmethod
    def validate(cls,d):
        if not isinstance(d,dict) or set(d)!={"schema_version","items"} or type(d["schema_version"]) is not int or d["schema_version"]!=1 or not isinstance(d["items"],list) or len(d["items"])>cls.LIMIT:raise PersistenceIntegrityError("Invalid probe history")
        try:
            for r in d["items"]:
                if set(r)!={"provider","status","duration_ms","usage","at"} or r["provider"] not in ENDPOINTS or not isinstance(r["status"],str) or not 1<=len(r["status"])<=80 or datetime.fromisoformat(r["at"]).utcoffset() is None:raise ValueError()
                v=r["duration_ms"]
                if v is not None and (type(v) not in {float,int} or not isfinite(v) or v<0):raise ValueError()
                u=r["usage"]
                if u is not None and (not isinstance(u,dict) or not u or not set(u)<=set(FIELDS) or any(type(n) is not int or not 0<=n<=1000000 for n in u.values())):raise ValueError()
        except (TypeError,ValueError,KeyError,AttributeError) as e:raise PersistenceIntegrityError("Invalid probe record") from e
        return d["items"]
    def record(self,result):
        row={k:result.get(k) for k in ("provider","status","duration_ms","usage")}
        row["at"]=datetime.now(UTC).isoformat()
        def mutate(d):
            items=self.validate(d);items.append(row);items[:]=items[-self.LIMIT:];self.validate(d)
            return {"recorded":True}
        return self.store.update(mutate,self.default())
    @staticmethod
    def summarize(rows):
        success=[r for r in rows if r["status"]=="responded"]
        tokens={}
        for key in FIELDS:
            values=[r["usage"][key] for r in success if r["usage"] and key in r["usage"]]
            tokens[key]={"sum":sum(values) if values else None,"samples":len(values)}
        durations=[r["duration_ms"] for r in success if r["duration_ms"] is not None]
        return {"count": len(rows), "responded": len(success), "tokens": tokens,
                "median_probe_ms": round(median(durations), 2) if durations else None,
                "timed_responses": len(durations),
                "unexpected_replies": sum(r["status"] == "unexpected_probe_reply" for r in rows)}

    def review(self):
        rows = self.validate(self.store.read(self.default()))
        providers = {name: self.summarize([r for r in rows if r["provider"] == name])
                     for name in sorted({r["provider"] for r in rows})}
        gate=LocalInferenceGate.status()
        return {**self.summarize(rows), "by_provider": providers, "items":list(reversed(rows)),
                "local_inference":{k:gate[k] for k in ("active","sample_count","outcome_counts","median_completed_ms")},
                "spending":None,"gpu":None,"review_token":fingerprint(rows),
                "recommendations":["Use deterministic local tools for tasks that do not require inference.","Avoid concurrent heavy models and respect measured memory pressure.","Compare measured latency and token samples before changing configurations."],
                "scope":"Explicitly recorded synthetic probes only; no prompts, responses, model names or overall cost accounting."}
    def clear(self,token):
        def mutate(d):
            rows=self.validate(d)
            if fingerprint(rows)!=token:raise ValueError("History changed; review again")
            count=len(rows);rows.clear();return {"removed":count}
        return self.store.update(mutate,self.default())
