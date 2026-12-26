#!/usr/bin/env python3
"""
Normalize a Bambu Lab X2D MQTT 'report' payload into a clean, stable state dict
that the dashboard can consume, insulating the UI from Bambu's messy raw schema.

The X2D emits the standard Bambu schema plus dual-nozzle arrays and a heated
chamber, which this module flattens into predictable fields.

Run standalone to self-test against a captured sample:
    python bambu_state.py sample_report.json
"""
from __future__ import annotations

# gcode_state -> friendly label
GCODE_STATE = {
    "IDLE": "Idle", "PREPARE": "Preparing", "RUNNING": "Printing",
    "PAUSE": "Paused", "FINISH": "Finished", "FAILED": "Failed",
    "SLICING": "Slicing",
}
SPEED_LEVEL = {1: "Silent", 2: "Standard", 3: "Sport", 4: "Ludicrous"}

# Physical nozzle mapping - confirmed by watching the actual machine print.
# The firmware numbers its extruders the OPPOSITE way round from how the X2D is
# labelled: firmware id 1 is the main direct-drive nozzle that prints the part,
# and id 0 is the auxiliary Bowden-fed nozzle used for supports/second material.
# So we present id 1 first, as "Nozzle 1". Change only this block if that flips.
NOZZLE_ROLES = {1: ("Nozzle 1", "direct drive"), 0: ("Nozzle 2", "Bowden")}
NOZZLE_DISPLAY_ORDER = (1, 0)

# stg_cur -> what the machine is doing right now. This is the standard Bambu
# stage enum; unknown ids fall back to "Stage N" rather than lying.
STAGES = {
    -1: "Idle", 0: "Printing", 1: "Auto bed levelling", 2: "Heatbed preheating",
    3: "Sweeping XY mech mode", 4: "Changing filament", 5: "M400 pause",
    6: "Paused: filament runout", 7: "Heating hotend", 8: "Calibrating extrusion",
    9: "Scanning bed surface", 10: "Inspecting first layer",
    11: "Identifying build plate", 12: "Calibrating micro lidar",
    13: "Homing toolhead", 14: "Cleaning nozzle tip", 15: "Checking extruder temp",
    16: "Paused by user", 17: "Paused: front cover falling",
    18: "Calibrating micro lidar", 19: "Calibrating extrusion flow",
    20: "Paused: nozzle temp malfunction", 21: "Paused: bed temp malfunction",
    22: "Filament unloading", 23: "Paused: skipped step", 24: "Filament loading",
    25: "Calibrating motor noise", 26: "Paused: AMS lost",
    27: "Paused: low heat-break fan speed", 28: "Paused: chamber temp error",
    29: "Cooling chamber", 30: "Paused by user gcode", 31: "Motor noise showoff",
    32: "Paused: nozzle covered in filament", 33: "Paused: cutter error",
    34: "Paused: first layer error", 35: "Paused: nozzle clog",
}


def _fan_pct(v):
    """Bambu reports fan speed on a 0-15 scale, not 0-100."""
    n = _num(v)
    if n is None:
        return None
    return max(0, min(100, round(n / 15 * 100)))


def _num(v, default=None):
    """Bambu sends numbers as strings all over the place; coerce safely."""
    if v is None or v == "":
        return default
    try:
        f = float(v)
        return int(f) if f.is_integer() else f
    except (TypeError, ValueError):
        return default


def _temp_pair(v):
    """Decode an X2D temperature field into (current, target).

    Once a target is set the firmware packs both into one int as
    (target << 16) | current  e.g. 14418140 == 0xDC00DC == 220 C now / 220 C target.
    With no target it is just the current temperature (idle captures read 24, 23),
    which is what proves current lives in the LOW half. Real temperatures never
    reach 0xFFFF, so that bit is an unambiguous "is packed" marker.
    """
    n = _num(v)
    if n is None:
        return None, None
    try:
        iv = int(n)
    except (TypeError, ValueError):
        return n, 0
    if iv > 0xFFFF:
        return iv & 0xFFFF, iv >> 16
    return iv, 0


def _err_code(v):
    """Printer error fields are 0 when healthy; render the rest as hex, which is
    the form Bambu's error-code lookup uses."""
    n = _num(v)
    if n in (None, 0):
        return None
    try:
        return "0x%08X" % int(n)
    except (TypeError, ValueError):
        return str(v)


def _err_str(v):
    return None if v in (None, "", "0") else str(v)


def _hex6(color: str | None) -> str | None:
    """'F72323FF' (RGBA) -> '#F72323' for CSS; drop alpha. Empty -> None."""
    if not color or set(color) <= {"0"}:
        return None
    return "#" + color[:6].upper()


def _hms_code(entry: dict) -> str:
    """Build the canonical HMS_XXXX_XXXX_XXXX_XXXX code used by Bambu's wiki lookup."""
    attr = int(entry.get("attr", 0))
    code = int(entry.get("code", 0))
    return "%04X_%04X_%04X_%04X" % (
        (attr >> 16) & 0xFFFF, attr & 0xFFFF,
        (code >> 16) & 0xFFFF, code & 0xFFFF,
    )


def _trays(ams_unit: dict) -> list[dict]:
    out = []
    for t in ams_unit.get("tray", []):
        color = t.get("tray_color")
        # remaining % is all the printer gives; combine it with the spool's
        # nominal weight/length so it can be shown in grams and metres
        rem = _num(t.get("remain"))
        weight = _num(t.get("tray_weight"), 0) or 0
        length = _num(t.get("total_len"), 0) or 0
        known = rem is not None and rem >= 0
        out.append({
            "spool_weight_g": weight or None,
            "grams_left": round(rem / 100 * weight) if known and weight else None,
            "metres_left": round(rem / 100 * length / 1000, 1) if known and length else None,
            "id": _num(t.get("id")),
            "type": t.get("tray_type") or None,
            "brand": t.get("tray_sub_brands") or None,
            # Spool identity, used to name the colour and build a reorder link.
            # Both are also populated for third-party spools sliced with a Bambu
            # profile, so they are only trustworthy together with is_bambu.
            "filament_id": t.get("tray_info_idx") or None,   # SKU, e.g. GFA00
            "code": t.get("tray_id_name") or None,           # colour code, e.g. A00-W01
            "color": _hex6(color),
            "remain_pct": _num(t.get("remain")),  # -1 = unknown (non-Bambu spool)
            # Genuine Bambu spools carry an RFID tag; third-party ones report an
            # all-zero uid. The cloud can't tell them apart (it only sees the
            # slicer's filament profile), so this is the authoritative signal.
            "is_bambu": bool(t.get("tag_uid")) and set(str(t.get("tag_uid"))) != {"0"},
            "nozzle_min": _num(t.get("nozzle_temp_min")),
            "nozzle_max": _num(t.get("nozzle_temp_max")),
        })
    return out


# --- which AMS, which tray ---
# A tray's own id restarts at 0 in every unit, so on its own it names nothing
# once there are two. The printer counts straight through: units 0-3 have four
# trays each (0-15), an AMS HT has one and reports itself as unit 128 and up,
# its tray being that same number. `slot` below is that count plus one: 1-4 for
# the first AMS, 5-8 for the second, 129 for the first AMS HT.
AMS_HT_FIRST = 128


def tray_no(ams_id: int, tray_id: int) -> int:
    """The printer's machine-wide tray number (0-based) - what tray_now holds."""
    return ams_id if ams_id >= AMS_HT_FIRST else ams_id * 4 + tray_id


def unit_label(ams_id: int) -> str:
    """The name the printer and the slicer give a unit: A, B, ... or HT-A."""
    return ("HT-" + chr(65 + ams_id - AMS_HT_FIRST) if ams_id >= AMS_HT_FIRST
            else chr(65 + ams_id))


def _nozzle_trays(extruder: dict) -> dict | None:
    """{now, tar, pre} from a two-nozzle machine's own nozzles, or None when the
    report has no such thing.

    There each nozzle says what it holds as AMS id << 8 | tray, unit included.
    tray_now is one number for both nozzles and is not certain to carry the unit
    on these machines, so with a second AMS it could point at the wrong one.
    `state` says which nozzle is in use (bits 4-7) and which is next (8-11).
    """
    info = {_num(e.get("id"), i): e for i, e in enumerate(extruder.get("info") or [])}
    state = _num(extruder.get("state"))
    if len(info) < 2 or state is None:
        return None
    cur = (int(state) >> 4) & 0xF
    nxt = (int(state) >> 8) & 0xF
    if cur not in info or any(info[cur].get(k) is None for k in ("snow", "star", "spre")):
        return None

    def tray(ext, key):
        v = _num(info[ext].get(key))
        if v is None:
            return None
        ams_id, tr = int(v) >> 8, int(v) & 0xFF
        # 0xFF is no tray; units 254/255 are the external holders
        return None if tr == 0xFF or ams_id >= 254 else tray_no(ams_id, tr)

    return {"now": tray(cur, "snow"), "pre": tray(cur, "spre"),
            "tar": tray(nxt if nxt in info else cur, "star")}


def parse_report(raw: dict, single_nozzle: bool = False) -> dict:
    """raw = full JSON from device/<serial>/report. Returns normalized state.

    `single_nozzle` is the caller's knowledge of the machine, not something a
    report says. A one-nozzle printer (P2S, P1, A1, X1) may report no extruder
    array at all - its temperature is in the top-level nozzle_temper - and if
    it does report one, the X2D's reversed numbering must not be applied to
    it: its only nozzle would be called "Nozzle 2 (Bowden)". The X2D's top
    level carries a nozzle_temper too, so the report alone cannot tell the two
    apart.
    """
    p = raw.get("print", raw)  # some payloads nest under 'print'
    dev = p.get("device", {})

    # --- dual nozzle: per-extruder current + target temperature ---
    ext_info = (dev.get("extruder", {}) or {}).get("info", []) or []
    noz_info = (dev.get("nozzle", {}) or {}).get("info", []) or []
    by_id = {}
    for i, ext in enumerate(ext_info):
        meta = noz_info[i] if i < len(noz_info) else {}
        cur, tgt = _temp_pair(ext.get("temp"))
        fid = _num(ext.get("id"), i)
        by_id[fid] = {
            "id": fid,  # firmware extruder id - storage columns are keyed to this
            "temp": cur,
            "target": tgt,
            "type": meta.get("type") or p.get("nozzle_type"),
            "diameter": _num(meta.get("diameter")),
            "wear": _num(meta.get("wear")),
            # "heated" is the reliable in-use signal: nozzle.tar_id stays 0 even
            # when the *second* nozzle is the one printing, so it can't be used.
            "active": bool(tgt),
            # what this nozzle holds: AMS id << 8 | tray, 0xFFFF for nothing.
            # The printer never says how many filament changes a print makes;
            # watching this move is how they are counted when the sliced file
            # is not on the drive to say.
            "slot_now": _num(ext.get("snow")),
        }
    # --- one nozzle: the top-level fields, when there is no extruder array ---
    if single_nozzle and not by_id and p.get("nozzle_temper") is not None:
        cur = _num(p.get("nozzle_temper"))
        tgt = _num(p.get("nozzle_target_temper"))
        if cur is not None and cur > 0xFFFF:        # packed, as on the X2D
            cur, packed_tgt = _temp_pair(cur)
            tgt = packed_tgt if tgt is None else tgt
        by_id[0] = {"id": 0, "temp": cur, "target": tgt,
                    "type": p.get("nozzle_type"), "diameter": _num(p.get("nozzle_diameter")),
                    "wear": None, "active": bool(tgt), "slot_now": None}
    # emit in physical order (main nozzle first), labelled as the machine is
    nozzles = []
    if single_nozzle:
        for fid, n in sorted(by_id.items()):
            n["label"], n["role"] = "Nozzle", ""
            if n.get("diameter") is None:
                n["diameter"] = _num(p.get("nozzle_diameter"))
            nozzles.append(n)
        by_id = {}
    for fid in NOZZLE_DISPLAY_ORDER:
        n = by_id.pop(fid, None)
        if n:
            n["label"], n["role"] = NOZZLE_ROLES[fid]
            nozzles.append(n)
    for fid, n in sorted(by_id.items()):  # any unexpected extras keep firmware order
        n.setdefault("label", f"Nozzle {fid + 1}")
        n.setdefault("role", "")
        nozzles.append(n)
    # kept for compatibility; refers to whichever nozzle the firmware reports at top level
    active_target = _num(p.get("nozzle_target_temper"), 0)

    # --- chamber (heated, X2D) - can be packed the same way once it has a target ---
    chamber_cur, chamber_tgt = _temp_pair((dev.get("ctc", {}).get("info", {}) or {}).get("temp"))
    if single_nozzle and chamber_cur is None and p.get("chamber_temper") is not None:
        # an unheated chamber with a sensor reports a plain top-level reading
        chamber_cur, chamber_tgt = _num(p.get("chamber_temper")), None

    # --- AMS ---
    ams_units = []
    reported = p.get("ams", {}).get("ams", []) or []
    for i, unit in enumerate(reported):
        dry = unit.get("dry_setting", {}) or {}
        uid = int(_num(unit.get("id"), i))
        trays = _trays(unit)
        for tr in trays:
            if tr["id"] is None:
                continue
            tr["slot"] = tray_no(uid, int(tr["id"])) + 1
            # an AMS HT has one tray, so the unit's name is the tray's; a lone
            # AMS needs no letter
            tr["label"] = (unit_label(uid) if uid >= AMS_HT_FIRST else
                           (unit_label(uid) if len(reported) > 1 else "")
                           + str(int(tr["id"]) + 1))
        ams_units.append({
            "id": uid,
            "label": unit_label(uid),
            "humidity_pct": _num(unit.get("humidity_raw")),
            "temp": _num(unit.get("temp")),
            "trays": trays,
            "drying": {
                "active": bool(_num(unit.get("dry_time"), 0)),
                "minutes_left": _num(unit.get("dry_time"), 0),
                "target_temp": _num(dry.get("dry_temperature")),
                "duration_h": _num(dry.get("dry_duration")),
            },
        })
    ams_root = p.get("ams", {}) or {}

    def _tray_no(key):
        v = _num(ams_root.get(key))
        return None if v in (None, 255) else v

    by_nozzle = None if single_nozzle else _nozzle_trays(dev.get("extruder", {}) or {})
    if by_nozzle:
        active_tray, tray_target, tray_prev = (by_nozzle[k] for k in ("now", "tar", "pre"))
    else:
        active_tray = _tray_no("tray_now")
        tray_target = _tray_no("tray_tar")
        tray_prev = _tray_no("tray_pre")
    # tray_reading_bits is a hex mask of trays whose RFID is being read
    reading = str(ams_root.get("tray_reading_bits") or "0").strip("0") != ""
    changing = tray_target is not None and tray_target != active_tray

    # --- lights ---
    lights = {l.get("node"): l.get("mode") for l in p.get("lights_report", [])}

    # --- health / errors ---
    hms = [{"code": _hms_code(h), "raw_code": h.get("code"), "ts": h.get("ts_unix")}
           for h in p.get("hms", [])]

    # --- external (non-AMS) spool slots ---
    ext_spools = [t for t in _trays({"tray": p.get("vir_slot", [])}) if t.get("type")]

    # --- machine internals ---
    cam = (dev.get("cam", {}) or {})
    free_kb = _num(cam.get("tl_internal_free_kb"))
    total_kb = _num(cam.get("tl_internal_total_kb"))
    upg = p.get("upgrade_state", {}) or {}
    vent = ((p.get("3D", {}) or {}).get("ventobox", {}) or {})
    xcam = p.get("xcam", {}) or {}

    stage_id = _num(p.get("stg_cur"), -1)
    state = p.get("gcode_state", "")
    # MakerWorld reference: design_id maps to makerworld.com/models/<id>.
    # Self-sliced / local prints report "0" (or empty) — treat those as none.
    design_id = str(p.get("design_id") or "").strip()
    profile_id = str(p.get("profile_id") or "").strip()
    return {
        "printer": {
            "serial": raw.get("sn") or (p.get("upgrade_state", {}) or {}).get("sn"),
            "firmware": p.get("ver"),
            "wifi_dbm": _num((p.get("wifi_signal") or "").replace("dBm", "")),
            "print_type": p.get("print_type"),
        },
        "job": {
            "name": p.get("subtask_name") or None,
            "state": state,
            "state_label": GCODE_STATE.get(state, state.title() if state else "Unknown"),
            "percent": _num(p.get("mc_percent", p.get("percent")), 0),
            "layer": _num(p.get("layer_num")),
            "total_layers": _num(p.get("total_layer_num")),
            "remaining_min": _num(p.get("mc_remaining_time", p.get("remain_time"))),
            "stage_id": stage_id,
            "stage": STAGES.get(stage_id, f"Stage {stage_id}"),
            "file": p.get("gcode_file") or None,
            "task_id": p.get("subtask_id") or p.get("task_id"),
            "design_id": design_id if design_id and design_id != "0" else None,
            "profile_id": profile_id or None,
        },
        "temps": {
            "bed": {"cur": _num(p.get("bed_temper")), "target": _num(p.get("bed_target_temper"))},
            "chamber": {"cur": chamber_cur, "target": chamber_tgt},
            "nozzles": nozzles,
            "active_nozzle_target": active_target,
        },
        "speed": {
            "level": SPEED_LEVEL.get(_num(p.get("spd_lvl")), "?"),
            "magnitude_pct": _num(p.get("spd_mag")),
        },
        # all four fans, converted from Bambu's 0-15 scale to a percentage
        "fans": {
            "cooling": _fan_pct(p.get("cooling_fan_speed")),
            "aux1": _fan_pct(p.get("big_fan1_speed")),
            "aux2": _fan_pct(p.get("big_fan2_speed")),
            "heatbreak": _fan_pct(p.get("heatbreak_fan_speed")),
        },
        "lights": lights,
        "ams": {
            "units": ams_units, "active_tray": active_tray,
            "external": ext_spools,
            "tray_target": tray_target, "tray_prev": tray_prev,
            "changing": changing, "reading": reading,
            "status_raw": _num(p.get("ams_status")),
            # only the reliable signals get a label; ams_status is an
            # undocumented state machine, so it is passed through raw
            "activity": ("changing filament" if changing else
                         "reading RFID" if reading else "idle"),
        },
        "job_mapping": p.get("mapping") or [],
        "errors": {
            "print_error": _err_code(p.get("print_error")),
            "mc_code": _err_str(p.get("mc_print_error_code")),
            "fail_reason": _err_str(p.get("fail_reason")),
            "err": _err_str(p.get("err")),
        },
        "hms": hms,
        "machine": {
            "airduct_mode": _num((dev.get("airduct", {}) or {}).get("modeCur")),
            "vent_enabled": bool(vent.get("enable")),
            "vent_speed": _num(vent.get("speed")),
            "storage_free_kb": free_kb,
            "storage_total_kb": total_kb,
            "storage_used_pct": (round((total_kb - free_kb) / total_kb * 100)
                                 if free_kb is not None and total_kb else None),
            "firmware_update": upg.get("ota_new_version_number") or None,
            "firmware_update_ams": upg.get("ams_new_version_number") or None,
            "firmware_update_ext": upg.get("ext_new_version_number") or None,
            "upgrade_status": upg.get("status"),
            "plate_id": (dev.get("plate", {}) or {}).get("cur_id") or None,
            "plate_base": _num((dev.get("plate", {}) or {}).get("base")),
        },
        "ai": {
            "spaghetti": bool(xcam.get("spaghetti_detector")),
            "first_layer": bool(xcam.get("first_layer_inspector")),
            "buildplate_marker": bool(xcam.get("buildplate_marker_detector")),
            "monitoring": bool(xcam.get("printing_monitor")),
            "auto_halt": bool(xcam.get("print_halt")),
            "sensitivity": xcam.get("halt_print_sensitivity"),
        },
        "camera": {
            "resolution": p.get("ipcam", {}).get("resolution"),
            "rtsp_enabled": p.get("ipcam", {}).get("rtsp_url") not in (None, "disable"),
        },
        # The printer reports how full its storage is, under the timelapse keys
        # that use it - `tl_external_*` is the USB drive, `tl_internal_*` the
        # board's own flash. This is the only source for the drive's SIZE: FTP
        # can list what is on it but has no command for capacity (this server
        # offers no AVBL and no SITE), so summing file sizes would say how much
        # we can see, never how much is there.
        #
        # `sdcard` is the printer's own word for "a drive is present"; the X2D
        # has no card slot, only USB. Both external figures read 0 with nothing
        # plugged in, which is why the flag is carried separately - 0 free and
        # "no drive" are not the same thing.
        "storage": _storage(p),
    }


def _storage(p: dict) -> dict:
    cam = p.get("ipcam") or {}
    ext_total, ext_free = _num(cam.get("tl_external_total_kb")), _num(cam.get("tl_external_free_kb"))
    int_total, int_free = _num(cam.get("tl_internal_total_kb")), _num(cam.get("tl_internal_free_kb"))

    def block(total, free):
        if not total:
            return None
        return {"total_kb": total, "free_kb": free,
                "used_kb": (total - free) if free is not None else None}

    return {
        "present": bool(p.get("sdcard")),
        "external": block(ext_total, ext_free),
        "internal": block(int_total, int_free),
    }


if __name__ == "__main__":
    import json
    import sys

    path = sys.argv[1] if len(sys.argv) > 1 else "samples/sample_report.json"
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)

    s = parse_report(raw)
    print(json.dumps(s, indent=2, ensure_ascii=False))

    # sanity checks against the known sample
    j = s["job"]
    print("\n--- self-check ---")
    print(f"state:        {j['state_label']}  ({j['percent']}%)")
    print(f"nozzles:      {[ (n['id'], n['temp'], 'ACTIVE' if n['active'] else '') for n in s['temps']['nozzles'] ]}")
    print(f"chamber:      {s['temps']['chamber']['cur']} C")
    print(f"ams trays:    {[ (t['type'], t['color'], t['remain_pct']) for t in s['ams']['units'][0]['trays'] ]}")
    print(f"hms warnings: {[ h['code'] for h in s['hms'] ]}")
    assert len(s['temps']['nozzles']) == 2, "X2D should have 2 nozzles"
    print("OK: dual-nozzle parse verified")

    # A one-nozzle printer (P2S): no extruder array, temperatures at the top
    # level. Synthetic until a real P2S report is captured into samples/.
    one = {"print": {"gcode_state": "RUNNING", "nozzle_temper": 218.5,
                     "nozzle_target_temper": 220, "nozzle_diameter": "0.4",
                     "nozzle_type": "hardened_steel", "bed_temper": 60,
                     "bed_target_temper": 60, "chamber_temper": 31}}
    s1 = parse_report(one, single_nozzle=True)
    nz = s1["temps"]["nozzles"]
    assert len(nz) == 1, f"one nozzle expected, got {nz}"
    assert nz[0]["temp"] == 218.5 and nz[0]["target"] == 220 and nz[0]["active"], nz
    assert nz[0]["label"] == "Nozzle" and nz[0]["diameter"] == 0.4, nz
    assert s1["temps"]["chamber"]["cur"] == 31, s1["temps"]["chamber"]
    # ...and the same report read as an X2D invents no nozzle
    assert parse_report(one)["temps"]["nozzles"] == [], "the X2D path changed"
    # a single-nozzle printer that does send an extruder array is not
    # renamed by the X2D's reversed numbering
    s2 = parse_report({"print": {"device": {"extruder": {"info": [
        {"id": 0, "temp": 200}]}}}}, single_nozzle=True)
    assert [n["label"] for n in s2["temps"]["nozzles"]] == ["Nozzle"], s2["temps"]
    # and the X2D sample read as an X2D is exactly what it was
    assert parse_report(raw) == s
    print("OK: single-nozzle parse verified")

    # An AMS beside an AMS HT. Units, ids, humidity and temperature as a real
    # X2D reported them; which tray feeds is synthetic.
    def two(now=65535, tar=65535, cur=1, nxt=1, tray_now="255"):
        return {"print": {
            "ams": {"tray_now": tray_now, "tray_tar": tray_now, "tray_pre": "255", "ams": [
                {"id": "0", "humidity_raw": "35", "temp": "23.0",
                 "tray": [{"id": str(i), "tray_type": "PLA"} for i in range(4)]},
                {"id": "128", "humidity_raw": "56", "temp": "17.6",
                 "tray": [{"id": "0", "tray_type": "PLA"}]}]},
            "device": {"extruder": {"state": 2 | cur << 4 | nxt << 8, "info": [
                {"id": 0, "snow": 65535, "star": 65535, "spre": 65535},
                {"id": 1, "snow": now, "star": tar, "spre": 65279}]}}}}
    a = parse_report(two())["ams"]
    assert [(t["slot"], t["label"]) for u in a["units"] for t in u["trays"]] == [
        (1, "A1"), (2, "A2"), (3, "A3"), (4, "A4"), (129, "HT-A")], a["units"]
    assert [(u["label"], u["humidity_pct"], u["temp"]) for u in a["units"]] == [
        ("A", 35, 23), ("HT-A", 56, 17.6)], a["units"]
    assert a["active_tray"] is None and not a["changing"], a
    # the nozzle's word carries the unit, even where tray_now would not
    a = parse_report(two(128 << 8, 128 << 8, tray_now="0"))["ams"]
    assert a["active_tray"] == 128 and not a["changing"], a
    a = parse_report(two(2, 128 << 8))["ams"]
    assert (a["active_tray"], a["tray_target"], a["changing"]) == (2, 128, True), a
    # external holder and unloaded are no tray; an idle machine names no next nozzle
    for none in (255 << 8, 254 << 8, 0xFEFF, 0xFFFF):
        assert parse_report(two(none, none, nxt=14))["ams"]["active_tray"] is None, none
    # one nozzle: tray_now, which numbers the AMS HT the same way
    assert parse_report(two(tray_now="128"), single_nozzle=True)["ams"]["active_tray"] == 128
    # and one AMS on its own keeps plain numbers, as before
    assert [t["label"] for t in s["ams"]["units"][0]["trays"]] == ["1", "2", "3", "4"]
    assert s["ams"]["active_tray"] == 2, s["ams"]["active_tray"]
    print("OK: AMS HT parse verified")
