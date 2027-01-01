from __future__ import annotations

import math
from datetime import UTC, datetime
from uuid import uuid4


class ElectronicsAssistantService:
    """Deterministic planning aid for the user's electronics and invention projects."""

    CATEGORIES = {"robotics", "microcontroller", "iot", "power", "pcb", "sensor", "audio", "other"}

    def create_plan(self, title: str, category: str, objective: str, components: list[str] | None = None) -> dict:
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 300:
            raise ValueError("title must contain 1 to 300 characters")
        if category not in self.CATEGORIES:
            raise ValueError("unsupported electronics category")
        if not isinstance(objective, str) or not objective.strip() or len(objective.strip()) > 5000:
            raise ValueError("objective must contain 1 to 5000 characters")
        components = components or []
        if not isinstance(components, list) or len(components) > 100 or any(not isinstance(item, str) or not item.strip() or len(item) > 200 for item in components):
            raise ValueError("components must contain at most 100 valid names")
        stages = ["define requirements", "research constraints", "select components", "design interfaces", "build prototype", "test and document"]
        return {
            "plan_id": str(uuid4()), "title": title.strip(), "category": category,
            "objective": objective.strip(), "components": [item.strip() for item in components],
            "stages": stages, "status": "planned", "created_at": datetime.now(UTC).isoformat(),
            "safety_note": "Validate voltage, current, thermal limits and manufacturer documentation before physical construction.",
        }

    def component_stock(self, components: list[str], inventory: dict[str, int]) -> list[dict]:
        """Count repeated parts, keeping part numbers and units case-sensitive."""
        from collections import Counter

        if not isinstance(inventory, dict) or len(inventory) > 100:
            raise ValueError("inventory must contain at most 100 distinct parts")
        stock = {}
        for name, count in inventory.items():
            if not isinstance(name, str) or not name.strip() or len(name) > 200:
                raise ValueError("invalid inventory part name")
            if type(count) is not int or not 0 <= count <= 1_000_000:
                raise ValueError("stock must be a whole number from 0 to 1000000")
            key = name.strip()
            if key in stock:
                raise ValueError("duplicate inventory part after trimming")
            stock[key] = count
        if not isinstance(components, list) or len(components) > 100 or any(
            not isinstance(part, str) or not part.strip() or len(part) > 200 for part in components
        ):
            raise ValueError("expected up to 100 nonblank component names")
        required = Counter(part.strip() for part in components)
        return [
            {"component": key, "required": qty, "available": stock.get(key, 0),
             "missing": max(0, qty - stock.get(key, 0))}
            for key, qty in required.items()
        ]

    def bom_template(self, components: list[str]) -> list[dict]:
        if not isinstance(components, list) or len(components) > 100:
            raise ValueError("components must contain at most 100 entries")
        return [{"component": item.strip(), "quantity": 1, "specification": "", "source": "", "status": "to_verify"} for item in components if isinstance(item, str) and item.strip()]

    CALCULATIONS = {"ohms_law", "voltage_divider", "led_resistor", "rc_filter", "pwm", "adc_reading"}

    @staticmethod
    def _num(value, name, lo, hi):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number")
        if not lo <= value <= hi:
            raise ValueError(f"{name} must be between {lo} and {hi}")
        return float(value)

    def calculations(self, kind: str, params: dict) -> dict:
        """Deterministic electronics math. Results are educational estimates;
        always verify against component datasheets before hardware use."""
        if kind not in self.CALCULATIONS:
            raise ValueError("unsupported calculation")
        if not isinstance(params, dict) or len(params) > 10:
            raise ValueError("params must be an object with at most 10 entries")
        if kind == "ohms_law":
            r = self._num(params.get("resistance"), "resistance", 0.000001, 1e9)
            if "voltage" in params:
                v = self._num(params["voltage"], "voltage", 0, 1000)
                i = v / r
            elif "current" in params:
                i = self._num(params["current"], "current", 0, 1000)
                v = i * r
            else:
                raise ValueError("ohms_law requires voltage or current plus resistance")
            return {"kind": kind, "voltage_v": v, "resistance_ohm": r, "current_a": i,
                    "power_w": v * i, "formula": "V = I * R, P = V * I"}
        if kind == "voltage_divider":
            vin = self._num(params.get("input_voltage"), "input_voltage", 0.001, 1000)
            r1 = self._num(params.get("r1_ohm"), "r1_ohm", 1, 1e9)
            r2 = self._num(params.get("r2_ohm"), "r2_ohm", 1, 1e9)
            vout = vin * r2 / (r1 + r2)
            return {"kind": kind, "input_voltage_v": vin, "vout_v": vout,
                    "ratio": r2 / (r1 + r2), "formula": "Vout = Vin * R2 / (R1 + R2)"}
        if kind == "led_resistor":
            supply = self._num(params.get("supply_voltage"), "supply_voltage", 0.1, 1000)
            vf = self._num(params.get("led_forward_voltage"), "led_forward_voltage", 0.1, 100)
            ma = self._num(params.get("target_current_ma", 20), "target_current_ma", 0.1, 1000)
            if supply <= vf:
                raise ValueError("supply_voltage must exceed led_forward_voltage")
            resistance = (supply - vf) / (ma / 1000)
            return {"kind": kind, "resistance_ohm": resistance, "power_w": (supply - vf) * (ma / 1000),
                    "nearest_standard": self._e12(resistance),
                    "formula": "R = (Vsupply - Vf) / I"}
        if kind == "rc_filter":
            r = self._num(params.get("resistance_ohm"), "resistance_ohm", 1, 1e9)
            c = self._num(params.get("capacitance_farad"), "capacitance_farad", 1e-12, 1)
            fc = 1 / (2 * 3.141592653589793 * r * c)
            return {"kind": kind, "cutoff_frequency_hz": fc, "formula": "fc = 1 / (2*pi*R*C)"}
        if kind == "pwm":
            freq = self._num(params.get("frequency_hz"), "frequency_hz", 0.001, 1e9)
            duty = self._num(params.get("duty_percent"), "duty_percent", 0, 100)
            period = 1 / freq if freq else None
            on = period * duty / 100 if period else None
            return {"kind": kind, "frequency_hz": freq, "duty_percent": duty,
                    "period_s": period, "on_time_s": on, "off_time_s": (period - on) if period else None,
                    "formula": "t_on = duty% * (1 / frequency)"}
        # adc_reading
        raw = params.get("adc_value")
        bits = params.get("resolution_bits", 10)
        ref = self._num(params.get("reference_voltage", 3.3), "reference_voltage", 0.1, 100)
        if isinstance(raw, bool) or not isinstance(raw, int) or not 0 <= raw <= 2 ** 20:
            raise ValueError("adc_value must be a whole number")
        if isinstance(bits, bool) or not isinstance(bits, int) or not 1 <= bits <= 24:
            raise ValueError("resolution_bits must be 1 to 24")
        if raw >= 2 ** bits:
            raise ValueError("adc_value exceeds resolution")
        volts = ref * raw / (2 ** bits - 1)
        return {"kind": kind, "voltage_v": volts, "raw": raw, "resolution_bits": bits,
                "reference_voltage_v": ref, "formula": "V = Vref * raw / (2^bits - 1)"}

    @staticmethod
    def _e12(value: float) -> dict:
        """Nearest E12 preferred resistor value (educational approximation)."""
        e12 = [1.0, 1.2, 1.5, 1.8, 2.2, 2.7, 3.3, 3.9, 4.7, 5.6, 6.8, 8.2]
        if value <= 0:
            raise ValueError("resistance must be positive")
        decade = 10 ** math.floor(math.log10(value))
        best = min(e12, key=lambda m: abs(m * decade - value))
        return {"nominal_ohm": best * decade, "tolerance_note": "E12 approximation; verify power rating and tolerance"}

    PINOUTS = {
        "esp32": {
            "platform": "ESP32", "note": "Reference header pins; always verify board silkscreen and datasheet.",
            "pins": [
                {"pin": "GPIO 21", "function": "I2C SDA"}, {"pin": "GPIO 22", "function": "I2C SCL"},
                {"pin": "GPIO 25", "function": "DAC1 / general IO"}, {"pin": "GPIO 26", "function": "DAC2 / general IO"},
                {"pin": "GPIO 4", "function": "ADC1_CH3 / general IO"}, {"pin": "GPIO 5", "function": "ADC1_CH4 / general IO"},
                {"pin": "GPIO 18", "function": "SPI CLK"}, {"pin": "GPIO 19", "function": "SPI MISO"},
                {"pin": "GPIO 23", "function": "SPI MOSI"}, {"pin": "GPIO 5", "function": "SPI CS (typical)"},
                {"pin": "GPIO 2", "function": "Boot strap - avoid at reset"},
                {"pin": "GPIO 15", "function": "Boot strap - avoid at reset"},
            ],
        },
        "arduino_uno": {
            "platform": "Arduino Uno", "note": "Reference header pins; 5V logic, 20 mA recommended per pin max.",
            "pins": [
                {"pin": "D2-D13", "function": "Digital IO (D2/D3 support external interrupts)"},
                {"pin": "A0-A5", "function": "8-bit ADC inputs, double as digital IO"},
                {"pin": "D3, D5, D6, D9, D10, D11", "function": "Hardware PWM capable"},
                {"pin": "SDA / A4, SCL / A5", "function": "I2C"},
                {"pin": "D10-D13", "function": "SPI (SS, MOSI, MISO, SCK)"},
                {"pin": "VIN / 5V / 3V3 / GND", "function": "Power rails"},
            ],
        },
        "raspberry_pi": {
            "platform": "Raspberry Pi (40-pin header)", "note": "3.3V logic only; never apply 5V to GPIO.",
            "pins": [
                {"pin": "GPIO 2 / 3", "function": "SDA / SCL (I2C)"},
                {"pin": "GPIO 9 / 10", "function": "GND / MOSI-ish SPI (GPIO10=MOSI)"},
                {"pin": "GPIO 10 / 9 / 11 / 8", "function": "SPI MOSI / MISO / SCLK / CE0"},
                {"pin": "GPIO 14 / 15", "function": "UART TXD / RXD"},
                {"pin": "GPIO 18", "function": "PWM capable"},
                {"pin": "3V3 / 5V / GND", "function": "Power rails (5V is power only, not logic)"},
            ],
        },
        "raspberry_pi_pico": {
            "platform": "Raspberry Pi Pico (RP2040)", "note": "3.3V logic; GPIO0-GPIO28 exposed on header.",
            "pins": [
                {"pin": "GP0-GP28", "function": "General IO; most support ADC, PWM, PIO"},
                {"pin": "I2C0: GP0/GP1 (SDA/SCL)", "function": "I2C bus 0"},
                {"pin": "I2C1: GP2/GP3 (SDA/SCL)", "function": "I2C bus 1"},
                {"pin": "SPI0: GP16-19", "function": "RX/TX/SCK/CSn"},
                {"pin": "SPI1: GP24-29", "function": "RX/TX/SCK/CSn"},
                {"pin": "GP26/GP27/GP28", "function": "ADC-capable inputs"},
                {"pin": "VBUS / VSYS / 3V3 / GND", "function": "Power rails"},
            ],
        },
    }

    def pinout(self, platform: str) -> dict:
        key = (platform or "").strip().lower().replace(" ", "_").replace("-", "_")
        aliases = {"esp32": "esp32", "arduino": "arduino_uno", "arduino_uno": "arduino_uno",
                   "pi": "raspberry_pi", "raspberry_pi": "raspberry_pi", "rpi": "raspberry_pi",
                   "pico": "raspberry_pi_pico", "raspberry_pi_pico": "raspberry_pi_pico"}
        resolved = aliases.get(key)
        if resolved is None:
            raise ValueError("unsupported platform; supported: esp32, arduino_uno, raspberry_pi, raspberry_pi_pico")
        entry = self.PINOUTS[resolved]
        return {"success": True, **entry,
                "safety_note": "Reference information only; verify against the official datasheet and board revision before wiring."}
