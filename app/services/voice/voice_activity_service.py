"""Explicit uploaded PCM WAV speech activity; no microphone or identity recognition."""
from io import BytesIO
import wave

def analyze_voice_activity(content):
    if not isinstance(content,bytes) or not 44<=len(content)<=6_000_000:
        raise ValueError("Provide a bounded PCM WAV recording")
    import webrtcvad
    try:
        with wave.open(BytesIO(content),"rb") as audio:
            rate=audio.getframerate()
            count=audio.getnframes()
            if audio.getnchannels()!=1 or audio.getsampwidth()!=2 or rate not in (8000,16000,32000,48000) or audio.getcomptype()!="NONE":
                raise ValueError("Use mono 16-bit PCM WAV at 8, 16, 32 or 48 kHz")
            if not 0<count<=rate*60:
                raise ValueError("Recording duration must be 0 to 60 seconds")
            raw=audio.readframes(count)
    except (wave.Error,EOFError) as exc:
        raise ValueError("Invalid WAV recording") from exc
    if len(raw)!=count*2:
        raise ValueError("Truncated recording")
    detector=webrtcvad.Vad(2)
    stride=rate*20//1000*2
    flags=[detector.is_speech(raw[i:i+stride],rate) for i in range(0,len(raw)-stride+1,stride)]
    segments=[]
    start=None
    for i,flag in enumerate(flags+[False]):
        if flag and start is None:
            start=i
        elif not flag and start is not None:
            if i-start>=3:
                segments.append({"start_ms":start*20,"end_ms":i*20})
            start=None
    return {"success":True,"duration_ms":round(count/rate*1000),"analyzed_ms":len(flags)*20,
            "speech_candidate_segments":segments,"speech_candidate_ms":sum(s["end_ms"]-s["start_ms"] for s in segments),
            "scope":"WebRTC VAD estimates speech presence only; no transcription, speaker identification, storage or microphone activation"}
