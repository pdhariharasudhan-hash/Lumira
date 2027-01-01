"""Read-only laptop battery telemetry with one confirmed, owned UI output."""
from __future__ import annotations
import ctypes
import os
from app.services.desktop.companion_service import Companion

class PowerStatus(ctypes.Structure):
    _fields_=[("ACLineStatus",ctypes.c_ubyte),("BatteryFlag",ctypes.c_ubyte),
              ("BatteryLifePercent",ctypes.c_ubyte),("SystemStatusFlag",ctypes.c_ubyte),
              ("BatteryLifeTime",ctypes.c_uint32),("BatteryFullLifeTime",ctypes.c_uint32)]

def sample_battery():
    if os.name!="nt":
        raise ValueError("Windows battery telemetry required")
    status=PowerStatus()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
        raise ValueError("Battery telemetry unavailable")
    if status.BatteryFlag==255 or status.BatteryFlag&128 or status.BatteryLifePercent>100:
        raise ValueError("No reliable battery level is available")
    return {"percent":int(status.BatteryLifePercent),
            "plugged_in":{0:False,1:True}.get(status.ACLineStatus),
            "source":"Windows GetSystemPowerStatus"}

def evaluate_battery_rule(identifier,threshold):
    if type(threshold) is not int or not 1<=threshold<=100:
        raise ValueError("Choose a battery threshold from 1 to 100")
    # Hold the owned-session boundary for the complete one-shot operation.
    with Companion._lock:
        Companion._get(identifier)
        sample=sample_battery()
        indicator="attention" if sample["percent"]<=threshold else "normal"
        view=Companion.set_power_indicator(identifier,indicator)
        expected="Battery rule: "+indicator
        if view["power_indicator"]!=expected or not view["power_indicator_visible"]:
            raise ValueError("Visible indicator update not confirmed")
        return {"success":True,"telemetry":sample,"threshold":threshold,
                "indicator":indicator,"displayed_indicator":expected,"output_confirmed":True,
                "physical_actuation":False,"scope":"local battery sensor to owned visible UI indicator; no charging control or external IoT"}
