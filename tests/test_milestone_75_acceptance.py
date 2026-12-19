import io
import os
import struct
import subprocess
import time
import wave
import zlib
from fastapi.testclient import TestClient
import pytest
from app.main import app
from app.agents.agent_manager import AgentManager
from app.services.resources.resource_budget_service import ResourceBudgetService
from app.services.personal.local_workbench_service import DiagnosticJobs
from app.services.personal.diagnostic_recovery_service import DiagnosticRecovery

def test_png_and_real_encoded_video(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    payload={"scene":"orbit","palette":"ocean"}
    a=c.post("/milestone-studio/image",json=payload)
    assert a.status_code==200,a.text
    record=a.json()["artifact"]
    content=c.get("/artifacts/"+record["artifact_id"]+"/content").content
    assert content[:8]==b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II",content[16:24])==(640,360)
    other=c.post("/milestone-studio/image",json={**payload,"palette":"forest"}).json()["artifact"]
    assert c.get("/artifacts/"+other["artifact_id"]+"/content").content!=content
    assert c.post("/milestone-studio/image",json={**payload,"scene":"invalid"}).status_code==422
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    v=c.post("/milestone-studio/video",json={**payload,"seconds":1})
    assert v.status_code==200,v.text
    binary=c.get("/artifacts/"+v.json()["artifact"]["artifact_id"]+"/content").content
    assert binary[4:8]==b"ftyp"
    import imageio_ffmpeg
    decoded=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-i","pipe:0","-f","rawvideo","-pix_fmt","rgb24","pipe:1"],input=binary,capture_output=True,timeout=30)
    assert decoded.returncode==0,decoded.stderr
    frame=320*180*3
    assert len(decoded.stdout)==12*frame
    assert decoded.stdout[:frame]!=decoded.stdout[frame:2*frame]

def make_wav(samples,rate=16000):
    output=io.BytesIO()
    with wave.open(output,"wb") as w:
        w.setnchannels(1);w.setsampwidth(2);w.setframerate(rate);w.writeframes(samples)
    return output.getvalue()

def test_vad_silence_invalid_and_real_speech(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    endpoint="/milestone-studio/voice-activity"
    silent=make_wav(bytes(32000))
    def send(b):return c.post(endpoint,files={"audio":("fixture.wav",b,"audio/wav")})
    result=send(silent)
    assert result.status_code==200,result.text
    assert result.json()["speech_candidate_ms"]==0
    assert send(b"not a valid file").status_code==422
    assert send(make_wav(bytes(44100),22050)).status_code==422
    if os.name=="nt":
        import imageio_ffmpeg
        from app.services.providers.windows_sapi_speech_provider import WindowsSapiSpeechProvider
        wav=WindowsSapiSpeechProvider().synthesize("A study plan helps us review mathematics and science.","en")["content"]
        converted=subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-hide_banner","-loglevel","error","-i","pipe:0","-ar","16000","-ac","1","-f","s16le","pipe:1"],input=wav,capture_output=True,timeout=30,check=True).stdout
        recording=make_wav(bytes(32000)+converted+bytes(32000))
        speech=send(recording)
        assert speech.status_code==200,speech.text
        assert 200<speech.json()["speech_candidate_ms"]<speech.json()["duration_ms"]
        assert speech.json()["speech_candidate_segments"][0]["start_ms"]>=900

def test_checkpoint_retry_survives_lost_worker_registry(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ResourceBudgetService,"execution_guidance",lambda self:{"resource_pressure":"normal"})
    c=TestClient(app)
    source="import math\nimport math\n"
    row=c.post("/milestone-studio/checkpoints",json={"source":source}).json()["checkpoint"]
    url="/milestone-studio/checkpoints/"+row["id"]
    assert c.post(url+"/run",json={"source":source,"confirmed":False}).status_code==409
    assert c.post(url+"/run",json={"source":"different","confirmed":True}).status_code==422
    started=c.post(url+"/run",json={"source":source,"confirmed":True})
    assert started.status_code==200,started.text
    job_id=started.json()["job"]["id"]
    deadline=time.monotonic()+20
    while DiagnosticJobs.get(job_id)["state"]=="running" and time.monotonic()<deadline:time.sleep(.1)
    assert DiagnosticJobs.get(job_id)["state"]=="completed"
    # Simulate a backend restart after the worker was reaped but before checkpoint status was refreshed.
    with DiagnosticJobs._lock:DiagnosticJobs._jobs.pop(job_id)
    assert DiagnosticRecovery().list()[0]["state"]=="interrupted"
    assert "import math" not in DiagnosticRecovery().store.path.read_text()
    retry=c.post(url+"/run",json={"source":source,"confirmed":True})
    assert retry.status_code==200,retry.text
    deadline=time.monotonic()+20
    result=c.get(url).json()
    while result["checkpoint"]["state"]=="running" and time.monotonic()<deadline:
        time.sleep(.1);result=c.get(url).json()
    assert result["checkpoint"]["state"]=="completed",result
    assert result["checkpoint"]["attempts"]==2
    assert result["job"]["result"]["executed"] is False
    assert c.post(url+"/run",json={"source":source,"confirmed":True}).status_code==422

def test_applied_agent_plan_real_dispatch_and_confirmation(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    manager=AgentManager()
    for i in range(3):
        assert manager.run("planner_agent","Plan the implementation steps for a Python FastAPI study notes project")["success"]
        assert manager.run("research_agent","Research local workspace documents")["success"]
    tasks=[{"agent":"planner_agent","task":"Plan the implementation steps for a Python FastAPI study notes project"},{"agent":"research_agent","task":"Research local workspace documents"}]
    plan=c.post("/local-operations/agent-plan",json={"tasks":tasks,"independent":True}).json()
    assert plan["state"]=="preview"
    payload={"tasks":tasks,"independent":True,"confirmed":True,"order":plan["order"]}
    endpoint="/local-operations/agent-plan/execute"
    assert c.post(endpoint,json={**payload,"confirmed":False}).status_code==409
    assert c.post(endpoint,json={**payload,"order":list(reversed(plan["order"]))}).status_code==409
    executed=c.post(endpoint,json=payload)
    assert executed.status_code==200,executed.text
    result=executed.json()
    assert result["success"] and result["executed"] and not result["policy_changed"],result
    assert [x["agent"] for x in result["results"]]==[tasks[i]["agent"] for i in plan["order"]]
    assert all(x["result"]["outcome_review_storage"]=="stored" for x in result["results"])
