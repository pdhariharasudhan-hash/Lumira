"""Directive 29 acceptance battery against the live packaged app (:5000 proxy)."""
import json
import time
import urllib.request
import urllib.error

BASE = "http://127.0.0.1:5000"
RESULTS = []


def call(method, path, payload=None, timeout=90):
    url = BASE + path
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = r.read().decode(errors="replace")
            try:
                return r.status, json.loads(body)
            except Exception:
                return r.status, {"_raw": body[:300]}
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        try:
            return e.code, json.loads(body)
        except Exception:
            return e.code, {"_raw": body[:300]}
    except Exception as e:
        return 0, {"_error": str(e)}


def check(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(("PASS" if ok else "FAIL"), name, "-", detail[:160])


def main():
    # ---------- Core AI ----------
    s, d = call("GET", "/health")
    check("health", s == 200 and d.get("status") == "ok")

    s, d = call("GET", "/ai-settings/status")
    models = d.get("installed_models") or d.get("models") or []
    check("ai-settings status", s == 200 and d.get("ollama", {}).get("reachable") is True,
          f"models={len(models)} ram_avail={d.get('ram',{}).get('available_mb')}")

    s, d = call("GET", "/personality")
    check("personality list", s == 200, str(d)[:120])

    s, d = call("POST", "/command", {"input": "What is 17 * 23? Reply with just the number."})
    txt = json.dumps(d)
    check("chat/math command", s == 200 and ("391" in txt), txt[:160])

    # Memory: remember -> recall -> forget(confirm)
    s, d = call("POST", "/command", {"input": "Remember that my favorite drink is masala chai"})
    check("memory remember", s == 200 and d.get("success") is True, txt if False else json.dumps(d)[:160])
    time.sleep(1)
    s, d = call("POST", "/command", {"input": "What is my favorite drink?"})
    check("memory recall", s == 200 and "chai" in json.dumps(d).lower(), json.dumps(d)[:160])
    s, d = call("POST", "/command", {"input": "Forget my favorite drink preference"})
    check("memory forget stage", s == 200, json.dumps(d)[:160])
    s, d = call("POST", "/command", {"input": "confirm"})
    check("memory forget confirm", s == 200, json.dumps(d)[:160])

    # Personality switch
    s, d = call("GET", "/personality")
    modes = d.get("modes") or d.get("personalities") or []
    if modes:
        mode_id = modes[0].get("id") or modes[0].get("mode") or modes[0]
        s2, d2 = call("POST", "/personality/activate", {"mode": mode_id} if isinstance(mode_id, str) else mode_id)
        check("personality activate", s2 == 200, json.dumps(d2)[:140])
    else:
        check("personality activate", False, "no modes listed")

    # ---------- Engineering ----------
    s, d = call("GET", "/electronics/status")
    check("electronics status", s == 200, json.dumps(d)[:120])

    s, d = call("POST", "/electronics/firmware", {"board": "esp32", "sketch": "blink"})
    check("firmware generate", s == 200 and ("setup" in json.dumps(d) or "code" in json.dumps(d)),
          json.dumps(d)[:140])

    # CAD/3D status endpoints - discover real names
    for ep in ["/cad/status", "/cad3d/status", "/model3d/status", "/holo3d/status"]:
        s, d = call("GET", ep)
        if s == 200:
            check(f"cad endpoint {ep}", True)
            break
    else:
        check("cad endpoint", False, "none of probed endpoints exist")

    # Game dev
    for ep in ["/games/status", "/gamestudio/status", "/game-dev/status"]:
        s, d = call("GET", ep)
        if s == 200:
            check(f"game endpoint {ep}", True)
            break
    else:
        check("game endpoint", False, "none probed")

    # ---------- Voice / multimodal ----------
    s, d = call("GET", "/voice/wake-word/status")
    check("wake-word status", s == 200, json.dumps(d)[:140])
    s, d = call("GET", "/voice/microphone/devices")
    check("mic devices", s in (200, 422, 503), f"status={s} {json.dumps(d)[:100]}")
    s, d = call("GET", "/vision/status")
    check("vision status", s == 200, json.dumps(d)[:140])

    # ---------- Devices (Directive 28 regression) ----------
    s, d = call("GET", "/devices/ecosystem/overview")
    devs = d.get("devices", [])
    jarvis = next((x for x in devs if x.get("device_id") == "jarvis-esp32"), None)
    check("device overview simulated flag", s == 200 and jarvis and jarvis.get("simulated") is True,
          json.dumps(jarvis)[:140] if jarvis else "jarvis-esp32 missing")
    check("device heartbeat fresh", bool(jarvis and jarvis.get("heartbeat_fresh") is True))

    s, d = call("GET", "/devices/estop")
    check("estop status endpoint", s == 200 and "active" in d, json.dumps(d)[:120])
    s, d = call("GET", "/devices/commands/audit?limit=5")
    check("command audit", s == 200 and isinstance(d.get("entries"), list) and len(d["entries"]) > 0,
          f"entries={len(d.get('entries', []))}")

    # ---------- Security spot checks ----------
    s, d = call("POST", "/devices/estop", {"confirmed": False})
    check("estop requires confirmation", s == 409, f"status={s}")
    if s == 409:
        call("POST", "/devices/estop/release", {"confirmed": True})  # ensure released

    # ---------- Background tasks / artifacts ----------
    s, d = call("GET", "/background-tasks")
    check("background tasks", s == 200, json.dumps(d)[:120])
    s, d = call("GET", "/artifacts")
    check("artifacts", s == 200, json.dumps(d)[:120])

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"\n===== {passed}/{len(RESULTS)} checks passed =====")
    with open("_acceptance/d29_results.json", "w") as f:
        json.dump([{"name": n, "pass": ok, "detail": dt} for n, ok, dt in RESULTS], f, indent=2)


if __name__ == "__main__":
    main()
