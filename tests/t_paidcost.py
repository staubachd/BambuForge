"""Beside the list-price cost, every print also reports what it cost at the
price actually PAID - order discounts applied.

The stored figure stays at list price (that is what replacing the spool costs,
and what a quote must be built on); the paid figure is a second number derived
at read time, so a newly logged order changes it without re-costing anything.
Only lines priced from an order get the discount: a hand-set price already is
what was paid, and a brand x material guess knows nothing about discounts.
"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import app

c = app.app.test_client()
for p in app.store.all_prints():
    app.store.delete_print(p["job_id"])
for p in app.store.all_purchases():
    app.store.delete_purchase(p["id"])

# two orders of PLA Basic (GFA00): 2 spools at 24.99 list for 39.98 (20 % off),
# then 1 spool at full price -> paid/list = (39.98 + 24.99) / (3 * 24.99)
app.store.add_purchase(code="A00-K0", product="PLA Basic", color_name="Black",
                       spools=2, grams_each=1000, list_price=24.99, total_price=39.98,
                       currency="EUR", ordered_at=time.time() - 86400 * 30)
app.store.add_purchase(code="A00-K0", product="PLA Basic", color_name="Black",
                       spools=1, grams_each=1000, list_price=24.99, total_price=24.99,
                       currency="EUR", ordered_at=time.time() - 86400)
app._rebuild_order_prices()
ratio = (39.98 + 24.99) / (3 * 24.99)
print("ratio GFA00:", app._ORDER_PAID_RATIO.get("GFA00"), "expected", round(ratio, 6))
assert abs(app._ORDER_PAID_RATIO["GFA00"] - ratio) < 1e-5


def seed(job, lines, manual=None):
    app.store.upsert_print(job_id=job, name=job, started_at=time.time() - 3600,
                           ended_at=time.time(), final_state="FINISH", total_layers=10,
                           energy_wh=100, cost=0.10, peak_w=90)
    detail = [{"slot": i + 1, "type": "PLA", "filament_id": sku, "code": None,
               "color": "000000", "brand": "Bambu", "grams": g, "per_kg": kg,
               "rule": rule, "cost": round(g / 1000 * kg, 4)}
              for i, (sku, g, kg, rule) in enumerate(lines)]
    total = sum(d["cost"] for d in detail)
    if manual:
        total *= manual / sum(d["grams"] for d in detail)
    app.store.update_print_fields(job, filament_detail=json.dumps(detail),
                                  filament_g=sum(d["grams"] for d in detail),
                                  filament_g_manual=manual,
                                  filament_cost=round(total, 4))


# A: one line priced from the order -> discounted
seed("A", [("GFA00", 100.0, 24.99, "order GFA00")])
# B: order line + hand-set line -> only the order line is discounted
seed("B", [("GFA00", 100.0, 24.99, "order GFA00"), ("GFL99", 50.0, 12.0, "set by hand")])
# C: matrix guess -> no discount known, paid == list
seed("C", [("GFA00", 100.0, 20.0, "Bambu PLA")])
# D: manual grams override (200 g instead of 100 g) carries over
seed("D", [("GFA00", 100.0, 24.99, "order GFA00")], manual=200.0)

rows = {r["job_id"]: r for r in c.get("/api/prints?limit=50").get_json()["prints"]}
for j in "ABCD":
    r = rows[j]
    print(j, "list", r["filament_cost"], "paid", r["filament_cost_paid"],
          "total", r["total_cost"], "total paid", r["total_cost_paid"])

assert abs(rows["A"]["filament_cost_paid"] - 2.499 * ratio) < 1e-3
assert abs(rows["A"]["total_cost_paid"] - (0.10 + 2.499 * ratio)) < 1e-3
assert abs(rows["B"]["filament_cost_paid"] - (2.499 * ratio + 0.6)) < 1e-3
assert rows["C"]["filament_cost_paid"] == rows["C"]["filament_cost"]
assert abs(rows["D"]["filament_cost_paid"] - 4.998 * ratio) < 1e-3
# the stored, list-price figure is untouched
assert abs(rows["A"]["filament_cost"] - 2.499) < 1e-4

tt = c.get("/api/stats").get_json()["totals"]
want = sum(rows[j]["filament_cost_paid"] for j in "ABCD")
print("stats material", tt["material_cost"], "paid", tt["material_cost_paid"])
assert abs(tt["material_cost_paid"] - want) < 1e-3
assert abs(tt["total_cost_paid"] - (tt["power_cost"] + want)) < 1e-3
assert tt["material_cost_paid"] < tt["material_cost"]

# turning the discount off (no orders) brings paid back to list
for p in app.store.all_purchases():
    app.store.delete_purchase(p["id"])
app._rebuild_order_prices()
r = {r["job_id"]: r for r in c.get("/api/prints").get_json()["prints"]}["A"]
assert r["filament_cost_paid"] == r["filament_cost"], r
print("ok")
