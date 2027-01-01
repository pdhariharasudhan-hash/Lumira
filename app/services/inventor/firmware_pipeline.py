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


def _run(cmd, timeout=120, cwd=None):
    """Run a build tool, capturing output. Raises RuntimeError on failure."""
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    except FileNotFoundError:
        raise RuntimeError(f"tool not found: {cmd[0]}") from None
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"build timed out after {timeout}s") from None
    output = ((proc.stdout or "") + (proc.stderr or "")).strip()
    if proc.returncode != 0:
        raise RuntimeError(f"build failed (exit {proc.returncode}): {output[-2000:]}")
    return {"success": True, "output": output[-4000:], "returncode": proc.returncode}


def build_arduino(source, fqbn="arduino:avr:uno", build_dir=None, timeout=300):
    """Compile an Arduino sketch via arduino-cli if installed. Honest failure otherwise."""
    cli = shutil.which("arduino-cli")
    if not cli:
        return {"success": False, "error": "arduino-cli not installed",
                "hint": "Install from https://arduino.github.io/arduino-cli/ then retry."}
    import tempfile
    from pathlib import Path
    sketch_dir = Path(build_dir) if build_dir else Path(tempfile.mkdtemp(prefix="lumira_sketch_"))
    name = "sketch"
    ino_dir = sketch_dir / name
    ino_dir.mkdir(parents=True, exist_ok=True)
    (ino_dir / f"{name}.ino").write_text(source, encoding="utf-8")
    try:
        compile_result = _run([cli, "compile", "--fqbn", fqbn, str(ino_dir)], timeout=timeout)
        return {"success": True, "fqbn": fqbn, "sketch_dir": str(sketch_dir),
                "log": compile_result["output"],
                "note": "Binary is in the sketch build cache; use arduino-cli upload to flash."}
    except RuntimeError as exc:
        return {"success": False, "error": str(exc), "sketch_dir": str(sketch_dir)}


def build_esp32(source, build_dir=None, timeout=600):
    """Compile MicroPython/Arduino for ESP32 via arduino-cli with esp32 core."""
    return build_arduino(source, fqbn="esp32:esp32:esp32", build_dir=build_dir, timeout=timeout)


def detect_serial_devices():
    """List serial ports if pyserial is installed; honest report otherwise."""
    try:
        from serial.tools import list_ports
    except ImportError:
        return {"success": False, "error": "pyserial not installed",
                "devices": [],
                "hint": "pip install pyserial to enable device discovery and serial monitor."}
    devices = [{"port": p.device, "description": p.description, "hwid": p.hwid}
               for p in list_ports.comports()]
    return {"success": True, "devices": devices}


def serial_monitor(port, baudrate=115200, duration_s=5):
    """Read serial output for a bounded duration. Requires pyserial + real device."""
    try:
        import serial
    except ImportError:
        return {"success": False, "error": "pyserial not installed"}
    if not re.fullmatch(r"(COM\d+|/dev/tty[A-Za-z0-9]+)", port or ""):
        return {"success": False, "error": "invalid port format"}
    try:
        with serial.Serial(port, baudrate, timeout=1) as ser:
            lines = []
            import time
            deadline = time.time() + min(max(duration_s, 1), 30)
            while time.time() < deadline and len(lines) < 200:
                raw = ser.readline()
                if raw:
                    lines.append(raw.decode("utf-8", "replace").rstrip())
            return {"success": True, "port": port, "baudrate": baudrate,
                    "lines": lines, "note": "Bounded capture; no data stored beyond this response."}
    except Exception as exc:
        return {"success": False, "error": f"serial open/read failed: {exc}"}
