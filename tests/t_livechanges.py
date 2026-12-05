"""Filament changes of the running print: done / total on the live view.

The printer never reports them, so the sliced file is read once, early in the
print, and the count follows the layer from then on. What has to hold:

  * nothing is read in the first moments of a print, and only once after that -
    this runs on the MQTT frame rate and must not become an FTP poll
  * a row that already has the list (an app restart mid-print) is not read again
  * a file that cannot be read is tried twice, then left alone
  * a partial MQTT frame with no layer keeps the last count instead of blanking
  * the per-layer list stays off the history page
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app

store = app.store
now = time.time()


class _Cfg:
    def __init__(self, real, **over):
        self.real, self.over = real, over

    def get(self, k, d=None):
        return self.over[k] if k in self.over else self.real.get(k, d)


app.SLICER_CFG = _Cfg(app.SLICER_CFG, enabled=True)
app.LIVE_SLICE_RETRY = 0.0
reads = []


def fake_apply(row, conn=None):
    """What reading the drive would store: the stripe from gcode_meta's test."""
    reads.append(row["job_id"])
    if row["job_id"] == "lc-missing":
        return False                               # no such file on the drive
    meta = {"v": 2, "changes": 2, "change_layers": [[5, 1], [8, 1]], "layers": 9}
    store.update_print_fields(row["job_id"], slice_json=json.dumps(meta))
    return True


app._slicer_apply = fake_apply


def a_print(job):
    store.upsert_print(job_id=job, name=job, started_at=now - 600, ended_at=None,
                       final_state="RUNNING", total_layers=9)


def frame(job, layer, state="RUNNING"):
    s = {"job": {"task_id": job, "state": state, "layer": layer}}
    app._live_changes(s)
    return s["job"].get("fil_changes")


def settle():
    for _ in range(100):
        if not app._live_slice["busy"]:
            return
        time.sleep(0.02)
    raise AssertionError("the background read never finished")


# --- nothing in the first moments -------------------------------------------
a_print("lc-1")
app.LIVE_SLICE_DELAY = 30.0
assert frame("lc-1", 1) is None and not reads and not app._live_slice["busy"]
print("the first frames of a print read nothing")

# --- then exactly one read ---------------------------------------------------
app._live_slice["next_at"] = 0
frame("lc-1", 2); settle()
assert reads == ["lc-1"], reads
got = frame("lc-1", 2)
assert got == {"done": 0, "total": 2}, got
for layer in range(3, 10):
    frame("lc-1", layer)
assert reads == ["lc-1"], f"read again while printing: {reads}"
assert frame("lc-1", 6) == {"done": 1, "total": 2}
assert frame("lc-1", 9) == {"done": 2, "total": 2}
print("one read, then the count follows the layer: 0/2 -> 1/2 -> 2/2")

# --- a partial frame keeps the last count ---------------------------------
assert frame("lc-1", None) == {"done": 2, "total": 2}
print("a frame without a layer keeps the count")

# --- not while idle --------------------------------------------------------
s = {"job": {"task_id": "lc-1", "state": "FINISH", "layer": 9}}
app._live_changes(s)
assert "fil_changes" not in s["job"]
print("a finished job shows nothing")

# --- an app restart mid-print: the row already knows ----------------------
reads.clear()
app._live_slice.update(job_id=None)
app.LIVE_SLICE_DELAY = 0.0
frame("lc-1", 7); settle()
assert reads == [], "the drive was read for a print whose row already had the list"
assert frame("lc-1", 7) == {"done": 1, "total": 2}
print("after a restart the stored list is used, the drive is left alone")

# --- a file that is not there: twice, then never ------------------------------
a_print("lc-missing")
reads.clear()
for _ in range(8):
    frame("lc-missing", 3); settle()
assert reads == ["lc-missing", "lc-missing"], reads
assert frame("lc-missing", 3) is None
print("an unreadable file is tried twice, then left alone")

# --- the history page does not carry the per-layer list --------------------
store.update_print_fields("lc-1", ended_at=now, final_state="FINISH")
rows = app.app.test_client().get("/api/prints?limit=50").get_json()
rows = rows.get("prints", rows) if isinstance(rows, dict) else rows
row = next(r for r in rows if r["job_id"] == "lc-1")
assert row["slice"]["changes"] == 2 and "change_layers" not in row["slice"], row["slice"]
print("the history shows the count, without the per-layer list")

# --- no file on the drive: counted as they happen -----------------------------
# A job sent from the cloud is not always written to the drive. Then the changes
# are counted off what each nozzle holds (slot_now), and the total comes from
# the last finished run of the same plate.
NONE = app.FIL_NONE


def cframe(job, layer, n1=None, n0=None, name="cnt-plate", total=9, tray=None):
    noz = []
    if n1 is not None:
        noz.append({"id": 1, "slot_now": n1})
    if n0 is not None:
        noz.append({"id": 0, "slot_now": n0})
    s = {"job": {"task_id": job, "state": "RUNNING", "layer": layer,
                 "name": name, "total_layers": total},
         "temps": {"nozzles": noz}, "ams": {"active_tray": tray}}
    app._live_changes(s)
    return s["job"].get("fil_changes")


app.LIVE_SLICE_DELAY = 0.0
store.upsert_print(job_id="cnt-1", name="cnt-plate", started_at=now - 900, ended_at=None,
                   final_state="RUNNING", total_layers=9)
reads.clear()
app._slicer_apply = lambda row, conn=None: (reads.append(row["job_id"]), False)[1]
# preparing: the first load is not a change, and nothing shows before layer 1
assert cframe("cnt-1", 0, n1=NONE, n0=0x0100) is None
assert cframe("cnt-1", 0, n1=2, n0=0x0100) is None
settle()
assert cframe("cnt-1", 1, n1=2) == {"done": 0, "total": None, "counted": True,
                                     "total_from": None}
# a change: unload (nothing held) and load another tray - one change, not two
cframe("cnt-1", 3, n1=NONE); settle()
assert cframe("cnt-1", 3, n1=0)["done"] == 1
# the X2D's other "nothing" (0xFEFF, after an unload) is not a filament either
cframe("cnt-1", 3, n1=0xFEFF)
assert cframe("cnt-1", 3, n1=0)["done"] == 1
# a partial frame without the nozzles leaves the count alone
assert cframe("cnt-1", 3)["done"] == 1
# a nozzle swap: each nozzle keeps what it holds - not a change
assert cframe("cnt-1", 4, n1=0, n0=0x0100)["done"] == 1
# the other nozzle changes, then back on the first one
cframe("cnt-1", 5, n1=0, n0=0x0103)
got = cframe("cnt-1", 6, n1=2, n0=0x0103)
assert got["done"] == 3 and got["total"] is None, got
assert store.get_print("cnt-1")["fil_changes"] == 3
print("counted off the nozzles: unload + load is one change, a nozzle swap is none")

# the app restarts mid-print: the count goes on from what was stored
app._live_slice.update(job_id=None)
assert cframe("cnt-1", 6, n1=2, n0=0x0103)["done"] == 3
assert cframe("cnt-1", 7, n1=3, n0=0x0103)["done"] == 4
print("after a restart the count goes on from the stored one")

# the next run of the same plate takes its total from this one
store.update_print_fields("cnt-1", ended_at=now - 100, final_state="FINISH")
store.upsert_print(job_id="cnt-2", name="cnt-plate", started_at=now - 50, ended_at=None,
                   final_state="RUNNING", total_layers=9)
cframe("cnt-2", 0, n1=2)
got = cframe("cnt-2", 1, n1=2)
assert got == {"done": 0, "total": 4, "counted": True, "total_from": "history"}, got
# ...but not a different plate under the same name
store.upsert_print(job_id="cnt-3", name="cnt-plate", started_at=now - 40, ended_at=None,
                   final_state="RUNNING", total_layers=12)
cframe("cnt-3", 0, n1=2, total=12)
assert cframe("cnt-3", 1, n1=2, total=12)["total"] is None
print("the same plate's last run gives the total, another plate does not")

# a single-nozzle printer: the AMS's active tray
store.upsert_print(job_id="cnt-4", name="one-noz", started_at=now - 30, ended_at=None,
                   final_state="RUNNING", total_layers=9)
cframe("cnt-4", 0, name="one-noz", tray=1)
cframe("cnt-4", 1, name="one-noz", tray=1)
cframe("cnt-4", 2, name="one-noz", tray=None)          # partial frame
assert cframe("cnt-4", 2, name="one-noz", tray=3)["done"] == 1
print("one nozzle: counted off the AMS's active tray")

for job in ("lc-1", "lc-missing", "cnt-1", "cnt-2", "cnt-3", "cnt-4"):
    store.delete_print(job)
print("ok")
