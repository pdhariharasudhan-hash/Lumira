"""One visible, user-started companion process; no access to unrelated apps."""
from __future__ import annotations
import json
import os
from pathlib import Path
import queue
import subprocess
import sys
import threading
from uuid import uuid4

class Companion:
    _lock=threading.RLock()
    _session=None
    MAX_TEXT=8000
    @classmethod
    def _stop(cls,session):
        proc=session["process"]
        if proc.stdin:
            proc.stdin.close()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate()
            proc.wait(timeout=3)
        if proc.stdout:
            proc.stdout.close()
        cls._session=None
    @staticmethod
    def _read(proc,output):
        try:
            while True:
                line=proc.stdout.readline(131073)
                if not line or len(line)>131072: break
                output.put(json.loads(line.decode("ascii")),timeout=2)
        except (OSError,ValueError,UnicodeError,queue.Full):
            pass
        finally:
            try: output.put_nowait(None)
            except queue.Full: pass
    @classmethod
    def start(cls):
        if os.name!="nt":
            raise ValueError("Windows companion requires a Windows desktop")
        with cls._lock:
            if cls._session:
                if cls._session["process"].poll() is None:
                    raise ValueError("A companion is already open")
                cls._stop(cls._session)
            proc=subprocess.Popen([sys._base_executable,"-I","-u",str(Path(__file__).with_name("companion_worker.py").resolve())],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,shell=False,
                creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            session={"id":str(uuid4()),"process":proc,"output":queue.Queue(maxsize=2)}
            cls._session=session
            threading.Thread(target=cls._read,args=(proc,session["output"]),daemon=True).start()
            try:
                reply=session["output"].get(timeout=15)
                if not isinstance(reply,dict) or reply.get("id")!="ready" or reply.get("pid")!=proc.pid or reply.get("success") is not True or not reply.get("view",{}).get("visible"):
                    raise ValueError("Visible companion startup not confirmed")
                return {"success":True,"session_id":session["id"],"pid":proc.pid,"view":reply["view"]}
            except (queue.Empty,ValueError):
                cls._stop(session)
                raise ValueError("Visible companion unavailable")
    @classmethod
    def _get(cls,identifier):
        session=cls._session
        if session is None or session["id"]!=identifier:
            raise KeyError("Owned companion not found")
        if session["process"].poll() is not None:
            cls._stop(session)
            raise KeyError("Companion closed")
        return session
    @classmethod
    def _send(cls,session,action,text=None):
        identifier=str(uuid4())
        cmd={"id":identifier,"action":action}
        if text is not None: cmd["text"]=text
        proc=session["process"]
        try:
            proc.stdin.write((json.dumps(cmd,ensure_ascii=True)+"\n").encode("ascii"))
            proc.stdin.flush()
            reply=session["output"].get(timeout=8)
            if not isinstance(reply,dict) or reply.get("id")!=identifier:
                raise OSError("Companion response missing")
        except (OSError,ValueError,queue.Empty):
            cls._stop(session)
            raise ValueError("Companion disconnected; only the owned window was closed")
        if reply.get("success") is not True:
            raise ValueError("Companion rejected operation")
        return reply["view"]
    @classmethod
    def current(cls):
        with cls._lock:
            if cls._session is None:
                return {"success":True,"session_id":None,"view":None}
            if cls._session["process"].poll() is not None:
                cls._stop(cls._session)
                return {"success":True,"session_id":None,"view":None}
            session=cls._session
            return {"success":True,"session_id":session["id"],"view":cls._send(session,"observe")}
    @classmethod
    def observe(cls,identifier):
        with cls._lock:
            return {"success":True,"view":cls._send(cls._get(identifier),"observe")}
    @classmethod
    def interact(cls,identifier,action,text=None):
        cls.validate_step({"action":action,**({"text":text} if text is not None else {})},interaction=True)
        with cls._lock:
            return {"success":True,"view":cls._send(cls._get(identifier),action,text)}
    @classmethod
    def set_power_indicator(cls,identifier,indicator):
        if indicator not in {"attention","normal"}:raise ValueError("Invalid indicator")
        with cls._lock:
            return cls._send(cls._get(identifier),"power_indicator",indicator)
    @classmethod
    def close(cls,identifier):
        with cls._lock:
            session=cls._get(identifier)
            try:
                cls._send(session,"close")
            finally:
                if cls._session is session: cls._stop(session)
            return {"success":True,"closed":True}
    @classmethod
    def validate_step(cls,step,interaction=False):
        if not isinstance(step,dict): raise ValueError("Invalid step")
        action=step.get("action")
        if action in ("set","append","assert_text") and (not interaction or action!="assert_text"):
            if set(step)!={"action","text"} or not isinstance(step["text"],str) or len(step["text"])>cls.MAX_TEXT:
                raise ValueError("Invalid notes text")
        elif action=="count":
            if set(step)!={"action"}: raise ValueError("Unexpected fields")
        elif action=="assert_word_count" and not interaction:
            if set(step)!={"action","expected"} or type(step["expected"]) is not int or not 0<=step["expected"]<=cls.MAX_TEXT:
                raise ValueError("Invalid expected word count")
        else: raise ValueError("Unsupported companion action")
    @classmethod
    def automate(cls,identifier,steps):
        if not isinstance(steps,list) or not 1<=len(steps)<=8:
            raise ValueError("Choose 1 to 8 steps")
        for step in steps: cls.validate_step(step)
        with cls._lock:
            session=cls._get(identifier)
            # Validate projected capacity before any mutation.
            preview=cls._send(session,"observe")
            projected=preview["text"]
            for step in steps:
                if step["action"]=="set": projected=step["text"]
                if step["action"]=="append": projected+=step["text"]
                if len(projected)>cls.MAX_TEXT: raise ValueError("Projected notes exceed limit")
            results=[]
            for i,step in enumerate(steps):
                action=step["action"]
                if action.startswith("assert_"):
                    view=cls._send(session,"observe")
                    passed=(view["text"]==step["text"] if action=="assert_text" else view["word_count"]==step["expected"])
                else:
                    view=cls._send(session,action,step.get("text"))
                    passed=True
                results.append({"index":i,"action":action,"passed":passed})
                if not passed:
                    return {"success":False,"state":"assertion_failed","results":results,"remaining":len(steps)-i-1,"view":view}
            return {"success":True,"state":"completed","results":results,"remaining":0,"view":view}
