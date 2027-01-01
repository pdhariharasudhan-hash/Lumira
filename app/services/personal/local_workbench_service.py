"""Local workbench tools. No external email, arbitrary command execution or passive capture."""
from __future__ import annotations

import ast
import hashlib
import json
import multiprocessing
import re
import threading
import time
from datetime import UTC, datetime
from email import policy
from email.message import EmailMessage
from email.parser import Parser
from pathlib import Path
from uuid import uuid4

from app.services.persistence.atomic_json_store import AtomicJsonStore, PersistenceIntegrityError
from app.services.sessions.session_manager_service import redact_sensitive_text


def clean(value, limit, *, empty=False):
    if not isinstance(value, str) or len(value) > limit or (not empty and not value.strip()):
        raise ValueError("Invalid text")
    result = redact_sensitive_text(value.strip())
    if len(result) > limit:
        raise ValueError("Text exceeds the limit after redaction")
    return result


def analyze_python(source):
    """Analyze Python as data only. Never import or execute submitted source."""
    if not isinstance(source, str) or not source.strip() or len(source) > 24000:
        raise ValueError("Enter 1 to 24000 characters of Python")
    try:
        tree = ast.parse(source)
        compile(tree, '<static-review>', 'exec')
    except (SyntaxError, ValueError, RecursionError) as exc:
        return {"valid": False, "findings": [{"kind": "syntax", "line": getattr(exc, "lineno", None),
                "message": "Python syntax could not be parsed. Check the indicated line."}],
                "proposed_source": None, "executed": False}
    findings = []
    redundant = set()
    lines = source.splitlines(keepends=True)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defaults = [*node.args.defaults, *node.args.kw_defaults]
            if any(isinstance(x, (ast.List, ast.Dict, ast.Set)) for x in defaults):
                findings.append({"kind":"correctness","line":node.lineno,
                    "message":"Mutable default argument: consider None and initialize inside the function."})
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            findings.append({"kind":"correctness","line":node.lineno,
                "message":"Bare except catches system-exit and interruption exceptions. Consider a specific exception."})
        if isinstance(node, ast.Compare) and any(isinstance(op, (ast.In, ast.NotIn)) for op in node.ops):
            if any(isinstance(c, (ast.List, ast.Tuple)) and len(c.elts) >= 8 and all(isinstance(x, ast.Constant) and isinstance(x.value, (str, int)) for x in c.elts) for c in node.comparators):
                findings.append({"kind":"optimization","line":node.lineno,
                    "message":"Repeated membership checks against a large literal sequence may benefit from a prebuilt set; review equality semantics first."})
        if isinstance(node, ast.Module):
            for previous, current in zip(node.body, node.body[1:]):
                # Only a reviewable preview of adjacent, identical, single-line
                # imports with no comments or semicolon statements.
                if isinstance(previous, (ast.Import, ast.ImportFrom)) and type(previous) is type(current):
                    if (previous.lineno == previous.end_lineno and current.lineno == current.end_lineno
                        and current.lineno == previous.lineno + 1
                        and ast.dump(previous) == ast.dump(current)
                        and lines[previous.lineno-1].strip() == lines[current.lineno-1].strip()
                        and not any(x in lines[current.lineno-1] for x in ("#", ";"))):
                        redundant.add(current.lineno)
                        findings.append({"kind":"optimization","line":current.lineno,
                            "message":"Adjacent duplicate import. Optional removal preview provided; review import side effects."})
        if len(findings) >= 100:
            break
    preview = "".join(line for number,line in enumerate(lines,1) if number not in redundant) if redundant else None
    if preview is not None:
        try:
            compile(ast.parse(preview), '<static-review-preview>', 'exec')
        except (SyntaxError, ValueError, RecursionError):
            preview = None
    # Do not persist or return credential-like literals in the proposed text.
    if preview is not None and redact_sensitive_text(preview) != preview:
        preview = None
    return {"valid":True,"findings":findings[:100],"proposed_source":preview,
            "executed":False,"basis":"static Python analysis; not a runtime benchmark or proof of correctness"}


def _diagnostic_worker(connection, source):
    try:
        connection.send({"state":"completed","result":analyze_python(source)})
    except BaseException:
        connection.send({"state":"failed","result":None})
    finally:
        connection.close()


class DiagnosticJobs:
    """One owned child process at a time, fixed parser only, bounded lifetime."""
    _lock = threading.RLock()
    _jobs = {}
    MAX_RECORDS = 20
    TIMEOUT = 15

    @classmethod
    def start(cls, source):
        from app.services.resources.resource_budget_service import ResourceBudgetService
        if not isinstance(source,str) or not source.strip() or len(source)>24000:
            raise ValueError("Invalid Python input")
        with cls._lock:
            if any(r["state"] == "running" for r in cls._jobs.values()):
                raise ValueError("A diagnostic job is already running")
            if ResourceBudgetService().execution_guidance().get("resource_pressure") != "normal":
                raise ValueError("Diagnostic job deferred until memory pressure is normal")
            while len(cls._jobs)>=cls.MAX_RECORDS:
                cls._jobs.pop(next(iter(cls._jobs)))
            ctx = multiprocessing.get_context("spawn")
            receiver, sender = ctx.Pipe(duplex=False)
            process = ctx.Process(target=_diagnostic_worker,args=(sender,source),daemon=True)
            identifier = str(uuid4())
            try:
                # Windows AV scanners can briefly deny CreateProcess for a new
                # python child; a short bounded retry rides out the scan window
                # without weakening any safety gate.
                for attempt in range(3):
                    try:
                        process.start()
                        break
                    except PermissionError:
                        if attempt == 2:
                            raise
                        time.sleep(0.2 * (attempt + 1))
            except BaseException:
                receiver.close(); sender.close()
                raise
            sender.close()
            row={"id":identifier,"state":"running","pid":process.pid,"started_at":datetime.now(UTC).isoformat(),
                 "result":None,"process":process,"cancel":False}
            cls._jobs[identifier]=row
            threading.Thread(target=cls._watch,args=(identifier,receiver),daemon=True).start()
            return cls._public(row)

    @classmethod
    def _watch(cls, identifier, receiver):
        with cls._lock:
            row=cls._jobs[identifier]
            process=row["process"]
        state="failed"
        result=None
        deadline=time.monotonic()+cls.TIMEOUT
        try:
            while time.monotonic()<deadline:
                with cls._lock:
                    if row["cancel"]:
                        state="cancelled"
                        break
                if receiver.poll(0.1):
                    try:
                        outcome=receiver.recv()
                        state=outcome["state"]
                        result=outcome["result"]
                    except (EOFError, OSError, KeyError):
                        state="failed"
                    break
                if not process.is_alive():
                    break
            else:
                state="timed_out"
        except (OSError, ValueError):
            state="failed"
        finally:
            receiver.close()
            process.join(0.5)
            if process.is_alive():
                process.terminate()
                process.join(2)
            if process.is_alive():
                process.kill()
                process.join(2)
            with cls._lock:
                if process.is_alive():
                    row.update(state="running",result=None,cleanup_failed=True)
                    return
                if row["cancel"]:
                    state,result="cancelled",None
                row.update(state=state,result=result,finished_at=datetime.now(UTC).isoformat())
                row.pop("process",None)
                process.close()

    @staticmethod
    def _public(row):
        return {k:v for k,v in row.items() if k not in {"process","cancel"}}

    @classmethod
    def get(cls, identifier):
        with cls._lock:
            if identifier not in cls._jobs:
                raise KeyError("Job not found")
            return cls._public(cls._jobs[identifier])

    @classmethod
    def cancel(cls, identifier):
        with cls._lock:
            if identifier not in cls._jobs:
                raise KeyError("Job not found")
            row=cls._jobs[identifier]
            if row["state"]=="running":
                row["cancel"]=True
            return cls._public(row)


class MailStore:
    """Local draft and plain-text correspondence organizer, never sends mail."""
    STATES={"draft","received","archived"}
    def __init__(self,path="memory/local_correspondence.json"):
        self.store=AtomicJsonStore(Path(path))
    @classmethod
    def validate(cls,data):
        if not isinstance(data,list) or len(data)>250:
            raise PersistenceIntegrityError("Invalid correspondence collection")
        seen=set()
        for r in data:
            try:
                if not isinstance(r,dict) or set(r)!={"id","state","from","to","subject","body","created_at"} or r["state"] not in cls.STATES or r["id"] in seen:
                    raise ValueError()
                if not isinstance(r["id"],str) or len(r["id"])!=36:
                    raise ValueError()
                seen.add(r["id"])
                for key,limit in (("from",320),("to",320),("subject",300),("body",12000)):
                    if not isinstance(r[key],str) or len(r[key])>limit or (key!="body" and any(x in r[key] for x in ("\r","\n","\x00"))):
                        raise ValueError()
                if datetime.fromisoformat(r["created_at"]).utcoffset() is None:
                    raise ValueError()
            except (TypeError,ValueError,KeyError,AttributeError) as e:
                raise PersistenceIntegrityError("Invalid correspondence record") from e
        return data
    def _save(self,state,sender,recipient,subject,body,identifier=None):
        def header(value,limit):
            value=clean(value,limit,empty=True)
            if any(x in value for x in ("\r","\n","\x00")):
                raise ValueError("Single-line headers only")
            return value
        row={"id":str(uuid4()),"state":state,"from":header(sender,320),"to":header(recipient,320),
             "subject":header(subject,300),"body":clean(body,12000,empty=True),"created_at":datetime.now(UTC).isoformat()}
        def update(data):
            self.validate(data)
            if identifier:
                previous=next((r for r in data if r["id"]==identifier),None)
                if previous is None:
                    raise KeyError("Draft not found")
                if previous["state"]!="draft":
                    raise ValueError("Only drafts can be edited")
                row.update(id=identifier,created_at=previous["created_at"])
                data[data.index(previous)]=row
            else:
                if len(data)>=250:
                    raise ValueError("Correspondence capacity reached")
                data.append(row)
            self.validate(data)
            return row
        return self.store.update(update,[])
    def draft(self,recipient,subject,body,identifier=None):
        return self._save("draft","",recipient,subject,body,identifier)
    def import_text(self,raw):
        if not isinstance(raw,str) or not raw.strip() or len(raw)>24000:
            raise ValueError("Invalid plain-text email")
        message=Parser(policy=policy.default).parsestr(raw)
        if message.is_multipart() or message.get_content_type()!="text/plain" or message.get_content_disposition() is not None:
            raise ValueError("Only single-part plain-text emails without attachments are supported")
        return self._save("received",str(message.get("From","")),str(message.get("To","")),
                          str(message.get("Subject","")),message.get_content())
    def list(self,query=""):
        query=clean(query,500,empty=True).casefold()
        return [r for r in reversed(self.validate(self.store.read([]))) if not query or query in " ".join(r[k] for k in ("from","to","subject","body")).casefold()]
    def archive(self,identifier):
        def update(data):
            for row in self.validate(data):
                if row["id"]==identifier:
                    row["state"]="archived"
                    return row
            raise KeyError("Message not found")
        return self.store.update(update,[])
    def export(self,identifier):
        row=next((r for r in self.list() if r["id"]==identifier),None)
        if row is None:
            raise KeyError("Message not found")
        message=EmailMessage(policy=policy.SMTP)
        for header,key in (("From","from"),("To","to"),("Subject","subject")):
            if row[key]:
                message[header]=row[key]
        message.set_content(row["body"])
        return message.as_string()


class LearnedPlaybooks:
    """Acquire reusable, user-reviewed procedures from completed local workflows."""
    def __init__(self,path="memory/learned_playbooks.json"):
        self.store=AtomicJsonStore(Path(path))
    @staticmethod
    def validate(data):
        if not isinstance(data,list) or len(data)>100:
            raise PersistenceIntegrityError("Invalid playbook collection")
        ids=set()
        for r in data:
            try:
                if (not isinstance(r,dict) or set(r)!={"id","title","source_id","fingerprint","steps","active","created_at"}
                    or not isinstance(r["id"],str) or r["id"] in ids or type(r["active"]) is not bool
                    or not isinstance(r["title"],str) or not 1<=len(r["title"])<=200
                    or not isinstance(r["source_id"],str) or not isinstance(r["fingerprint"],str) or len(r["fingerprint"])!=64
                    or not isinstance(r["steps"],list) or not 1<=len(r["steps"])<=20
                    or any(not isinstance(x,str) or not 1<=len(x)<=500 for x in r["steps"])):
                    raise ValueError()
                ids.add(r["id"])
                if datetime.fromisoformat(r["created_at"]).utcoffset() is None:
                    raise ValueError()
            except (ValueError,TypeError,KeyError,AttributeError) as exc:
                raise PersistenceIntegrityError("Invalid playbook") from exc
        return data
    @staticmethod
    def evidence(workflow_id):
        from app.services.work_items.work_item_service import WorkItemService
        w=WorkItemService().get_workflow(workflow_id)
        if not w or w["status"]!="completed" or not all(t["status"]=="completed" and isinstance(t.get("result"),str) and t["result"].strip() for t in w["tasks"]):
            raise ValueError("A completed workflow with recorded results is required")
        data=[{k:t[k] for k in ("task_id","title","result","status","updated_at")} for t in w["tasks"]]
        digest=hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        return w,digest
    def acquire(self,workflow_id,title):
        w,digest=self.evidence(workflow_id)
        row={"id":str(uuid4()),"title":clean(title,200),"source_id":workflow_id,"fingerprint":digest,
             "steps":[t["title"] for t in w["tasks"]],"active":True,"created_at":datetime.now(UTC).isoformat()}
        def append(data):
            self.validate(data)
            if len(data)>=100:
                raise ValueError("Playbook capacity reached")
            data.append(row)
            self.validate(data)
            return row
        return self.store.update(append,[])
    def list(self):
        return list(reversed(self.validate(self.store.read([]))))
    def revoke(self,identifier):
        def update(data):
            for r in self.validate(data):
                if r["id"]==identifier:
                    r["active"]=False
                    return r
            raise KeyError("Playbook not found")
        return self.store.update(update,[])
    def reuse(self,identifier):
        from app.services.work_items.work_item_service import WorkItemService
        # Hold the store transaction lock while checking the source and saving a
        # pending plan. No worker is dispatched, and no permission is granted.
        def reuse(data):
            r=next((x for x in self.validate(data) if x["id"]==identifier),None)
            if r is None:
                raise KeyError("Playbook not found")
            if not r["active"]:
                raise ValueError("Playbook revoked")
            w,digest=self.evidence(r["source_id"])
            if digest!=r["fingerprint"] or [t["title"] for t in w["tasks"]]!=r["steps"]:
                raise ValueError("Source changed; acquire a new reviewed playbook")
            return WorkItemService().create_workflow(category="operations",title=r["title"],request="Reuse reviewed playbook "+r["title"],
                tasks=r["steps"],plan_metadata={"playbook_id":identifier,"source_workflow_id":r["source_id"],"execution":"manual_pending"})
        # AtomicJsonStore uses a process-wide reentrant lock for all stores.
        with AtomicJsonStore._lock:
            return reuse(self.store.read([]))


class VoiceConversations:
    """Resume and review saved voice turns; no live microphone activation."""
    @staticmethod
    def list():
        from app.services.sessions.session_manager_service import SessionManagerService
        from app.services.artifacts.artifact_manager_service import ArtifactManagerService
        sessions=SessionManagerService()
        artifacts=ArtifactManagerService()
        out=[]
        for session in sessions.list_sessions(200):
            turns=[]
            for m in session.get("recent_messages",[]):
                v=m.get("metadata",{}).get("voice_capture")
                if not isinstance(v,dict):
                    continue
                audio=v.get("audio_artifact_id")
                record=artifacts.get_artifact(audio) if isinstance(audio,str) else None
                available=bool(record and record.get("type")=="audio" and artifacts.get_artifact_path(audio) is not None)
                turns.append({"id":m["message_id"],"text":m["content"],"created_at":m["created_at"],
                              "audio_artifact_id":audio if available else None,"audio_available":available})
            if turns:
                out.append({"id":session["session_id"],"status":session["status"],"turns":turns})
        return out
    @classmethod
    def change_state(cls,identifier,state):
        from app.services.sessions.session_manager_service import SessionManagerService
        if not any(r["id"]==identifier for r in cls.list()):
            raise KeyError("Voice conversation not found")
        sessions=SessionManagerService()
        if state=="resume":
            return sessions.resume_session(identifier)
        if state=="pause":
            return sessions.pause_session(identifier)
        raise ValueError("Invalid voice session action")
