from io import BytesIO
import os
import wave
import zipfile

import pytest
from fastapi.testclient import TestClient
from app.services.artifacts.artifact_manager_service import ArtifactManagerService
from app.services.creator.local_media_service import LocalMediaService
from app.services.providers.provider_registry import ProviderRegistry


def read_content(client, result):
    assert result["success"] is True
    identifier = result["artifact"]["artifact_id"]
    response = client.get("/artifacts/" + identifier + "/content")
    assert response.status_code == 200
    assert ArtifactManagerService().verify_artifact_content(identifier)["success"] is True
    return response.content


def test_actual_local_sound_music_and_mesh_artifacts(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    sound = client.post("/creator/local-sound", json={"style":"soft_chime","duration_seconds":2})
    assert sound.status_code == 200, sound.text
    with wave.open(BytesIO(read_content(client, sound.json()))) as wav:
        assert wav.getnframes() == 44100 and wav.getframerate() == 22050
        samples = wav.readframes(wav.getnframes())
        assert any(samples)
    melody = client.post("/creator/local-music", json={"style":"gentle","tempo":120,"repeats":2})
    assert melody.status_code == 200, melody.text
    data = melody.json()
    assert data["notes"] == list(LocalMediaService.MELODIES["gentle"]) * 2
    with wave.open(BytesIO(read_content(client, data))) as wav:
        assert wav.getnframes() == 176400
        assert any(wav.readframes(wav.getnframes()))
    for shape, counts in (("cube",(8,6)),("pyramid",(5,5)),("triangular_prism",(6,5))):
        response = client.post("/creator/local-model", json={"shape":shape,"size":3})
        assert response.status_code == 200, response.text
        model = response.json()
        obj = read_content(client, model).decode()
        vertices = [line for line in obj.splitlines() if line.startswith("v ")]
        faces = [line for line in obj.splitlines() if line.startswith("f ")]
        assert (len(vertices), len(faces)) == counts
        assert all(1 <= int(n) <= counts[0] for face in faces for n in face.split()[1:])
        assert max(float(n) for vertex in vertices for n in vertex.split()[1:]) == 3
    assert client.post("/creator/local-sound", json={"style":"soft_chime","duration_seconds":True}).status_code == 422
    assert client.post("/creator/local-music", json={"style":"gentle","tempo":500,"repeats":1}).status_code == 422
    assert client.post("/creator/local-model", json={"shape":"unknown","size":3}).status_code == 422


@pytest.mark.skipif(os.name != "nt", reason="Actual Windows SAPI host acceptance")
def test_real_windows_speech_output_and_creator_narration(tmp_path, monkeypatch):
    from app.main import app
    from app.services.providers.windows_sapi_speech_provider import WindowsSapiSpeechProvider
    monkeypatch.chdir(tmp_path)
    old = ProviderRegistry.get("speech_synthesis")
    ProviderRegistry.register("speech_synthesis", WindowsSapiSpeechProvider())
    try:
        client = TestClient(app)
        response = client.post("/voice/playback", json={"text":"Welcome to the study planner.","language":"en"})
        assert response.status_code == 200, response.text
        assert response.json()["artifact"]["source"] == "speech_playback"
        with wave.open(BytesIO(read_content(client, response.json()))) as wav:
            assert wav.getnframes() > 1000 and any(wav.readframes(wav.getnframes()))
        creator = client.post("/creator/audio", json={"text":"Create a short study reminder.","language":"en"})
        assert creator.status_code == 200, creator.text
        with wave.open(BytesIO(read_content(client, creator.json()))) as wav:
            assert wav.getnframes() > 1000 and any(wav.readframes(wav.getnframes()))
    finally:
        if old is None:
            ProviderRegistry.unregister("speech_synthesis")
        else:
            ProviderRegistry.register("speech_synthesis", old)


def test_project_export_preserves_exact_source_and_excludes_private_files(tmp_path, monkeypatch):
    from app.main import app
    monkeypatch.chdir(tmp_path)
    folder = tmp_path / "generated" / "study" / "v1"
    folder.mkdir(parents=True)
    expected = b"# Study planner\r\nLocal notes\r\n"
    (folder / "README.md").write_bytes(expected)
    (folder / "credentials.json").write_text("synthetic fixture", encoding="utf-8")
    (folder / ".env").write_text("synthetic fixture", encoding="utf-8")
    (folder / "private.txt").write_text("password: SYNTHETIC_NOT_REAL", encoding="utf-8")
    (folder / "binary.bin").write_bytes(b"\x00\xff")
    client = TestClient(app)
    response = client.post("/projects/study/v1/export-text")
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["source_modified"] is False and result["files"] == ["README.md"]
    with zipfile.ZipFile(BytesIO(read_content(client, result))) as archive:
        assert archive.namelist() == ["README.md"]
        assert archive.read("README.md") == expected
    assert (folder / "README.md").read_bytes() == expected
    assert (folder / "credentials.json").read_text(encoding="utf-8") == "synthetic fixture"
    assert client.post("/projects/study/v99/export-text").status_code == 404
