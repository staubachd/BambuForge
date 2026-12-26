"""An AMS HT beside an AMS: its one tray must not be taken for slot 1.

A tray's own id restarts at 0 in every unit. The snapshot of what the AMS held
while a print ran was keyed by that id, so the AMS HT (unit 128, tray 0) would
overwrite slot 1 of the AMS next to it: grams, price and "genuine Bambu spool"
of slot 1 taken from another spool. Same for the Filament page's slot column
and for assigning a filament, which would have gone to the wrong unit.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app
import bambu_state


def tr(i, sku, color, code, tag="AB12"):
    return {"id": str(i), "tray_type": "PLA", "tray_info_idx": sku, "tray_color": color + "FF",
            "tray_id_name": code, "tag_uid": tag, "remain": 50, "tray_weight": "1000"}


STATE = bambu_state.parse_report({"print": {"ams": {"tray_now": "255", "ams": [
    {"id": "0", "humidity_raw": "35", "tray": [
        tr(0, "GFA01", "757575", "A01-D0"), tr(1, "GFA00", "FFFFFF", "A00-W1"),
        tr(2, "GFA01", "DE4343", "A01-R1"), tr(3, "GFA01", "000000", "A01-K1")]},
    {"id": "128", "humidity_raw": "56", "tray": [
        tr(0, "GFA00", "000000", "A00-K0", tag="0000000000000000")]}]}}})

# 1. five spools, five slots
slots = app._ams_slot_map(STATE)
print("snapshot:", {k: v["code"] for k, v in slots.items()})
assert {k: v["code"] for k, v in slots.items()} == {
    "1": "A01-D0", "2": "A00-W1", "3": "A01-R1", "4": "A01-K1", "129": "A00-K0"}, slots
genuine = app._ams_bambu_map(STATE)
assert genuine == {"1": True, "2": True, "3": True, "4": True, "129": False}, genuine

# 2. a finished print: a matte black in the AMS, a basic black in the HT, and the
#    cloud saying "slot 1" for everything. The profile tells the blacks apart.
def run(job, sku):
    app.store.upsert_print(job_id=job, name="Test", started_at=time.time() - 3600,
                           ended_at=time.time(), final_state="FINISH", total_layers=100,
                           energy_wh=100, cost=0.03, peak_w=90)
    app.store.update_print_fields(job, ams_slots=json.dumps(slots), ams_bambu=json.dumps(genuine))
    assert app._apply_cloud_task({"id": job, "status": 2, "weight": 10.0, "amsDetailMapping": [
        {"slotId": 0, "filamentId": sku, "filamentType": "PLA",
         "targetColor": "#000000FF", "weight": 10.0}]})
    return json.loads(app.store.get_print(job)["filament_detail"])[0]


d = run("ht-basic", "GFA00")
print("black, Basic profile:", d["slot"], d["code"], d["brand"])
assert (d["slot"], d["code"], d["brand"]) == (129, "A00-K0", "third-party"), d
d = run("ht-matte", "GFA01")
print("black, Matte profile:", d["slot"], d["code"], d["brand"])
assert (d["slot"], d["code"], d["brand"]) == (4, "A01-K1", "Bambu"), d

# 3. the same choice while it is still printing
p = app.PRIMARY
p.print_row["stored"] = {"ams_slots": json.dumps(slots), "ams_bambu": json.dumps(genuine)}
for sku, want in (("GFA00", 129), ("GFA01", 4), ("GFA02", 4)):
    p.live_cost_cache.update(job_id="live", material=None)
    got = app._live_material("live", {"filaments": [
        {"slot": 1, "color": "#000000", "code": sku, "type": "PLA", "grams": 10}]}, p)
    assert got["spools"][0]["slot"] == want, (sku, got)
print("live cost: each black finds its own tray")

# 4. the Filament page and the MakerWorld match name the unit
with p.state_lock:
    p.state.clear()
    p.state.update(json.loads(json.dumps(STATE)))
rows = {f["fkey"]: f for f in app._filament_stats()["filaments"]}
places = [(q["slot"], q["label"]) for f in rows.values() for q in f["places"]
          if q["printer"] in (None, p.name) and not q["external"]]
print("places:", sorted(places))
assert (129, "HT-A") in places and (4, "A4") in places, places
assert [t["label"] for t in app._mw_trays(p)] == ["A1", "A2", "A3", "A4", "HT-A"]

# 5. assigning: slot 129 is unit 128, tray 0; slot 1 stays unit 0, tray 0
sent = []
class Client:
    def publish(self, topic, payload): sent.append(json.loads(payload)["print"])
p.mqtt_client = Client()
app.CONFIG.set("filament.allow_slot_assign", True)
try:
    c = app.app.test_client()
    for slot in (129, 1, 4):
        r = c.post("/api/ams/filament", json={"slot": slot, "type": "PLA", "color": "112233"})
        assert r.status_code == 200, r.get_json()
    assert c.post("/api/ams/filament", json={"slot": 5, "type": "PLA",
                                             "color": "112233"}).status_code == 400
finally:
    app.CONFIG.clear("filament.allow_slot_assign")
print("assign:", [(s["ams_id"], s["tray_id"]) for s in sent])
assert [(s["ams_id"], s["tray_id"]) for s in sent] == [(128, 0), (0, 0), (0, 3)], sent
print("ok")
