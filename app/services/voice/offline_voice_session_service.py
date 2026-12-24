"""Opt-in, local speech turns from selected recordings. Never opens a microphone."""
from __future__ import annotations
import io
import re
import time
import wave
from threading import RLock
from uuid import uuid4
from app.services.resources.local_inference_gate import LocalInferenceGate
from app.services.providers.provider_access_policy_service import ProviderAccessPolicyService
from app.services.voice.voice_activity_service import analyze_voice_activity

class OfflineSpeech:
    provider_scope="local"
    _model=None
    _lock=RLock()
    LANGUAGES={"en","hi","ta","es","fr"}
    def recognize(self,content,language):
        if language not in self.LANGUAGES:
            raise ValueError("Unsupported language")
        ProviderAccessPolicyService().authorize(self,"selected local speech recording")
        if not isinstance(content,bytes) or not 44<=len(content)<=2_000_000:
            raise ValueError("Choose a bounded mono PCM WAV")
        try:
            with wave.open(io.BytesIO(content),"rb") as f:
                if f.getnchannels()!=1 or f.getsampwidth()!=2 or f.getframerate()!=16000 or f.getcomptype()!="NONE":
                    raise ValueError("Use mono 16-bit PCM WAV at 16 kHz")
                n=f.getnframes()
                if not 0<n<=320000:raise ValueError("Choose a recording of at most 20 seconds")
                raw=f.readframes(n)
        except (wave.Error,EOFError) as exc:
            raise ValueError("Invalid WAV") from exc
        if len(raw)!=n*2:raise ValueError("Truncated recording")
        activity=analyze_voice_activity(content)
        if activity["speech_candidate_ms"]<100:
            return {"success":True,"text":"","language":language,"speech_present":False,"wake_detected":False,"recorded":False}
        def infer():
            import numpy as np
            from faster_whisper import WhisperModel
            cls=type(self)
            with cls._lock:
                if cls._model is None:
                    cls._model=WhisperModel("tiny",device="cpu",compute_type="int8",cpu_threads=2,local_files_only=True)
                waveform=np.frombuffer(raw,dtype="<i2").astype(np.float32)/32768
                segments,_=cls._model.transcribe(waveform,language=language,beam_size=1,condition_on_previous_text=False,
                    vad_filter=False,without_timestamps=True,temperature=0.0,initial_prompt='Lumira.' if language=='en' else None)
                text=" ".join(s.text.strip() for s in segments).strip()[:4000]
            # Word boundaries and an explicit greeting; never execute an instruction.
            wake=language=="en" and bool(re.search(r"\b(?:hey|hello|hi)\s+lumira\b",text,re.I))
            return {"success":True,"text":text,"language":language,"speech_present":True,"wake_detected":wake,"recorded":False}
        return LocalInferenceGate.run("selected_voice_turn","faster_whisper_tiny",infer)

class VoiceSession:
    """One explicitly started, bounded sequence of turns; no automatic action or persistence."""
    _lock=RLock()
    _session=None
    MAX_TURNS=12
    TTL=600
    @classmethod
    def _current(cls):
        if cls._session and time.monotonic()-cls._session["started"]>=cls.TTL:
            cls._session=None
        return cls._session
    @staticmethod
    def _public(row):
        return {"id":row["id"],"language":row["language"],"turns":[dict(t) for t in row["turns"]],"recording":False,
                "scope":"selected recordings only; nothing automatically executed or saved"}
    @classmethod
    def start(cls,language):
        if language not in OfflineSpeech.LANGUAGES:raise ValueError("Unsupported language")
        with cls._lock:
            if cls._current():raise ValueError("Stop the existing session first")
            row={"id":str(uuid4()),"language":language,"turns":[],"started":time.monotonic(),"busy":False}
            cls._session=row
            return cls._public(row)
    @classmethod
    def get(cls,identifier):
        with cls._lock:
            row=cls._current()
            if row is None or row["id"]!=identifier:raise KeyError("Voice session not found")
            return cls._public(row)
    @classmethod
    def stop(cls,identifier):
        with cls._lock:
            row=cls._current()
            if row is None or row["id"]!=identifier:raise KeyError("Voice session not found")
            cls._session=None
            return {"success":True,"stopped":True}
    @staticmethod
    def reply(row,result):
        text=result["text"]
        if row["language"]=="en":
            if re.search(r"\brepeat\b",text,re.I):
                return "Previous recording: "+row["turns"][-1]["text"] if row["turns"] else "There is no previous recording in this session."
            if result["wake_detected"]:
                return "Hello. Your local voice session is ready for a selected recording."
        return "Recording transcribed. Review the text; no command was executed."
    @classmethod
    def turn(cls,identifier,content):
        with cls._lock:
            row=cls._current()
            if row is None or row["id"]!=identifier:raise KeyError("Voice session not found")
            if row["busy"] or len(row["turns"])>=cls.MAX_TURNS:raise ValueError("Session busy or turn limit reached")
            row["busy"]=True
            language=row["language"]
        try:
            result=OfflineSpeech().recognize(content,language)
            with cls._lock:
                if cls._current() is not row:raise ValueError("Session stopped; result discarded")
                if result["text"]:
                    turn={"number":len(row["turns"])+1,"text":result["text"],"wake_detected":result["wake_detected"],
                          "reply":cls.reply(row,result)}
                    row["turns"].append(turn)
                return {"success":True,"recognition":result,"session":cls._public(row)}
        finally:
            with cls._lock:row["busy"]=False
