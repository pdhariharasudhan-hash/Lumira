"""Real local speech model and same-machine device acceptance."""
import ctypes
import io
import json
import os
from pathlib import Path
import subprocess
import wave
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.voice.offline_voice_session_service import OfflineSpeech, VoiceSession
from app.services.devices.device_gateway_service import DeviceGatewayService

def pcm_wav(raw, rate=16000):
    output=io.BytesIO()
    with wave.open(output,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(raw)
    return output.getvalue()

def resample(wav):
    import imageio_ffmpeg
    result=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-i","pipe:0","-ar","16000","-ac","1","-f","s16le","pipe:1"],input=wav,capture_output=True,timeout=20,check=True)
    return pcm_wav(result.stdout)

def synthetic(text,language):
    if language=="en" and os.name=="nt":
        from app.services.providers.windows_sapi_speech_provider import WindowsSapiSpeechProvider
        return resample(WindowsSapiSpeechProvider().synthesize(text,"en")["content"])
    import espeakng_loader
    data=Path(espeakng_loader.get_data_path())
    lib=ctypes.CDLL(str(espeakng_loader.get_library_path()))
    lib.espeak_Initialize.argtypes=[ctypes.c_int,ctypes.c_int,ctypes.c_char_p,ctypes.c_int]
    lib.espeak_Initialize.restype=ctypes.c_int
    rate=lib.espeak_Initialize(2,0,os.fsencode(data.parent),0)
    assert rate>0
    parts=[]
    callback_type=ctypes.CFUNCTYPE(ctypes.c_int,ctypes.POINTER(ctypes.c_short),ctypes.c_int,ctypes.c_void_p)
    @callback_type
    def callback(samples,n,events):
        if samples and n>0:parts.append(ctypes.string_at(samples,n*2))
        return 0
    lib.espeak_SetSynthCallback.argtypes=[callback_type]
    lib.espeak_SetSynthCallback(callback)
    lib.espeak_SetVoiceByName.argtypes=[ctypes.c_char_p]
    assert lib.espeak_SetVoiceByName(language.encode("ascii"))==0
    lib.espeak_Synth.argtypes=[ctypes.c_void_p,ctypes.c_size_t,ctypes.c_uint,ctypes.c_int,ctypes.c_uint,ctypes.c_uint,ctypes.c_void_p,ctypes.c_void_p]
    buf=ctypes.create_string_buffer(text.encode("utf-8"))
    try:
        assert lib.espeak_Synth(buf,len(buf),0,1,0,1,None,None)==0
        assert lib.espeak_Synchronize()==0
        assert parts
        return resample(pcm_wav(b"".join(parts),rate))
    finally:lib.espeak_Terminate()

def test_real_multilingual_wake_and_repeated_turns(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    # Small fixture, real cached model; no download or simulated recognition.
    guidance=ResourceBudgetService().execution_guidance()
    if guidance["resource_pressure"]=="critical":pytest.skip("Not enough RAM for model test")
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{**guidance,"resource_pressure":"normal"})
    c=TestClient(app)
    wake=synthetic("Hello Lumira. Please help me study mathematics.","en")
    other=synthetic("Today we study mathematics and science.","en")
    spanish=synthetic("Hola buenos dias. Estamos estudiando matematicas y ciencias.","es")
    def send(path,data,language=None,confirmed=True):
        fields={"confirmed":str(confirmed).lower()}
        if language:fields["language"]=language
        return c.post(path,data=fields,files={"audio":("fixture.wav",data,"audio/wav")})
    path="/local-voice-device/recognize"
    assert send(path,wake,"en",False).status_code==409
    assert send(path,pcm_wav(bytes(32000)),"en").json()["wake_detected"] is False
    recognized=send(path,wake,"en")
    assert recognized.status_code==200,recognized.text
    print("WAKE_FIXTURE",recognized.json(),flush=True)
    assert recognized.json()["wake_detected"] is True
    negative=send(path,other,"en")
    assert negative.status_code==200 and negative.json()["wake_detected"] is False
    assert "mathematics" in negative.json()["text"].lower() or "math" in negative.json()["text"].lower()
    result=send(path,spanish,"es")
    assert result.status_code==200,result.text
    print("SPANISH_FIXTURE",result.json(),flush=True)
    assert "hola" in result.json()["text"].lower() or "matem" in result.json()["text"].lower()
    session=c.post("/local-voice-device/sessions",json={"language":"en","confirmed":True}).json()["session"]
    endpoint="/local-voice-device/sessions/"+session["id"]
    try:
        assert send(endpoint+"/turn",other,confirmed=False).status_code==409
        assert send(endpoint+"/turn",other).json()["session"]["turns"][0]["number"]==1
        repeated=send(endpoint+"/turn",synthetic("Repeat the previous note.","en"))
        assert repeated.status_code==200,repeated.text
        turns=repeated.json()["session"]["turns"]
        assert turns[1]["number"]==2
        assert turns[1]["reply"]=="Previous recording: "+turns[0]["text"]
        assert len(c.get(endpoint).json()["session"]["turns"])==2
    finally:
        assert c.post(endpoint+"/stop",json={"confirmed":True}).json()["stopped"]
    assert c.get(endpoint).status_code==404
    assert send(endpoint+"/turn",other).status_code==404
    OfflineSpeech._model=None

def test_real_loopback_laptop_metrics_and_software_indicator(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    base="/local-voice-device/device/"
    assert c.post(base+"read",json={"confirmed":False}).status_code==409
    r=c.post(base+"read",json={"confirmed":True})
    assert r.status_code==200,r.text
    result=r.json()
    assert result["device_type"]=="laptop" and result["transport"]=="authenticated_loopback_http"
    assert 0<=result["telemetry"]["memory_used_percent"]<=100
    assert result["indicator"]=="idle" and not result["physical_actuation"]
    assert c.post(base+"rule",json={"confirmed":True,"threshold":0}).status_code==422
    for threshold in (1,100):
        response=c.post(base+"rule",json={"confirmed":True,"threshold":threshold})
        assert response.status_code==200,response.text
        value=response.json()
        assert value["indicator"]==("attention" if value["telemetry"]["memory_used_percent"]>=threshold else "normal")
        assert not value["physical_actuation"]
    messages=DeviceGatewayService().list_messages()
    assert len(messages)==3 and all(x["device_type"]=="laptop" for x in messages)
