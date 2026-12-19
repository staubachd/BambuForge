"""An install from before there could be a second printer.

Nothing it recorded may change meaning: every print and every telemetry sample
it holds was the first printer's, a backup it wrote (which has no printer_id
column at all) must restore as the first printer's, and its settings must stay
where they are - the first printer reads the flat keys it always did. And a
second printer's credentials must stay out of a backup exactly as the first
one's do.
"""
import sys, os, json, sqlite3, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import backup
import config_store
import settings_schema
import storage

tmp = os.path.join(tempfile.mkdtemp(), "old.db")
con = sqlite3.connect(tmp)
con.execute("CREATE TABLE prints (job_id VARCHAR(32) PRIMARY KEY, name VARCHAR(255),"
            " started_at DOUBLE, ended_at DOUBLE, final_state VARCHAR(16), total_layers INT)")
con.execute("CREATE TABLE telemetry (id INTEGER PRIMARY KEY AUTOINCREMENT, ts DOUBLE NOT NULL,"
            " gcode_state VARCHAR(16), percent INT, layer INT, total_layers INT,"
            " bed_cur FLOAT, bed_tgt FLOAT, noz0 FLOAT, noz1 FLOAT, noz_tgt FLOAT,"
            " chamber FLOAT, fan_cooling INT, speed_mag INT, wifi_dbm INT)")
now = time.time()
con.execute("INSERT INTO prints VALUES ('old-1', 'a', ?, ?, 'FINISH', 10)", (now - 99, now))
con.execute("INSERT INTO telemetry (ts, gcode_state) VALUES (?, 'RUNNING')", (now - 5,))
con.commit(); con.close()

s = storage.Storage({"backend": "sqlite", "sqlite_path": tmp})
assert s.get_print("old-1")["printer_id"] == "p1", "an old print was not given to printer one"
assert [r["job_id"] for r in s.recent_prints(printer_id="p1")] == ["old-1"]
assert s.recent_prints(printer_id="p2") == []
assert len(s.history(hours=1, printer_id="p1")) == 1
assert s.history(hours=1, printer_id="p2") == []
print("an old database: every print and sample is the first printer's")

# --- an old backup restores as the first printer's -------------------------------
data = backup.export(s)
for row in data["tables"]["prints"]:
    row.pop("printer_id", None)          # what a backup from before looks like
    row["job_id"] = "restored-1"
fresh = storage.Storage({"backend": "sqlite",
                         "sqlite_path": os.path.join(tempfile.mkdtemp(), "new.db")})
backup.restore(fresh, data, mode="merge")
got = fresh.get_print("restored-1")
assert got and got["printer_id"] is None, got     # nothing invented in the row...
assert [r["job_id"] for r in fresh.recent_prints(printer_id="p1")] == ["restored-1"], \
    "...and still read as the first printer's"
assert fresh.count_prints(printer_id="p2") == 0 and fresh.count_prints(printer_id="p1") == 1
print("a backup without the column restores as the first printer's prints")

# --- the first printer's settings stay where they are -------------------------------
assert settings_schema.printer_prefix("p1") == ""
assert settings_schema.split_printer_path("ip") == ("p1", "ip")
assert settings_schema.split_printer_path("printer.p2.power.mqtt.password") == ("p2", "power.mqtt.password")
assert settings_schema.spec_for("printer.p2.access_code")["kind"] == "secret"
assert settings_schema.spec_for("printer.p2.nonsense") is None
assert settings_schema.spec_for("printer.P2.ip") is None, "an id that is not lowercase was accepted"
cfg = config_store.ConfigStore()
cfg.attach(s)
assert cfg.get("printers") is None and cfg.get("printer") is None, \
    "an install with one printer grew settings it never had"
print("the first printer keeps its flat settings; nothing is moved")

# --- a second printer's secrets stay out of a backup ---------------------------------
cfg.set("printers", ["p1", "p2"])
cfg.set("printer.p2.access_code", "11223344")
cfg.set("printer.p2.power.mqtt.password", "broker-two")
cfg.set("printer.p2.ip", "10.0.0.2")
out = json.dumps(backup.export(s))
assert "11223344" not in out and "broker-two" not in out, "a second printer's secret was exported"
assert "10.0.0.2" in out, "the second printer's address was not backed up"
assert "11223344" in json.dumps(backup.export(s, include_secrets=True))
print("the second printer's access code and broker password are left out like the first one's")
print("ok")
