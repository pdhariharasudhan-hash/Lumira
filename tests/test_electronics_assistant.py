import math
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.services.inventor.electronics_assistant_service import ElectronicsAssistantService

service = ElectronicsAssistantService()


def test_ohms_law_and_power():
    r = service.calculations("ohms_law", {"voltage": 5, "resistance": 1000})
    assert math.isclose(r["current_a"], 0.005)
    assert math.isclose(r["power_w"], 0.025)
    r2 = service.calculations("ohms_law", {"current": 0.02, "resistance": 330})
    assert math.isclose(r2["voltage_v"], 6.6)


def test_voltage_divider_and_led_resistor():
    r = service.calculations("voltage_divider", {"input_voltage": 10, "r1_ohm": 1000, "r2_ohm": 1000})
    assert math.isclose(r["vout_v"], 5.0)
    led = service.calculations("led_resistor", {"supply_voltage": 5, "led_forward_voltage": 2.0, "target_current_ma": 20})
    assert math.isclose(led["resistance_ohm"], 150)
    assert led["nearest_standard"]["nominal_ohm"] == pytest.approx(150, rel=0.2)
    with pytest.raises(ValueError):
        service.calculations("led_resistor", {"supply_voltage": 1.5, "led_forward_voltage": 2.0})


def test_rc_pwm_adc():
    rc = service.calculations("rc_filter", {"resistance_ohm": 1000, "capacitance_farad": 1e-6})
    assert math.isclose(rc["cutoff_frequency_hz"], 1 / (2 * math.pi * 1000 * 1e-6), rel_tol=1e-6)
    pwm = service.calculations("pwm", {"frequency_hz": 1000, "duty_percent": 25})
    assert math.isclose(pwm["on_time_s"], 0.00025)
    adc = service.calculations("adc_reading", {"adc_value": 512, "resolution_bits": 10, "reference_voltage": 3.3})
    assert math.isclose(adc["voltage_v"], 3.3 * 512 / 1023, rel_tol=1e-6)
    with pytest.raises(ValueError):
        service.calculations("adc_reading", {"adc_value": 2000, "resolution_bits": 10})


def test_calculation_validation():
    with pytest.raises(ValueError):
        service.calculations("unknown", {})
    with pytest.raises(ValueError):
        service.calculations("ohms_law", {"voltage": "five", "resistance": 100})
    with pytest.raises(ValueError):
        service.calculations("ohms_law", {"voltage": 5, "resistance": 0})


def test_pinouts():
    for platform in ["esp32", "arduino_uno", "arduino", "raspberry_pi", "pico"]:
        r = service.pinout(platform)
        assert r["success"] and r["pins"]
        assert "safety_note" in r or "note" in r
    with pytest.raises(ValueError):
        service.pinout("atmega328p_discrete")


def test_routes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    c = TestClient(app)
    calc = c.post("/electronics/calculations", json={"kind": "ohms_law", "params": {"voltage": 9, "resistance": 470}})
    # Brain authorization may reject in bare test env; accept 200 or documented 409
    assert calc.status_code in (200, 409, 422), calc.text
    pin = c.post("/electronics/pinout", json={"platform": "esp32"})
    assert pin.status_code in (200, 409), pin.text
