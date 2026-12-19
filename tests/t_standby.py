"""The plug's pace, and what it drew while nothing printed.

Two promises. Reading the plug slows down when nothing prints and nobody is
looking - but never while a print runs, in its cool-down after, or while a
page is open, and not at all when the Settings page says so. And standby is
the plug's own monthly total minus what the prints drew, per printer, never
below zero, with an average idle draw over the hours the plug was on.
"""
import sys, os, time, queue
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from datetime import datetime

import app

c = app.app.test_client()
store, CONFIG = app.store, app.CONFIG
p = app.PRIMARY

# --- the pace ----------------------------------------------------------------
CONFIG.set("power.poll_sec", 20)
p.state["job"] = {"state": "IDLE"}
p.last_busy = 0.0
with app._subs_lock:
    app._subscribers.clear()

assert app._plug_pace(p) == 300.0, "the idle default is not every 5 minutes"
for idle, want in (("always", 20.0), ("60", 60.0), ("900", 900.0), ("viewing", None)):
    CONFIG.set("power.idle_poll", idle)
    assert app._plug_pace(p) == want, (idle, app._plug_pace(p))
print("idle: as set on the Settings page, 'only while the page is open' is no reading")

# while printing, after it, and while somebody looks: the full rate, whatever is set
p.state["job"] = {"state": "RUNNING"}
assert app._plug_pace(p) == 20.0, "a running print is read at the idle pace"
p.state["job"] = {"state": "FINISH"}
p.last_busy = time.time() - 60
assert app._plug_pace(p) == 20.0, "the cool-down after a print is read at the idle pace"
p.last_busy = 0.0
assert app._plug_pace(p) is None
q = queue.Queue()
with app._subs_lock:
    app._subscribers.append(q)
assert app._plug_pace(p) == 20.0, "an open page shows a reading minutes old"
with app._subs_lock:
    app._subscribers.remove(q)
CONFIG.clear("power.idle_poll")
print("printing, its cool-down and an open page are always read at the full rate")

# a frame that says printing marks the printer busy, so the plug wakes at once
class Msg:
    def __init__(self, d):
        import json
        self.payload = json.dumps(d).encode()

app.on_message(None, p, Msg({"print": {"gcode_state": "PREPARE", "subtask_id": "sb-0"}}))
assert time.time() - p.last_busy < 5, "a print starting did not mark the printer busy"
store.delete_print("sb-0")
p.last_busy = 0.0
print("a print starting is noticed on its first report")

# --- standby -----------------------------------------------------------------
CONFIG.set("cost.price_per_kwh", 0.30)
now = datetime.now()
this = now.strftime("%Y-%m")
y, m = now.year, now.month
last = f"{y - 1}-12" if m == 1 else f"{y}-{m - 1:02d}"
last_ts = datetime(y - 1, 12, 15).timestamp() if m == 1 else datetime(y, m - 1, 15).timestamp()

for j in ("sb-1", "sb-2", "sb-3"):
    store.delete_print(j)
# this month: 1 h of printing, 300 Wh; last month: 2 prints, 900 Wh in all
store.upsert_print(job_id="sb-1", name="a", started_at=time.time() - 7200,
                   ended_at=time.time() - 3600, final_state="FINISH", energy_wh=300.0,
                   printer_id="p1")
store.upsert_print(job_id="sb-2", name="b", started_at=last_ts, ended_at=last_ts + 3600,
                   final_state="FINISH", energy_wh=500.0, printer_id="p1")
store.upsert_print(job_id="sb-3", name="c", started_at=last_ts + 86400,
                   ended_at=last_ts + 90000, final_state="FINISH", energy_wh=400.0,
                   printer_id="p1")
everything = store.all_prints()
mine_this = sum(r.get("energy_wh") or 0 for r in everything
                if r.get("started_at") and datetime.fromtimestamp(r["started_at"]).strftime("%Y-%m") == this
                and (r.get("printer_id") or "p1") == "p1")

# the plug says: this month 300 Wh more than the prints, last month 2100 Wh in all
p.power.update(months={last: 2100, this: 1}, month_wh=mine_this + 300.0,
               month_runtime_min=(10 + 1) * 60)   # on 11 h, 1 h of it printing
sb = {x["id"]: x for x in app._standby_block(store.all_prints())}["p1"]
cur = sb["this_month"]
assert cur["month"] == this and cur["standby_wh"] == 300.0, cur
assert cur["standby_cost"] == 0.09, cur
assert sb["idle_avg_w"] is not None and abs(sb["idle_avg_w"] - 30.0) < 1.0, sb["idle_avg_w"]
prev = next(x for x in sb["months"] if x["month"] == last)
mine_last = sum(r.get("energy_wh") or 0 for r in store.all_prints()
                if r.get("started_at") and datetime.fromtimestamp(r["started_at"]).strftime("%Y-%m") == last
                and (r.get("printer_id") or "p1") == "p1")
assert prev["print_wh"] == round(mine_last, 1) and prev["standby_wh"] == round(2100 - mine_last, 1), prev
print(f"this month: {cur['standby_wh']} Wh standby, about {sb['idle_avg_w']} W idle; "
      f"last month {prev['standby_wh']} Wh")

# months before the plug was in use (0 Wh) are left off the end of the list
p.power.update(months={last: 2100, "2001-01": 0, "2001-02": 0})
sb = {x["id"]: x for x in app._standby_block(store.all_prints())}["p1"]
assert not any(x["month"].startswith("2001") for x in sb["months"]), sb["months"]
print("months before the plug was in use are not listed")

# the live month total beats the series, and standby never goes negative
p.power.update(months={this: 99999}, month_wh=10.0)
cur = {x["id"]: x for x in app._standby_block(store.all_prints())}["p1"]["this_month"]
assert cur["plug_wh"] == 10.0 and cur["standby_wh"] == 0.0, cur
print("the plug's live month total is used, and standby is never below zero")

# a printer whose plug never reported is left out; the stats carry the block
p.power.update(months={}, month_wh=None)
assert app._standby_block(store.all_prints()) == []
p.power.update(months={last: 2100}, month_wh=mine_this + 300.0)
st = c.get("/api/stats").get_json()
assert st["standby"] and st["standby"][0]["id"] == "p1", st.get("standby")
assert c.get("/api/stats?printer=p9").get_json()["standby"] == []
print("the statistics carry standby per printer, and narrow with the printer filter")

# the plug's months stay out of the live state: they are not worth every frame
app.on_message(None, p, Msg({"print": {"gcode_state": "IDLE"}}))
assert "months" not in (p.state.get("power") or {}), "the monthly series rides on every frame"

for j in ("sb-1", "sb-2", "sb-3"):
    store.delete_print(j)
p.power.update(months={}, month_wh=None, month_runtime_min=None)
CONFIG.clear("power.poll_sec")
CONFIG.clear("cost.price_per_kwh")
print("ok")
