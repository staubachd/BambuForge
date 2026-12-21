"""Searching and filtering the print history.

The page only ever holds the prints it has loaded, so the server does the
narrowing - otherwise "no match" would mean "no match on the first page".
What has to hold:
  * each filter alone, and all of them together, return exactly the matches;
  * typed text is text: % and _ find a percent sign and an underscore;
  * upper and lower case do not matter, for umlauts either;
  * `total` and `sum` are about every match, not about the page;
  * paging through a filtered list neither skips nor repeats;
  * renaming a group takes the prints along that a filter is hiding.
"""
import sys, os, json, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app
from storage import Storage

# a database of its own, empty: this test counts rows
store = app.store = Storage({"backend": "sqlite", "sqlite_path": os.path.join(
    tempfile.mkdtemp(prefix="histsearch-"), "t.db")})
c = app.app.test_client()

T0 = 1_780_000_000
def add(job, name, day, state="FINISH", mats=("PLA",), ended=True, printer="p1", title=None):
    start = T0 + day * 86400
    store.upsert_print(job_id=job, name=name, started_at=start,
                       ended_at=start + 3600 if ended else None, final_state=state,
                       total_layers=10, energy_wh=100.0, cost=0.5, peak_w=1.0,
                       printer_id=printer, filament_cost=1.0, design_title=title,
                       filament_detail=json.dumps([{"slot": i, "type": m, "grams": 5}
                                                   for i, m in enumerate(mats)]))

add("a", "tower_v2_plate 1", 0, title="Hitster Tower")
add("b", "tower_v2_plate 2", 1, title="Hitster Tower", mats=("PLA", "PETG"))
add("c", "TÜRSCHILD Generator", 2, mats=("PLA-CF",))
add("d", "halter 100% infill", 3, state="FAILED", mats=("PETG",))
add("e", "halterX100 infill", 4, printer="p2")
add("f", "noch am Drucken", 5, state="RUNNING", ended=False)
store.set_print_label("e", "Küche links")
store.set_print_group(["a", "b", "e"], "Spieleabend")

def get(**q):
    r = c.get("/api/prints", query_string={"limit": 60, **q})
    assert r.status_code == 200, (q, r.status_code)
    return r.get_json()
def ids(**q):
    d = get(**q)
    got = "".join(sorted(r["job_id"] for r in d["prints"]))
    assert d["total"] == d["sum"]["prints"] == len(got), (q, d["total"], got)
    return got

for q, want in [
    ({}, "abcdef"),
    ({"q": "hitster"}, "ab"),              # the model's title
    ({"q": "plate 2"}, "ab"),              # every word, anywhere (v2)
    ({"q": "1 HITSTER"}, "a"),             # in any order and any field
    ({"q": "küche"}, "e"), ({"q": "KÜCHE"}, "e"),      # the user's own name
    ({"q": "türschild"}, "c"),
    ({"q": "spieleabend"}, "abe"),         # the group
    ({"q": "100%"}, "d"),                  # not "100 and then anything"
    ({"q": "r_v"}, "ab"), ({"q": "r_1"}, ""),
    ({"q": "!"}, ""), ({"q": "' OR 1=1 --"}, ""),
    ({"state": "finished"}, "abce"), ({"state": "failed"}, "d"), ({"state": "running"}, "f"),
    ({"state": "nonsense"}, "abcdef"),
    ({"material": "PLA"}, "abef"), ({"material": "PLA-CF"}, "c"), ({"material": "PETG"}, "bd"),
    ({"from": T0 + 86400, "to": T0 + 3 * 86400}, "bc"),  # the end is not in it
    ({"from": "abc", "to": "nan"}, "abcdef"), ({"to": "inf"}, "abcdef"),
    ({"grouped": 1}, "abe"), ({"grouped": 0}, "cdf"),
    ({"printer": "p2"}, "e"), ({"printer": "p1", "q": "spieleabend"}, "ab"),
    ({"q": "tower", "state": "finished", "material": "PETG", "from": T0, "grouped": 1}, "b"),
]:
    assert ids(**q) == want, f"{q}: got {ids(**q)!r}, wanted {want!r}"
print("every filter alone and combined returns exactly the matches")

d = get(q="spieleabend", limit=1)
assert len(d["prints"]) == 1 and d["total"] == 3
assert abs(d["sum"]["energy_wh"] - 300) < .1 and abs(d["sum"]["total_cost"] - 4.5) < .001, d["sum"]
walked = [get(q="spieleabend", limit=1, offset=o)["prints"][0]["job_id"] for o in range(3)]
assert walked == ["e", "b", "a"], walked
print("total and sum cover all matches, and paging walks through them once")

r = c.post("/api/prints/group", json={"group": "Spieleabend", "name": "Spiele"}).get_json()
assert r["ok"] and r["updated"] == 3, r
assert ids(q="spieleabend") == "" and ids(grouped=1) == "abe"
store.set_print_group(["c"], "spiele")          # another group, to the letter
r = c.post("/api/prints/group", json={"group": "Spiele", "name": ""}).get_json()
assert r["updated"] == 3 and ids(grouped=1) == "c", r
assert c.post("/api/prints/group", json={"group": "gone", "name": "x"}).status_code == 400
print("a group is renamed and dissolved whole, and only that group")

assert c.get("/api/stats").get_json()["materials"] == ["PETG", "PLA", "PLA-CF"]
print("the material filter offers what was printed")
print("ok")
