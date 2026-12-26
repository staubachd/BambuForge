"""Merging two filaments must not rename the one folded in.

A merged spool in the AMS is shown under the surviving row's name. The AMS
observer then stored that shown name on the spool's own row, so undoing the
merge left a PLA Matte "Anthrazit" called "Schwarz", after the PLA Basic it had
been merged with - although unmerging promises to put everything back.
"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app

MATTE, BASIC = "GFA01|000000", "GFA00|000000"
c = app.app.test_client()
app._learn_color("A01-K1", "Anthrazit")
app._learn_color("A00-K0", "Schwarz")
for fkey, sku, code, line, name in ((MATTE, "GFA01", "A01-K1", "PLA Matte", "Anthrazit"),
                                    (BASIC, "GFA00", "A00-K0", "PLA Basic", "Schwarz")):
    app.store.set_filament_alias(fkey, None)
    app.store.upsert_filament(fkey, filament_id=sku, type="PLA", color="000000", code=code,
                              product=line, color_name=name, is_bambu=1)
app._rebuild_filament_meta()


def frame():
    """One report with the matte spool in the AMS; returns the name shown."""
    s = {"ams": {"units": [{"id": 0, "trays": [
        {"id": 0, "slot": 1, "type": "PLA", "brand": "PLA Matte", "filament_id": "GFA01",
         "color": "#000000", "code": "A01-K1", "is_bambu": True, "remain_pct": 100}]}],
        "external": []}}
    app._fil_obs.clear()
    app._enrich_ams(s)
    app._observe_filaments(s)
    return s["ams"]["units"][0]["trays"][0]["color_name"]


def stored():
    return next(f["color_name"] for f in app.store.all_filaments() if f["fkey"] == MATTE)


def merge(into):
    r = c.post("/api/filaments/merge", json={"from": MATTE, "into": into})
    assert r.get_json()["ok"], r.get_json()


assert (frame(), stored()) == ("Anthrazit", "Anthrazit")
merge(BASIC)
shown = frame()
print("merged: shown as", shown, "- stored as", stored())
assert shown == "Schwarz", "a merged spool is shown under the surviving name"
assert stored() == "Anthrazit", "the merge renamed the folded-in filament"
merge("")
assert (frame(), stored()) == ("Anthrazit", "Anthrazit"), (frame(), stored())
print("unmerged:", stored())

# a row an older version had already renamed is repaired when it is released
merge(BASIC)
app.store.set_filament_identity(MATTE, color_name="Schwarz")
merge("")
assert (frame(), stored()) == ("Anthrazit", "Anthrazit"), (frame(), stored())
print("damaged earlier, repaired on release:", stored())

# a name typed by hand is kept through it all
r = c.post("/api/filaments/identity", json={"fkey": MATTE, "color_name": "Kohlschwarz"})
assert r.get_json()["ok"], r.get_json()
merge(BASIC); frame(); merge("")
assert (frame(), stored()) == ("Kohlschwarz", "Kohlschwarz"), (frame(), stored())
print("typed by hand, still:", stored())
print("ok")
