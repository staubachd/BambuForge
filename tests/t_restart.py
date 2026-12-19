"""The Settings page's restart button: POST /api/restart.

It must answer before it goes (the page needs the reply to know which `boot` to
wait out), stop the camera relay on the way, and re-exec through
bootstrap.restart - and it must never fire when the app is only imported, as
every test here does, or the test run itself would be replaced.
"""
import os as _os
SRC_DIR = (_os.environ.get("BAMBU_SRC")
           or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import sys, os, time, threading
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app, bootstrap

c = app.app.test_client()

# --- the page can tell one run of the process from the next -----------------
boot = c.get("/api/settings").get_json().get("boot")
assert boot and boot == app.BOOT, f"/api/settings does not say which run this is: {boot!r}"
print("/api/settings carries boot =", boot)

# --- imported, not serving: refuses, and nothing is exec'd --------------------
calls = []
bootstrap.restart = lambda why="": calls.append(("restart", why))
app._stop_go2rtc = lambda *_a: calls.append(("go2rtc",))
r = c.post("/api/restart")
assert r.status_code == 409 and not r.get_json()["ok"], (r.status_code, r.get_json())
time.sleep(0.8)
assert not calls, f"an app that is not serving restarted anyway: {calls}"
print("not serving -> 409, no restart")

# --- serving on Windows: refused, there is no real exec there ----------------
app._SERVING = True
real_os_name = os.name
os.name = "nt"
r = c.post("/api/restart")
time.sleep(0.8)
os.name = real_os_name
assert r.status_code == 501 and not r.get_json()["ok"], (r.status_code, r.get_json())
assert not calls, f"Windows restarted anyway: {calls}"
print("on Windows -> 501, no restart")

# --- serving on the NAS (Linux): answers first, then stops go2rtc and re-execs
os.name = "posix"
done = threading.Event()
bootstrap.restart = lambda why="": (calls.append(("restart", why)), done.set())
r = c.post("/api/restart")
d = r.get_json()
assert r.status_code == 200 and d["ok"] and d["boot"] == boot, d
assert not calls, "it restarted before answering - the page would never get its reply"
assert done.wait(5), "no restart within 5 s of being asked"
assert [x[0] for x in calls] == ["go2rtc", "restart"], \
    f"the camera relay has to go before the exec, or the new run finds its ports taken: {calls}"
assert "Settings" in calls[1][1], calls
os.name = real_os_name
print("serving -> answered with boot, then go2rtc stopped, then restart")
print("ok")
