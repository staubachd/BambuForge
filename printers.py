"""One object per printer.

Until there was a second printer, everything the app knew about "the printer"
was a module-level global in app.py: the latest state, the print being watched,
the energy it has used, the MQTT client, the plug's reading. Each of those is
per machine, so they live here now, one set per printer, and app.py's functions
are handed the printer they are about.

What is NOT here is shared by the workshop: the filament stock, purchases,
notes, prices, the cloud account, the recording mode. Two printers print from
one shelf.

The first printer keeps the settings it always had (flat paths such as `ip`
and `power.host`); printers two onwards keep the same settings under
`printer.<id>.` - see settings_schema.PRINTER_GROUPS.
"""
from __future__ import annotations

import threading

import settings_schema

PRIMARY = settings_schema.PRIMARY

# Model -> the maintenance it needs. Intervals are cumulative PRINT hours and
# every one is editable from the page; the defaults convert Bambu's calendar
# advice (regular use, ~1-5 h a day) at about 3 h a day.
_WIKI = "https://wiki.bambulab.com/en"
MAINTENANCE = {
    "X2D": {
        "url": f"{_WIKI}/x2d/maintenance/periodic-maintenance",
        "tasks": [
            {"key": "clean_general", "hours": 50,
             "name": "General clean (dust, debris, build plate)", "url": None},
            {"key": "lube_xy", "hours": 180, "name": "Clean & lubricate the X/Y axes",
             "url": f"{_WIKI}/p2s/maintenance/lubricate-x-y-z-axis"},
            {"key": "lube_idler", "hours": 270, "name": "Lubricate the X/Y idler pulleys",
             "url": f"{_WIKI}/p2s/maintenance/idler-pulley-lubrication"},
            {"key": "lube_z", "hours": 360, "name": "Clean & lubricate the Z lead screws",
             "url": f"{_WIKI}/p2s/maintenance/lubricate-x-y-z-axis"},
            {"key": "clean_fans", "hours": 200, "name": "Clean fans & air filter", "url": None},
            {"key": "nozzle_coldpull", "hours": 250,
             "name": "Hotend cold pull / nozzle clean", "url": None},
        ],
    },
    # Same jobs and intervals as the X2D to begin with - nothing is known yet
    # about how this one wears, and every interval is editable on the page.
    # The links go to Bambu's P2S guides, where the X2D's already pointed.
    "P2S": {
        "url": f"{_WIKI}/p2s/maintenance",
        "tasks": [
            {"key": "clean_general", "hours": 50,
             "name": "General clean (dust, debris, build plate)", "url": None},
            {"key": "lube_xy", "hours": 180, "name": "Clean & lubricate the X/Y axes",
             "url": f"{_WIKI}/p2s/maintenance/lubricate-x-y-z-axis"},
            {"key": "lube_idler", "hours": 270, "name": "Lubricate the X/Y idler pulleys",
             "url": f"{_WIKI}/p2s/maintenance/idler-pulley-lubrication"},
            {"key": "lube_z", "hours": 360, "name": "Clean & lubricate the Z lead screws",
             "url": f"{_WIKI}/p2s/maintenance/lubricate-x-y-z-axis"},
            {"key": "clean_fans", "hours": 200, "name": "Clean fans & air filter", "url": None},
            {"key": "nozzle_coldpull", "hours": 250,
             "name": "Hotend cold pull / nozzle clean", "url": None},
        ],
    },
}


# What the report alone cannot say about a machine.
#
# One nozzle: the X2D's reversed two-nozzle numbering must not be applied, and
# the temperature may only be in the top-level fields (bambu_state.parse_report).
SINGLE_NOZZLE = {"P2S", "P1S", "P1P", "A1", "A1 MINI", "A1MINI", "X1", "X1C", "X1E", "H2S"}
# Sends only what changed: the P1 and A1 series push a full report on request
# and deltas after that, so each frame is merged into what is already known
# instead of replacing it. The X2D sends whole reports and is left exactly as
# it was. For the P2S this is the cautious guess - merging full reports is
# harmless, replacing state with deltas is not - and is to be confirmed with
# a captured report once it is here.
MERGES_FRAMES = {"P2S", "P1S", "P1P", "A1", "A1 MINI", "A1MINI"}
# TLS no newer than 1.2: P2S firmware 01.02.00.00 never answers a TLS 1.3
# ClientHello, so a default handshake hangs until it times out (ha-bambulab
# caps every connection for this reason). Capped for the P2S only - the X2D
# works as it is and is left alone.
TLS12_ONLY = {"P2S"}


def _norm_model(model: str | None) -> str:
    return (model or "").strip().upper()


def deep_merge(base: dict, over: dict) -> dict:
    """Later wins; dicts merge into dicts, anything else (lists included) is
    replaced whole - the AMS reports its trays as a complete list."""
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def maintenance_for(model: str | None) -> dict:
    """The schedule for a model, the X2D's when the model is not one we list -
    a printer is never left without one."""
    m = (model or "").strip().upper()
    return MAINTENANCE.get(m) or MAINTENANCE["X2D"]


def all_maintenance_keys() -> set:
    return {t["key"] for m in MAINTENANCE.values() for t in m["tasks"]}


def new_live_slice() -> dict:
    return {"job_id": None, "change_layers": None, "changes": None,
            "tries": 0, "next_at": 0.0, "busy": False, "done": None,
            # the whole slicer block of the running print, for the live cost
            # and the colour column (filaments, grams, layer runs)
            "meta": None,
            # counted live, for when the file is not on the drive: what each
            # nozzle (or the AMS) holds, how many changes were seen, and the
            # total from an earlier finished run of the same plate
            "seen": {}, "counted": 0, "dual": False, "started": False,
            "hist_total": None, "hist_done": False}


class Printer:
    """Everything the app holds about one printer.

    Plain dicts on purpose: app.py's functions were written against module
    dicts, and the first printer's are still reachable under the old names
    (app._state is printer one's `state`) - the same objects, not copies.
    """

    def __init__(self, pid: str, config, rec_mode: str = "auto",
                 stream_enabled: bool = True):
        self.id = pid
        self.config = config
        self.prefix = settings_schema.printer_prefix(pid)
        # live sections, like every other: an edit on the Settings page reaches
        # code that holds this printer without a restart
        self.cfg = config.section(self.prefix[:-1]) if self.prefix else config.section()
        self.power_cfg = config.section(self.prefix + "power")

        self.state_lock = threading.Lock()
        # a printer added before it arrived has nothing to connect to, and
        # "Connecting..." forever would be a promise the app cannot keep
        self.state: dict = {"connected": False, "recording_mode": rec_mode,
                            "recording_active": False, "stream_enabled": stream_enabled,
                            "printer_id": pid,
                            "job": {"state_label": "Connecting..." if self.configured
                                    or pid == PRIMARY else "Not set up"}}
        # how many reports this printer has pushed since start
        self.frames = {"n": 0}
        self.last_record = {"ts": 0.0, "state": None}
        self.last_raw: dict = {"data": None}
        # the real firmware version, from the get_version reply
        self.versions: dict = {"firmware": None}
        # latest reading from this printer's plug
        self.power: dict = {"watts": None, "today_wh": None, "month_wh": None,
                            "volts": None, "amps": None, "ts": 0.0, "error": None}
        # energy used by the print currently running here
        self.job_energy = {"task_id": None, "wh": 0.0, "last_ts": None}
        self.print_row = {"job_id": None, "started_at": None, "peak_w": 0.0,
                          "seen_active": False, "design_id": None, "profile_id": None}
        self.last_print_write = {"ts": 0.0, "state": None}
        self.deleted_jobs: set[str] = set()
        # when this printer was last seen printing - Auto mode's tail
        self.auto = {"last_active": 0.0}
        # ...and the same for the plug's pace, whatever the recording mode
        self.last_busy = 0.0
        self.mqtt_client = None
        self.live_slice = new_live_slice()
        self.live_cost_cache = {"job_id": None, "material": None, "last": None,
                                "last_done": False}
        self.drive_cache = {"at": 0.0, "data": None}
        # everything this printer has reported so far, for a model that sends
        # deltas (MERGES_FRAMES)
        self.merged_report: dict = {}
        # the slicer reader stands back from a printer that stops answering;
        # one printer being off must not stop it reading the other
        self.slicer_cooldown = [0.0]
        # this printer's background threads by job ("mqtt", "power"), so one
        # set up on the Settings page can be started there and then - and is
        # never started twice
        self.threads: dict = {}

    # ---- settings ------------------------------------------------------------
    @property
    def primary(self) -> bool:
        return self.id == PRIMARY

    @property
    def model(self) -> str:
        return str(self.cfg.get("model") or "")

    @property
    def name(self) -> str:
        return (str(self.cfg.get("name") or "").strip() or self.model
                or self.id.upper())

    @property
    def single_nozzle(self) -> bool:
        return _norm_model(self.model) in SINGLE_NOZZLE

    @property
    def tls12_only(self) -> bool:
        return _norm_model(self.model) in TLS12_ONLY

    @property
    def merges_frames(self) -> bool:
        return _norm_model(self.model) in MERGES_FRAMES

    def merge_frame(self, raw: dict) -> dict:
        """A delta report folded into everything reported so far."""
        part = raw.get("print")
        if not isinstance(part, dict):
            return raw
        self.merged_report = deep_merge(self.merged_report, part)
        return {**raw, "print": self.merged_report}

    @property
    def ip(self) -> str:
        return str(self.cfg.get("ip") or "")

    @property
    def serial(self) -> str:
        return str(self.cfg.get("serial") or "")

    @property
    def access_code(self) -> str:
        return str(self.cfg.get("access_code") or "")

    @property
    def configured(self) -> bool:
        """Enough is known to connect. A printer added before it arrived is
        not, and must sit quietly rather than retry an empty address."""
        return bool(self.ip and self.serial and self.access_code)

    @property
    def report_topic(self) -> str:
        return f"device/{self.serial}/report"

    @property
    def request_topic(self) -> str:
        return f"device/{self.serial}/request"

    def power_section(self, provider: str):
        """The settings of this printer's meter. Tapo was here first and keeps
        the flat keys; any other provider's live under its name."""
        if provider == "tapo":
            return self.power_cfg
        return self.config.section(f"{self.prefix}power.{provider}")

    def power_setting(self, key: str, default=None):
        """A plug setting. The Tapo account is one for the whole workshop
        (settings_schema.ACCOUNT_GROUP), so email and password are always the
        shared ones, whichever printer the plug is on."""
        if key in ("email", "password"):
            v = self.config.get(f"power.{key}")
        else:
            v = self.power_cfg.get(key)
        return default if v in (None, "") else v

    def skey(self, base: str) -> str:
        """A settings-table key that is per printer: the first printer's are the
        keys it always had, so nothing stored before this existed moves."""
        return base if self.primary else f"{self.id}_{base}"

    def power_summary(self) -> dict:
        """This printer's plug, for the Settings overview: which meter, where,
        and what it last said. Never a password."""
        provider = str(self.power_cfg.get("provider") or "tapo")
        if provider == "tapo":
            where = str(self.power_cfg.get("host") or "")
            model = str(self.power_cfg.get("model") or "p110")
        else:
            sec = self.power_section(provider)
            where = str(sec.get("topic") or sec.get("host") or "")
            model = None
        reading = dict(self.power)
        return {"enabled": bool(self.power_cfg.get("enabled")), "provider": provider,
                "where": where, "model": model, "watts": reading.get("watts"),
                "today_wh": reading.get("today_wh"), "error": reading.get("error"),
                "volts": reading.get("volts"), "amps": reading.get("amps"),
                "ts": reading.get("ts")}

    def summary(self) -> dict:
        with self.state_lock:
            st = dict(self.state)
        job = st.get("job") or {}
        return {"id": self.id, "name": self.name, "model": self.model,
                "configured": self.configured, "primary": self.primary,
                "connected": bool(st.get("connected")),
                "stream_enabled": st.get("stream_enabled"),
                "state": job.get("state"), "state_label": job.get("state_label"),
                "percent": job.get("percent"), "remaining_min": job.get("remaining_min"),
                "ip": self.ip, "serial": self.serial,
                "firmware": (st.get("printer") or {}).get("firmware"),
                "live_view": self.cfg.get("live_view", True) is not False,
                "power": self.power_summary()}


class PowerSettings:
    """What a power provider reads, for a printer that is not the first.

    Quacks like the LiveSection the providers were written against, and only
    adds the shared Tapo account (Printer.power_setting)."""

    __slots__ = ("_p", "_section")

    def __init__(self, printer: Printer, section):
        self._p, self._section = printer, section

    def get(self, key, default=None):
        if key in ("email", "password"):
            return self._p.power_setting(key, default)
        v = self._section.get(key)
        return default if v is None else v

    def __getitem__(self, key):
        v = self.get(key)
        if v is None:
            raise KeyError(key)
        return v

    def __contains__(self, key):
        return self.get(key) is not None

    def __bool__(self):
        return bool(self._section)


def printer_ids(config) -> list[str]:
    """The printers this workshop has, the first always first."""
    raw = config.get("printers")
    ids = [p for p in raw if settings_schema.valid_printer_id(p)] if isinstance(raw, list) else []
    if PRIMARY in ids:
        ids.remove(PRIMARY)
    return [PRIMARY] + list(dict.fromkeys(ids))


def next_id(ids: list[str]) -> str:
    n = 2
    while f"p{n}" in ids:
        n += 1
    return f"p{n}"
