"""A filament added by hand: no AMS, no print, no order.

The row has to behave like any other once it exists - priced, counted down,
merged with what the printer reports - without leaving traces where it has no
business, above all in the money spent.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import app

c = app.app.test_client()
store = app.store


def add(**kw):
    r = c.post("/api/filaments/add", json=kw)
    return r.status_code, r.get_json()


def rows():
    return {r["fkey"]: r for r in app._filament_stats()["filaments"]}


SPOOL = dict(type="pla", vendor="Testmaker", product="PLA Meta",
             color_name="Coffee Brown", color="#7c4b01", grams="1000", price_per_kg="12,50")

# --- it is there, complete, and is stock rather than a purchase ------------
before = app._filament_stats()["totals"]
code, d = add(**SPOOL)
assert code == 200 and d["ok"], d
K = d["fkey"]
row = rows()[K]
assert (row["vendor"], row["type"], row["product"], row["color_name"], row["color"]) == \
       ("Testmaker", "PLA", "PLA Meta", "Coffee Brown", "7C4B01"), row
assert row["left_g"] == 1000 and row["price_per_kg"] == 12.5, row
assert row["unused"] and row["manual"] and row["editable"], row
after = app._filament_stats()["totals"]
assert (after["spent"], after["orders"], after["bought_g"]) == \
       (before["spent"], before["orders"], before["bought_g"]), "it was logged as a purchase"
assert any(s["left_g"] == 1000 and "Coffee Brown" in s["name"] for s in app._mw_shelf()), \
    "the shelf MakerWorld is matched against does not know it"
print("added by hand:", K, "- on the shelf, nothing spent")

# --- the same one twice is refused, another maker's is not -----------------
n = len(rows())
code, d = add(**{**SPOOL, "vendor": " testmaker "})
assert code == 409 and len(rows()) == n, (code, d)
code, d = add(**{**SPOOL, "vendor": "Othermaker"})
assert code == 200 and d["fkey"] != K, d
print("a duplicate is a 409; the same colour from another maker is its own row")

# --- what is typed is checked, and a refusal stores nothing ----------------
n = len(rows())
for bad in ({}, {"type": "PLA"}, {"color": "112233"},
            {"type": "PLA", "color": "brown"}, {"type": "PLA", "color": "#12345678"},
            {"type": "PLA", "color": "112233", "grams": "-1"},
            {"type": "PLA", "color": "112233", "grams": "lots"},
            {"type": "PLA", "color": "112233", "grams": "nan"},
            {"type": "PLA", "color": "112233", "price_per_kg": "x"}):
    code, d = add(**bad)
    assert code == 400 and d["error"], (bad, code, d)
assert len(rows()) == n, "a refused filament was stored anyway"
print("nine kinds of nonsense refused, none stored")

# --- the optional half really is optional ----------------------------------
code, d = add(type="PETG", color="0A0B0C")
row = rows()[d["fkey"]]
assert row["left_g"] is None and row["price_per_kg"] is None and row["product"] == "PETG", row
code, d = add(type="TPU", color_name="Clear")
assert code == 200 and d["fkey"].endswith("|?") and rows()[d["fkey"]]["color"] is None, d
print("material and one colour are enough")

# --- the inline editors accept the made-up key -----------------------------
for path, body in (("identity", {"product": "PLA Meta 2"}), ("price", {"price_per_kg": 20}),
                   ("left", {"grams": 900})):
    r = c.post("/api/filaments/" + path, json={"fkey": K, **body})
    assert r.status_code == 200, (path, r.get_json())
row = rows()[K]
assert (row["product"], row["price_per_kg"], row["left_g"]) == ("PLA Meta 2", 20, 900), row

# --- the printer reports it under a profile of its own: offered, then merged
SEEN = "GFL99|7C4B01"
store.upsert_filament(SEEN, filament_id="GFL99", color="7C4B01", type="PLA", is_bambu=0)
now = time.time()
store.upsert_print(job_id="add-1", name="add-1", started_at=now + 1, ended_at=now + 2,
                   final_state="FINISH", total_layers=1)
store.update_print_fields("add-1", filament_cost=9.0, filament_detail=json.dumps([{
    "filament_id": "GFL99", "color": "7C4B01", "type": "PLA",
    "grams": 100.0, "cost": 9.0, "slot": 1}]))
sug = [s for s in app._filament_stats()["suggestions"] if s["from"] == SEEN]
assert sug and sug[0]["into"].startswith(app.MANUAL_KEY), f"not offered: {sug}"
r = c.post("/api/filaments/merge", json={"from": SEEN, "into": K})
assert r.status_code == 200 and r.get_json()["ok"], r.get_json()
row = rows()[K]
assert SEEN not in rows() and row["grams"] == 100 and row["left_g"] == 800, row
assert row["cost"] == 2.0, f"100 g at 20/kg is 2.00, not {row['cost']}"
assert not row["unused"], "printed with, and still called unused"
print("merged with what the printer saw: 900 g - 100 g = 800 g, at the typed price")

# --- and an unused one can be forgotten again ------------------------------
r = c.post("/api/filaments/delete", json={"fkey": d["fkey"]})
assert r.get_json()["ok"] and d["fkey"] not in rows()
print("ok")
