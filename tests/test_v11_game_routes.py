from fastapi.testclient import TestClient
from app.main import app


def test_project_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = TestClient(app)
    url = "/v9-creation/games"
    track = client.post(url + "/design", json={"instruction": "blue car in a rainy city"}).json()["track"]
    assert track["world"] == "city" and track["weather"] == "rain"
    payload = {"name": "City sprint", "track": track, "confirmed": False}
    assert client.post(url, json=payload).status_code == 409
    assert client.get(url).json()["items"] == []
    saved = client.post(url, json={**payload, "confirmed": True}).json()["item"]
    assert client.get(url).json()["items"] == [saved]
    assert client.post(url + "/design", json={"instruction":"racing","base":{"code":"x"}}).status_code == 422
