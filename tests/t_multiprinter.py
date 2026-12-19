"""Two printers in one app.

A second printer was added before it arrived, so the cases that matter are:
it can be added with nothing but a name and a model and then sits quietly;
once it reports, its print, its energy, its telemetry and its maintenance are
its own and never leak into the first printer's; the history says which
printer made each print and can be narrowed to one; and taking it off the list
loses nothing that was recorded on it.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app
import backup
import printers as printers_mod
import settings_schema

c = app.app.test_client()
store = app.store
CONFIG = app.CONFIG

# --- adding one: a name and a model are enough --------------------------------
r = c.post("/api/printers/add", json={"model": "P2S"}).get_json()
assert r["ok"] and r["id"] == "p2", r
assert not r["restart_needed"], "a printer with nothing to connect to asked for a restart"
p1, p2 = app.PRINTERS["p1"], app.PRINTERS["p2"]
assert p1 is app.PRIMARY and list(app.PRINTERS) == ["p1", "p2"]
assert p2.name == "P2S" and p2.model == "P2S", (p2.name, p2.model)
assert not p2.configured, "a printer with no address claims to be set up"
assert p2.single_nozzle and p2.merges_frames and not p1.single_nozzle
# its defaults exist without anyone setting them
assert CONFIG.get("printer.p2.power.poll_sec") == 20
assert CONFIG.get("printer.p2.live_view") is True
names = {p["id"]: p["name"] for p in c.get("/api/printers").get_json()["printers"]}
assert names == {"p1": p1.name, "p2": "P2S"}, names
assert c.post("/api/printers/add", json={"name": "x"}).status_code == 400, \
    "a printer with no model was accepted"
print("added a P2S with only a model; it is not set up and will not connect")

# P2S firmware never answers a TLS 1.3 hello: its connection is capped at 1.2,
# and the X2D's is left exactly as it was
import ssl
assert p2.tls12_only and not p1.tls12_only
assert app._build_client(p2)._ssl_context.maximum_version == ssl.TLSVersion.TLSv1_2
assert app._build_client(p1)._ssl_context.maximum_version != ssl.TLSVersion.TLSv1_2
print("the P2S connects with TLS 1.2 at most; the X2D's handshake is unchanged")

# the first printer's names are still the module names old code uses
assert app._state is p1.state and app._print_row is p1.print_row
assert app._job_energy is p1.job_energy and app._power is p1.power


# --- its prints are its own -----------------------------------------------------
def frame(job, state="RUNNING", **job_extra):
    return {"job": {"task_id": job, "state": state, "name": job + ".3mf",
                    "total_layers": 10, **job_extra}, "errors": {}, "ams": {}}


for j in ("mp-1", "mp-2"):
    store.delete_print(j)
s1, s2 = frame("mp-1"), frame("mp-2")
app._track_print(s1, p1); app._persist_print(s1, p1)
app._track_print(s2, p2); app._persist_print(s2, p2)
assert store.get_print("mp-1")["printer_id"] == "p1"
assert store.get_print("mp-2")["printer_id"] == "p2"
assert p1.print_row["job_id"] == "mp-1" and p2.print_row["job_id"] == "mp-2", \
    "one printer's job replaced the other's"
print("each printer's print is stored under its own printer")

# a print does not change printer, whoever writes it next
store.upsert_print(job_id="mp-2", name="mp-2.3mf", printer_id="p1",
                   started_at=time.time(), final_state="RUNNING")
assert store.get_print("mp-2")["printer_id"] == "p2", "an update moved a print to another printer"

# --- energy is integrated per printer -----------------------------------------
app._publish_state(dict(s2), p2)
app._publish_state(dict(s1), p1)
p2.job_energy.update(last_ts=time.time() - 36)
before1 = p1.job_energy["wh"]
app._accumulate_job_energy(100.0, p2)
assert abs(p2.job_energy["wh"] - 1.0) < 0.05, p2.job_energy
assert p1.job_energy["wh"] == before1, "the second plug's watts were counted on the first printer"
print(f"the P2S plug's reading went to the P2S job only ({p2.job_energy['wh']:.2f} Wh)")

# --- the history says which printer, and can be narrowed to one ------------------
store.update_print_fields("mp-1", ended_at=time.time(), final_state="FINISH")
store.update_print_fields("mp-2", ended_at=time.time(), final_state="FINISH")
allp = c.get("/api/prints?limit=500").get_json()
by = {r["job_id"]: r for r in allp["prints"]}
assert by["mp-1"]["printer_name"] == p1.name and by["mp-2"]["printer_name"] == "P2S"
assert {p["id"] for p in allp["printers"]} == {"p1", "p2"}
only2 = c.get("/api/prints?limit=500&printer=p2").get_json()
assert [r["job_id"] for r in only2["prints"]] == ["mp-2"], only2["prints"]
assert only2["total"] == 1
only1 = c.get("/api/prints?limit=500&printer=p1").get_json()
assert "mp-2" not in {r["job_id"] for r in only1["prints"]}
assert only1["total"] + only2["total"] == allp["total"]
print(f"history: {allp['total']} prints, {only2['total']} of them on the P2S")

st = c.get("/api/stats").get_json()
split = {b["id"]: b for b in st["by_printer"]}
assert split["p2"]["prints"] == 1 and split["p2"]["name"] == "P2S", split
assert sum(b["prints"] for b in st["by_printer"]) == st["totals"]["prints"]
st2 = c.get("/api/stats?printer=p2").get_json()
assert st2["totals"]["prints"] == 1 and st2["printer"] == "p2"
print("statistics split by printer, and narrowed to one")

# the live tile's "last print" is the last one of the printer it shows
cb = app._cost_block_uncached()
assert cb["last_by_printer"]["p2"]["name"] == "mp-2.3mf", cb["last_by_printer"]
assert cb["last_by_printer"]["p1"]["name"] != "mp-2.3mf"
print("each printer's tile names its own last print")

# --- telemetry -------------------------------------------------------------------
store.record({"job": {"state": "RUNNING"}}, printer_id="p2")
h2 = c.get("/api/history?hours=1&printer=p2").get_json()
h1 = c.get("/api/history?hours=1").get_json()
assert len(h2) == 1, h2
assert len(h1) == len(store.history(hours=1, printer_id="p1"))
assert c.get("/api/history?printer=nope").status_code == 404
print("telemetry is kept per printer")

# --- deleting one printer's print tombstones it there only ---------------------
# refused while that printer still reports it running, on whichever printer
assert c.post("/api/prints/delete", json={"job_id": "mp-2"}).status_code == 409
app._publish_state(frame("mp-2", "FINISH"), p2)
assert c.post("/api/prints/delete", json={"job_id": "mp-2"}).get_json()["ok"]
assert "mp-2" in p2.deleted_jobs and "mp-2" not in p1.deleted_jobs
app._persist_print(frame("mp-2", "FINISH"), p2)
assert store.get_print("mp-2") is None, "a deleted print was written back"
print("a deleted print stays deleted, on the printer that made it")

# --- reports: each client knows its printer --------------------------------------
class Msg:
    def __init__(self, d): self.payload = json.dumps(d).encode()

full = {"print": {"gcode_state": "RUNNING", "subtask_id": "mp-3", "subtask_name": "mp-3",
                  "mc_percent": 10, "nozzle_temper": 215.0, "nozzle_target_temper": 220,
                  "nozzle_diameter": "0.4", "bed_temper": 60, "bed_target_temper": 60}}
store.delete_print("mp-3")
p1_job = dict(p1.state.get("job") or {})
app.on_message(None, p2, Msg(full))
app.on_message(None, p2, Msg({"print": {"mc_percent": 55}}))      # a delta
with p2.state_lock:
    s = dict(p2.state)
assert s["printer_id"] == "p2" and s["printer"]["name"] == "P2S"
assert s["job"]["percent"] == 55, "the delta was not applied"
assert s["job"]["task_id"] == "mp-3", "the delta wiped what the full report said"
nz = s["temps"]["nozzles"]
assert len(nz) == 1 and nz[0]["temp"] == 215.0 and nz[0]["label"] == "Nozzle", nz
assert (p1.state.get("job") or {}) == p1_job, "a P2S report changed the X2D's state"
assert store.get_print("mp-3")["printer_id"] == "p2"
print("a P2S report and a later delta land on the P2S, one nozzle, nothing else touched")

# --- commands go to the right printer --------------------------------------------
class FakeMqtt:
    def __init__(self): self.sent = []
    def publish(self, topic, payload): self.sent.append((topic, json.loads(payload)))

CONFIG.set("printer.p2.serial", "P2SSERIAL")
p1.mqtt_client, p2.mqtt_client = FakeMqtt(), FakeMqtt()
assert c.post("/api/print/control", json={"action": "pause", "printer": "p2"}).status_code == 200
assert not p1.mqtt_client.sent and p2.mqtt_client.sent[0][0] == "device/P2SSERIAL/request"
assert c.post("/api/print/control", json={"action": "pause", "printer": "p9"}).status_code == 404
p1.mqtt_client = p2.mqtt_client = None
print("a pause for the P2S is sent to the P2S only")

# --- maintenance is per printer --------------------------------------------------
m2 = c.get("/api/maintenance?printer=p2").get_json()
assert m2["model"] == "P2S" and "p2s" in m2["url"], m2["url"]
r = c.post("/api/maintenance/reset", json={"key": "lube_xy", "printer": "p2"}).get_json()
assert r["ok"]
assert store.get_setting("p2_maint_reset_lube_xy") is not None
assert store.get_setting("maint_reset_lube_xy") in (None, ""), \
    "resetting the P2S's task reset the X2D's"
print("maintenance counts and resets per printer")

# --- settings: one tab per printer, the second one's under its prefix -------------
pay = c.get("/api/settings").get_json()
assert pay["groups"][:3] == ["Printers", "printer:p1", "printer:p2"], pay["groups"]
assert "Printer" not in pay["groups"] and "Power" not in pay["groups"]
assert pay["group_labels"]["printer:p2"] == "P2S"
paths = {s["path"] for s in pay["settings"]}
assert {"ip", "power.host", "printer.p2.ip", "printer.p2.power.host"} <= paths
assert next(s for s in pay["settings"] if s["path"] == "printer.p2.power.host")["show_if"] \
    == ["printer.p2.power.provider", "tapo"]
# Saving the last missing detail starts the printer's connection there and then,
# so nothing about it waits for a restart. The workers are stood in for: a test
# must not dial a printer.
# Like the real ones they keep running, until released.
import threading
dialled, hold = [], threading.Event()
real_mqtt, real_power = app.mqtt_worker, app.power_worker
app.mqtt_worker = lambda p: (dialled.append(("mqtt", p.id)), hold.wait(10))
app.power_worker = lambda p: (dialled.append(("power", p.id)), hold.wait(10))
app._SERVING = True
try:
    d = c.post("/api/settings", json={"changes": {"printer.p2.ip": "192.168.1.77",
                                                   "printer.p2.access_code": "87654321"}}).get_json()
    assert d["ok"] and d["started"].get("p2") == ["mqtt"], d
    assert ("mqtt", "p2") in dialled, dialled
    assert "printer.p2.ip" not in d["restart_needed"], \
        "a printer that was just connected is still said to need a restart"
    # ...and its plug, switched on, starts too - and is not started twice
    d = c.post("/api/settings", json={"changes": {"printer.p2.power.enabled": True,
                                                   "printer.p2.power.host": "192.168.1.78"}}).get_json()
    assert d["started"].get("p2") == ["power"] and "printer.p2.power.enabled" not in d["restart_needed"], d
    s = c.get("/api/settings").get_json()
    plug = next(x for x in s["printers"] if x["id"] == "p2")["power"]
    assert plug["enabled"] and plug["where"] == "192.168.1.78" and plug["provider"] == "tapo", plug
    assert "password" not in json.dumps(plug), "the plug summary carries a password field"
finally:
    hold.set()
    app._SERVING = False
    app.mqtt_worker, app.power_worker = real_mqtt, real_power
    CONFIG.clear("printer.p2.power.enabled")
assert p2.ip == "192.168.1.77" and p2.configured
summ = next(x for x in c.get("/api/printers").get_json()["printers"] if x["id"] == "p2")
assert summ["ip"] == "192.168.1.77" and summ["serial"] == "P2SSERIAL", summ
print("a printer, and its plug, connect the moment they are set up - no restart")
assert "87654321" not in json.dumps(c.get("/api/settings").get_json()), "a secret reached the page"
bad = c.post("/api/settings", json={"changes": {"printer.p2.cost.currency": "$"}})
assert bad.status_code == 400, "a workshop setting was accepted as a printer's"
assert settings_schema.split_printer_path("printer.p1.ip") == (None, "printer.p1.ip")
print("settings: a tab per printer, prefixed paths saved, secrets kept off the page")

# --- one Tapo account for every plug ----------------------------------------------
CONFIG.set("power.email", "shop@example.com")
ps = printers_mod.PowerSettings(p2, p2.power_section("tapo"))
assert ps.get("email") == "shop@example.com"
assert settings_schema.spec_for("printer.p2.power.email") is None, \
    "a plug can still be given an account of its own"
assert c.post("/api/settings", json={"changes": {"printer.p2.power.email": "x@y"}}).status_code == 400
pay = c.get("/api/settings").get_json()
assert settings_schema.ACCOUNT_GROUP not in pay["groups"], "the account became a tab of its own"
acct = [s["path"] for s in pay["settings"] if s["group"] == settings_schema.ACCOUNT_GROUP]
assert acct == ["power.email", "power.password"], acct
assert not any(s["path"].endswith("power.email") for s in pay["settings"]
               if s["group"].startswith("printer:")), "a printer's tab still asks for the account"
CONFIG.clear("power.email")
print("one Tapo account, on the overview, for every plug")

# --- one relay, a stream per printer -----------------------------------------------
yaml = open(app._write_go2rtc_config(), encoding="utf-8").read()
assert "  p2: rtsps://bblp:87654321@192.168.1.77:322/" in yaml, yaml
cam = c.get("/api/camera").get_json()
assert cam["streams"].get("p2") == "p2", cam
os.remove(os.path.join(app.HERE, "go2rtc.yaml"))
print("go2rtc gets the P2S as its own stream")

# --- the event stream carries both ------------------------------------------------
resp = c.get("/events", buffered=False)
it = iter(resp.response)
first = [json.loads(next(it).decode().split("data: ", 1)[1]) for _ in range(2)]
resp.close()
assert {f["printer_id"] for f in first} == {"p1", "p2"}, [f.get("printer_id") for f in first]
print("a new page is sent both printers' state at once")

# --- the filament page sees both AMS ----------------------------------------------
store.upsert_print(job_id="mp-f", name="mp-f", started_at=time.time() - 60,
                   ended_at=time.time(), final_state="FINISH", printer_id="p1")
store.update_print_fields("mp-f", filament_detail=json.dumps([{
    "filament_id": "GFA00", "color": "123456", "type": "PLA", "grams": 10.0,
    "cost": 0.2, "slot": 1}]))
tray = {"id": 0, "type": "PLA", "filament_id": "GFA00", "color": "123456",
        "remain_pct": 50, "grams_left": 500, "is_bambu": True}
with p2.state_lock:
    p2.state["ams"] = {"units": [{"id": 0, "trays": [tray]}], "external": []}
row = next(f for f in app._filament_stats()["filaments"]
           if f["fkey"].upper().endswith("123456"))
assert row["loaded"] and row["loaded_on"] == "P2S", row
assert app._ams_grams_left(row["fkey"]) == 500.0
print("a spool in the P2S's AMS shows as loaded, and where")

# --- removing it loses nothing -----------------------------------------------------
assert c.post("/api/printers/remove", json={"id": "p1"}).status_code == 400
assert c.post("/api/printers/remove", json={"id": "p2"}).get_json()["ok"]
assert list(app.PRINTERS) == ["p1"]
row = store.get_print("mp-3")
assert row and row["printer_id"] == "p2", "removing the printer touched its prints"
again = {r["job_id"]: r for r in c.get("/api/prints?limit=500").get_json()["prints"]}
assert again["mp-3"]["printer_name"] == "P2S", again["mp-3"]["printer_name"]
pay = c.get("/api/settings").get_json()
assert pay["groups"][:2] == ["Printers", "printer:p1"] and "printer:p2" not in pay["groups"], \
    pay["groups"]
assert "Printer" not in pay["groups"], "the old Printer tab came back beside the printer's own"
print("removed: its prints stay, under its name; the overview lists the one left")

for j in ("mp-1", "mp-2", "mp-3", "mp-f"):
    store.delete_print(j)
print("ok")
