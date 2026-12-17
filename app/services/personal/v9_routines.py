"""Persist user-reviewed, fixed local diagnostic routines. No background executor."""
from copy import deepcopy
from datetime import UTC,datetime
from threading import Lock
from uuid import UUID,uuid4
from math import isfinite
from time import monotonic
from app.services.persistence.atomic_json_store import AtomicJsonStore,PersistenceIntegrityError
from app.services.personal.personal_os_service import PersonalMemory
from app.services.personal.calendar_service import CalendarService
from app.services.personal.v9_check_suite import CHECKS,run_check
from app.services.autonomy.autonomy_permission_service import AutonomyPermissionService

def stamp():return datetime.now(UTC).isoformat()

class Routines:
    LIMIT=50
    _slot=Lock()
    def __init__(self,path="memory/v9_routines.json"):
        self.store=AtomicJsonStore(path)
    @staticmethod
    def default():return {"schema_version":1,"items":[]}
    @staticmethod
    def check_ids(ids):
        if not isinstance(ids,list) or not 1<=len(ids)<=6 or any(not isinstance(k,str) or k not in CHECKS for k in ids) or len(set(ids))!=len(ids):
            raise ValueError("Choose distinct built-in checks")
        return list(ids)
    @classmethod
    def validate(cls,data):
        if not isinstance(data,dict) or set(data)!={"schema_version","items"} or type(data["schema_version"]) is not int or data["schema_version"]!=1 or not isinstance(data["items"],list) or len(data["items"])>cls.LIMIT:
            raise PersistenceIntegrityError("Invalid routine store")
        seen=set()
        try:
            for r in data["items"]:
                if set(r)!={"id","title","due_at","checks","results","state","revision","updated_at","interruptions"} or str(UUID(r["id"]))!=r["id"] or r["id"] in seen:raise ValueError()
                seen.add(r["id"])
                if PersonalMemory.clean(r["title"],160)!=r["title"]:raise ValueError()
                CalendarService._date(r["due_at"]);CalendarService._date(r["updated_at"])
                checks=cls.check_ids(r["checks"]);results=r["results"]
                if not isinstance(results,list) or len(results)>len(checks):raise ValueError()
                for i,receipt in enumerate(results):
                    if set(receipt)!={"id","status","duration_ms"} or receipt["id"]!=checks[i] or receipt["status"] not in {"passed","failed"}:raise ValueError()
                    duration=receipt["duration_ms"]
                    if type(duration) not in {int,float} or not isfinite(duration) or duration<0:raise ValueError()
                    if receipt["status"]=="failed" and i!=len(results)-1:raise ValueError()
                state=r["state"]
                if state not in {"scheduled","ready","running","paused","failed","completed","cancelled"} or type(r["revision"]) is not int or r["revision"]<1 or type(r["interruptions"]) is not int or r["interruptions"]<0:raise ValueError()
                failed=bool(results) and results[-1]["status"]=="failed"
                if state=="failed" and not failed:raise ValueError()
                if failed and state!="failed":raise ValueError()
                if state=="completed" and (len(results)!=len(checks) or failed):raise ValueError()
                if state in {"scheduled","ready","running","paused"} and len(results)>=len(checks):raise ValueError()
                if state=="scheduled" and results:raise ValueError()
        except (TypeError,ValueError,KeyError,AttributeError) as e:
            raise PersistenceIntegrityError("Invalid routine record") from e
        return data["items"]
    def list(self):
        rows=self.validate(self.store.read(self.default()))
        now=datetime.now(UTC)
        return {"items":[{**r,"due":CalendarService._date(r["due_at"])<=now,"next_check":r["checks"][len(r["results"])] if len(r["results"])<len(r["checks"]) and r["state"] not in {"cancelled","failed"} else None} for r in rows],
                "scope":"Saved schedule only. Checks run on explicit request, one step at a time, never in the background."}
    def create(self,title,due_at,checks):
        title=PersonalMemory.clean(title,160);due=CalendarService._date(due_at).isoformat();checks=self.check_ids(checks)
        def mutate(data):
            rows=self.validate(data)
            if len(rows)>=self.LIMIT:raise ValueError("Routine capacity reached")
            row={"id":str(uuid4()),"title":title,"due_at":due,"checks":checks,"results":[],"state":"scheduled","revision":1,"updated_at":stamp(),"interruptions":0}
            rows.append(row);self.validate(data);return deepcopy(row)
        return self.store.update(mutate,self.default())
    @staticmethod
    def _find(rows,identifier,revision):
        row=next((r for r in rows if r["id"]==identifier),None)
        if row is None:raise KeyError("Routine not found")
        if type(revision) is not int or row["revision"]!=revision:raise ValueError("Stale routine; refresh")
        return row
    @staticmethod
    def _touch(row,state):
        row.update(state=state,revision=row["revision"]+1,updated_at=stamp())
    def change(self,identifier,revision,action):
        # Recover only when no execution is active in this process. A crash
        # never implies completion, and only a fixed read-only check can rerun.
        locked=False
        if action=="recover":
            locked=self._slot.acquire(False)
            if not locked:raise ValueError("A routine step is still running")
        try:
            def mutate(data):
                row=self._find(self.validate(data),identifier,revision)
                allowed={"pause":{"scheduled","ready"},"resume":{"paused"},"cancel":{"scheduled","ready","paused"},"recover":{"running"}}
                if action not in allowed or row["state"] not in allowed[action]:raise ValueError("Invalid routine state transition")
                target={"pause":"paused","resume":"ready","cancel":"cancelled","recover":"paused"}[action]
                if action=="recover":row["interruptions"]+=1
                self._touch(row,target);self.validate(data);return deepcopy(row)
            return self.store.update(mutate,self.default())
        finally:
            if locked:self._slot.release()
    def run_next(self,identifier,revision):
        if not self._slot.acquire(False):raise ValueError("Another routine step is running")
        try:
            def start(data):
                row=self._find(self.validate(data),identifier,revision)
                if row["state"] not in {"scheduled","ready"}:raise ValueError("Routine is not ready")
                if CalendarService._date(row["due_at"])>datetime.now(UTC):raise ValueError("Routine is not due")
                AutonomyPermissionService().require_local_level(4 if len(row["checks"])>1 else 3,new_routine=True)
                self._touch(row,"running");self.validate(data);return deepcopy(row)
            active=self.store.update(start,self.default())
            identifier_check=active["checks"][len(active["results"])]
            began=monotonic()
            try:
                result=run_check(identifier_check)
                receipt={"id":identifier_check,"status":"passed" if result.get("status")=="passed" else "failed","duration_ms":result["duration_ms"]}
            except Exception:
                receipt={"id":identifier_check,"status":"failed","duration_ms":round((monotonic()-began)*1000,2)}
            def finish(data):
                row=self._find(self.validate(data),identifier,active["revision"])
                if row["state"]!="running":raise PersistenceIntegrityError("Routine changed unexpectedly")
                row["results"].append(receipt)
                state="failed" if receipt["status"]=="failed" else "completed" if len(row["results"])==len(row["checks"]) else "ready"
                self._touch(row,state);self.validate(data);return deepcopy(row)
            return self.store.update(finish,self.default())
        finally:self._slot.release()
