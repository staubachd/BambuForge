"""A real re-exec of a real Flask server must come back on the same port.

t_restart.py stands the exec in for a lambda, which is exactly how the first
version of the Settings restart button shipped broken: Werkzeug leaves its
listening socket inheritable, the exec'd process inherited it, found the port
taken and died - and the app was gone until the watchdog came round. This runs
the exec for real: a small server, the same bootstrap.restart, and a check that
the second run answers.
"""
import os as _os
SRC_DIR = (_os.environ.get("BAMBU_SRC")
           or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
import os, sys, socket, subprocess, tempfile, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))   # bootstrap.py sits beside us

# Windows has no exec: os.execv starts a new process beside the old one, and
# /api/restart refuses there. The NAS is Linux, and that is what this is about.
if os.name == "nt":
    print("Windows: no real exec here, nothing to check")
    print("ok")
    sys.exit(0)

PROBE = r'''
import os, sys, threading, time
sys.path.insert(0, %r)
import bootstrap
from flask import Flask
gen = int(os.environ.get("PROBE_GEN", "0"))
app = Flask("probe")

@app.route("/")
def index():
    return str(gen)

@app.route("/restart")
def restart():
    os.environ["PROBE_GEN"] = str(gen + 1)
    threading.Thread(target=lambda: (time.sleep(0.3), bootstrap.restart("[probe] restarting")),
                     daemon=True).start()
    return "bye"

@app.route("/quit")
def quit_():
    threading.Thread(target=lambda: (time.sleep(0.2), os._exit(0)), daemon=True).start()
    return "bye"

app.run(host="127.0.0.1", port=int(sys.argv[1]))
''' % HERE

with socket.socket() as s:
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]

tmp = tempfile.mkdtemp(prefix="bambu-reexec-")
probe = os.path.join(tmp, "probe.py")
with open(probe, "w", encoding="utf-8") as fh:
    fh.write(PROBE)
log = open(os.path.join(tmp, "probe.log"), "w+", encoding="utf-8")
proc = subprocess.Popen([sys.executable, probe, str(port)], stdout=log, stderr=log)


def get(path, timeout=1.0):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=timeout) as r:
        return r.read().decode()


def wait_for(want, secs):
    end = time.time() + secs
    while time.time() < end:
        try:
            if get("/") == want:
                return True
        except Exception:
            pass
        time.sleep(0.2)
    return False


try:
    assert wait_for("0", 15), "the probe server never came up"
    print("first run answers on", port)
    get("/restart")
    ok = wait_for("1", 15)
    if not ok:
        log.seek(0)
        print(log.read()[-1500:])
    assert ok, "after the exec nothing answers on the port - the old socket was inherited"
    print("after the exec the second run answers on the same port")
finally:
    try:
        get("/quit")
    except Exception:
        pass
    time.sleep(0.5)
    if proc.poll() is None:
        proc.kill()
print("ok")
