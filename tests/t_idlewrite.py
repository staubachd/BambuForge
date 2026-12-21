"""An idle printer must not write to the disk.

`_observe_filaments` runs on every MQTT frame - about once a second - and is
supposed to write only when a tray's identity actually changes. It did not:
two black PLA spools produce the same filament identity, but the printer
reports their colour code with different zero-padding ('A00-K00' and
'A00-K0'). Each tray then looked like a change to the other, and both wrote on
every frame: ~100 UPDATEs a minute with nothing printing, which is exactly the
kind of constant write that stops a NAS's disks from ever spinning down.

The contract is about the RATE, not the SQL: repeated identical frames write
once, whatever the printer's spelling.
"""
# The app source, relative to this file. These tests used to sit inside the
# source folder and could name it directly; they live beside it now, so that
# they survive a temp-directory clean-out.
import os as _os
SRC_DIR = (_os.environ.get("BAMBU_SRC")
           or _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))))
def _src(name):
    return _os.path.join(SRC_DIR, name)
import sys, os, copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app


def frame(*trays):
    return {"ams": {"units": [{"trays": list(trays)}], "external": []}}


def tray(fid, color, typ, code, **extra):
    t = dict(filament_id=fid, color=color, type=typ, code=code,
             brand="Bambu", color_name=None, is_bambu=True)
    t.update(extra)
    return t


writes = []
app.store.upsert_filament = lambda fkey, **f: writes.append((fkey, f))


def observe(state, n=1):
    del writes[:]
    for _ in range(n):
        app._observe_filaments(copy.deepcopy(state))
    return len(writes)


# --- the actual bug: one identity, two spellings, in the SAME frame ---------
two_blacks = frame(tray("GFA00", "000000", "PLA", "A00-K00"),
                   tray("GFA00", "000000", "PLA", "A00-K0"))
app._fil_obs.clear()
first = observe(two_blacks)
assert first == 1, f"two trays of one identity wrote {first} times in a single frame"
print("two spools of the same filament are one identity, and write once")

n = observe(two_blacks, 60)
assert n == 0, (f"{n} writes over 60 identical frames - at ~1 frame/s that is "
                f"{n} writes a minute with the printer doing nothing")
print("60 more identical frames ->", n, "writes")

# --- and the same when the padding alternates between frames ----------------
app._fil_obs.clear()
a = frame(tray("GFA00", "000000", "PLA", "A00-K00"))
b = frame(tray("GFA00", "000000", "PLA", "A00-K0"))
observe(a)
del writes[:]
for i in range(60):
    app._observe_filaments(copy.deepcopy(b if i % 2 else a))
assert not writes, f"an alternating code spelling wrote {len(writes)} times"
print("a code that alternates spelling between frames writes nothing")

# --- two printers, one spool type, reported differently --------------------
# Seen on the NAS with an X2D and a P2S both printing: the X2D read the white
# PLA's RFID tag, the P2S did not. One fkey, two identities, and with a single
# memory for both printers every frame of either one was a "change" - ~90
# UPDATEs a minute. Each printer is quiet about its own report now.
class P:
    def __init__(self, pid):
        self.id = pid
x2d, p2s = P("p1"), P("p2")
tagged = frame(tray("GFA00", "FFFFFF", "PLA", "A00-W1", brand="PLA Basic"))
untagged = frame(tray("GFA00", "FFFFFF", "PLA", None, brand=None, is_bambu=False))
app._fil_obs.clear()
del writes[:]
for i in range(60):
    if i % 2:
        app._observe_filaments(copy.deepcopy(untagged), p2s)
    else:
        app._observe_filaments(copy.deepcopy(tagged), x2d)
assert len(writes) == 2, (f"two printers sharing a spool type wrote {len(writes)} "
                          f"times over 60 frames - once each is the contract")
print("two printers reporting one spool differently write once each, not per frame")

# --- the external holder is no witness to "third-party" --------------------
# Seen on the NAS: a genuine Jade White in the X2D's AMS and the same filament
# on the P2S's external holder. The holder has no RFID reader, so it reports an
# all-zero tag - and wrote is_bambu=0 over the tag the AMS had read, which
# dropped "Bambu Lab" from the vendor column. An external spool says nothing.
ext_only = {"ams": {"units": [], "external": [
    tray("GFA00", "FFFFFF", "PLA", None, brand=None, is_bambu=False)]}}
app._fil_obs.clear()
observe(ext_only)
assert len(writes) == 1 and writes[0][1]["is_bambu"] is None, (
    f"the external holder wrote is_bambu={writes[0][1].get('is_bambu')!r}; it "
    f"cannot read a tag, so it must leave the stored value alone (None)")
print("an external spool leaves is_bambu alone - it cannot read a tag")

ams_untagged = frame(tray("GFA00", "FFFFFF", "PLA", None, brand=None, is_bambu=False))
app._fil_obs.clear()
observe(ams_untagged)
assert writes[0][1]["is_bambu"] == 0, "an untagged AMS tray stopped saying third-party"
print("an untagged spool in an AMS bay is still third-party")

# --- a real change still gets through --------------------------------------
app._fil_obs.clear()
observe(a)
changed = observe(frame(tray("GFA00", "000000", "PETG", "A00-K00")))
assert changed == 1, "a genuinely different filament was not written"
print("a real identity change is still written")

app._fil_obs.clear()
observe(a)
named = observe(frame(tray("GFA00", "000000", "PLA", "A00-K00",
                           color_name="Black")))
# color_name is part of the identity, so learning one is a real change
assert named == 1, "learning a colour name was swallowed"
print("learning a colour name is still written")

# --- what is stored is the canonical spelling ------------------------------
app._fil_obs.clear()
observe(frame(tray("GFA00", "000000", "PLA", "A00-K00")))
assert writes[0][1]["code"] == "A00-K0", (
    f"stored code is {writes[0][1]['code']!r}; the rest of the app compares "
    f"codes through norm_code, so the database should hold that form")
print("the code is stored in the form everything else compares by")

# --- and nothing else writes on a frame ------------------------------------
# The whole point is that an idle printer is quiet. If a new per-frame writer
# appears, this catches it as a rate rather than as a mystery on the NAS.
src = open(_src("app.py"), encoding="utf-8").read()
start = src.index("def on_message(")
body = src[start:src.index("\ndef ", start + 10)]
for writer in ("store.record(", "store.upsert_print(", "store.upsert_filament(",
               "store.set_setting(", "store.update_print_fields("):
    assert writer not in body, (
        f"{writer} was added directly to on_message, which runs about once a "
        f"second - it must go behind a gate like _maybe_record or _fil_obs")
print("on_message itself still calls no store writer directly")
print("ok")
