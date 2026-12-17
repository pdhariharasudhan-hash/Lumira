import os
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.devices import local_battery_rule
from app.services.desktop.companion_service import Companion

@pytest.mark.skipif(os.name!="nt",reason="Windows battery and visible companion required")
def test_real_battery_rule_to_visible_owned_window(tmp_path,monkeypatch):
    monkeypatch.chdir(tmp_path)
    c=TestClient(app)
    measurement=local_battery_rule.sample_battery()
    assert 0<=measurement["percent"]<=100
    assert measurement["source"]=="Windows GetSystemPowerStatus"
    r=c.post("/desktop-tools/companion",json={"confirmed":True})
    assert r.status_code==200,r.text
    path="/desktop-tools/companion/"+r.json()["session_id"]
    try:
        assert c.post(path+"/battery-rule",json={"confirmed":False,"threshold":50}).status_code==409
        assert c.post(path+"/battery-rule",json={"confirmed":True,"threshold":0}).status_code==422
        original=c.post(path+"/interact",json={"confirmed":True,"action":"set","text":"Keep these notes"}).json()["view"]
        for threshold in (1,100):
            r=c.post(path+"/battery-rule",json={"confirmed":True,"threshold":threshold})
            assert r.status_code==200,r.text
            result=r.json()
            assert result["indicator"]==("attention" if result["telemetry"]["percent"]<=threshold else "normal")
            assert result["output_confirmed"] and result["physical_actuation"] is False
            observed=c.get(path).json()["view"]
            assert observed["power_indicator"]==result["displayed_indicator"]
            assert observed["power_indicator_visible"]
            assert observed["text"]==original["text"]
            assert observed["displayed_status"]==original["displayed_status"]
        before=c.get(path).json()["view"]["power_indicator"]
        def unavailable():
            raise ValueError("No battery sensor available")
        monkeypatch.setattr(local_battery_rule,"sample_battery",unavailable)
        assert c.post(path+"/battery-rule",json={"confirmed":True,"threshold":50}).status_code==422
        assert c.get(path).json()["view"]["power_indicator"]==before
    finally:
        assert c.post(path+"/close",json={"confirmed":True}).status_code==200
    assert c.post(path+"/battery-rule",json={"confirmed":True,"threshold":50}).status_code==404
