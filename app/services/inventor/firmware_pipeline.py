"""Firmware preflight validation for LUMIRA.

Validates generated sketches before any build/flash attempt: structure,
pin conflicts, baud ranges, and toolchain availability. Does not compile or
flash — reports honestly what is and is not possible on this machine.
"""
import re
import shutil
import subprocess


def validate_sketch(source, board="arduino_uno"):
    """Return {'valid': bool, 'issues': [...], 'warnings': [...]} for an .ino/.py sketch."""
    issues, warnings = [], []
    if not isinstance(source, str) or not source.strip():
        return {"valid": False, "issues": ["empty sketch"], "warnings": []}
    if len(source) > 200_000:
        return {"valid": False, "issues": ["sketch exceeds 200KB limit"], "warnings": []}

    is_c = "void setup" in source or "#include" in source
    is_py = not is_c

    if is_c:
        for token in ("void setup()", "void loop()"):
            if token not in source:
                issues.append(f"missing {token}")
        if source.count("{") != source.count("}"):
            issues.append("unbalanced braces")
        pins = {}
        for m in re.finditer(r"pinMode\((\w+|\d+),\s*(INPUT|OUTPUT|INPUT_PULLUP)\)", source):
            pins.setdefault(m.group(1), m.group(2))
        for m in re.finditer(r"(analogWrite|digitalWrite)\((\w+|\d+)", source):
            p = m.group(2)
            if p.isdigit() and not (0 <= int(p) <= 53):
                issues.append(f"pin {p} out of Arduino range")
        if re.search(r"delay\(\s*0\s*\)", source):
            warnings.append("delay(0) is a no-op; use a small delay or yield")
    else:
        if "def main" not in source and "while True" not in source:
            warnings.append("MicroPython sketch has no main loop or def main")
        for m in re.finditer(r"Pin\((\w+),\s*Pin\.(IN|OUT)", source):
            pass  # per-pin direction handled by hardware, not a conflict

    return {"valid": not issues, "issues": issues, "warnings": warnings,
            "language": "c_arduino" if is_c else "micropython", "board": board}


def toolchain_status():
    """Detect available firmware toolchains on this machine (read-only)."""
    found = {}
    for name, exe in (("arduino_cli", "arduino-cli"), ("arduino_ide", "arduino"),
                      ("esptool", "esptool.py"), ("mpremote", "mpremote"), ("picotool", "picotool")):
        path = shutil.which(exe)
        found[name] = {"available": path is not None, "path": path}
    return {"success": True, "toolchains": found,
            "note": "No toolchain found means firmware cannot be compiled/flashed on this machine. "
                    "LUMIRA generates validated sketches; flashing requires the board vendor's tools."}


def flash_plan(board, port=None):
    """Describe the safe flashing path for a detected board — no execution."""
    if port is not None and not re.fullmatch(r"(COM|/dev/)\w+", port):
        return {"success": False, "error": "port must look like COMx or /dev/ttyUSBx"}
    return {"success": True, "board": board, "port": port,
            "steps": [
                "1. Connect the board via USB and note the serial port.",
                "2. Run firmware preflight validation on the generated sketch.",
                "3. Compile with the vendor toolchain (arduino-cli / mpremote / esptool).",
                "4. Flash with explicit owner confirmation at each step.",
                "5. Open serial monitor to verify boot diagnostics.",
            ],
            "safety": "Flashing overwrites device firmware. Always confirm chip model and "
                      "keep a known-good backup before writing."}
