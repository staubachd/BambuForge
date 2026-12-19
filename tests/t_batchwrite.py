"""Telemetry is written in batches, not one commit per sample.

Seen on the NAS with both printers printing: one INSERT every 20 s per printer
plus a prints UPDATE every minute - eight commits a minute, each an fsync of
MariaDB's redo log on btrfs, ~60-120 block writes apiece. The disks ticked every
few seconds for as long as anything printed.

The contract: samples between state changes are queued and go to disk together;
a state change goes at once; the chart (history) shows queued samples anyway;
a failed write loses nothing; and a running print's row is not rewritten every
minute.
"""
import os as _os
SRC_DIR = (_os.environ.get("BAMBU_SRC")
           or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
def _src(name):
    return _os.path.join(SRC_DIR, name)
import sys, os, sqlite3, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import storage

tmp = os.path.join(tempfile.mkdtemp(), "batch.db")
s = storage.Storage({"backend": "sqlite", "sqlite_path": tmp})


def on_disk():
    con = sqlite3.connect(tmp)
    n = con.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
    con.close()
    return n


running = {"job": {"state": "RUNNING", "percent": 10}}

# --- samples between state changes wait ------------------------------------
for _ in range(5):
    s.record(running, printer_id="p1")
s.record(running, printer_id="p2")
assert on_disk() == 0, f"{on_disk()} samples written one by one - they should queue"
assert s.pending_samples() == 6
print("six samples queued, none written yet")

# --- ...but the chart has them --------------------------------------------
assert len(s.history(hours=1, printer_id="p1")) == 5
assert len(s.history(hours=1, printer_id="p2")) == 1
assert len(s.history(hours=1)) == 6
print("history shows queued samples, per printer")

# --- a state change writes everything, in one statement -------------------
before = s.stats().get("INSERT telemetry (many)", 0)
s.record({"job": {"state": "PAUSE"}}, printer_id="p1", flush=True)
assert on_disk() == 7 and s.pending_samples() == 0
assert s.stats()["INSERT telemetry (many)"] == before + 1
assert s.stats().get("INSERT telemetry", 0) == 0, "a sample was written on its own"
assert len(s.history(hours=1)) == 7, "flushed samples were counted twice or lost"
print("a state change writes the queue as one INSERT")

# --- the queue also goes once it is old enough -----------------------------
s.flush_sec = 0.2
s.record(running, printer_id="p1")
assert on_disk() == 7
time.sleep(0.25)
s.record(running, printer_id="p1")
assert on_disk() == 9 and s.pending_samples() == 0
print("an old queue is written by the next sample")
s.flush_sec = 300

# --- a failed write keeps the samples --------------------------------------
s.record(running, printer_id="p1")
s.record(running, printer_id="p1")
real = s._cursor
def broken():
    raise RuntimeError("database away")
s._cursor = broken
try:
    s.flush_telemetry()
    raise AssertionError("the failure was swallowed")
except RuntimeError:
    pass
s._cursor = real
assert s.pending_samples() == 2, "samples were lost when the write failed"
s.record(running, printer_id="p1")
assert s.flush_telemetry() == 3 and on_disk() == 12
print("a failed write keeps the queue, the next flush writes it")

# --- the app wires it up -----------------------------------------------------
src = open(_src("app.py"), encoding="utf-8").read()
assert "store.record(state, printer_id=p.id, flush=changed)" in src, \
    "_maybe_record no longer writes a state change at once"
assert "atexit.register(_flush_on_exit)" in src, "a stop would lose the queue"
assert ">= PRINT_WRITE_SEC" in src and "PRINT_WRITE_SEC = 300" in src, \
    "a running print's row is rewritten more often than every 5 minutes"
print("app: transitions flush, a stop flushes, prints row every 5 min")
print("ok")
