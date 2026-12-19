"""What the Settings page may change, and what each thing is.

One table, used three ways: it validates what comes in, it tells the page how to
render each field, and it says whether a change takes effect at once or needs a
restart. Anything not listed here cannot be written through the API at all -
including the database connection itself, which could not come from the
database without a chicken and egg - it lives in instance/db.json, see
bootstrap.py.

  kind    how it is edited and validated
  live    False means the value is read once at startup; the page says so
  default what the CODE falls back to when the database has no value - so the
          page shows what the app actually does, not blank, for a setting
          nobody has ever touched
  secret  never sent to the browser; the page shows only whether one is set
"""

# kinds: bool | int | float | text | secret | select | money | matrix | pairs
SCHEMA = [
    # ---- printer -----------------------------------------------------------
    # Everything in the Printer and Power groups exists once per printer: the
    # first printer reads these flat paths, every further one the same paths
    # under printer.<id>. - see PRINTER_GROUPS below.
    # empty is a real answer: the page then shows the model
    dict(path="name", default="", label="Name", kind="text", group="Printer", live=True,
         maxlen=40,
         help="What this printer is called on the page. Empty shows the model."),
    dict(path="ip", label="Printer IP", kind="text", group="Printer", live=False,
         help="LAN address of the printer. Reconnects on restart."),
    dict(path="serial", label="Serial", kind="text", group="Printer", live=False),
    dict(path="access_code", label="LAN access code", kind="secret", group="Printer",
         live=False, help="From the printer's screen: Settings > Network."),
    dict(path="model", default='X2D', label="Model", kind="text", group="Printer", live=False),
    dict(path="live_view", default=True, label="Show its camera", kind="bool",
         group="Printer", live=False,
         help="Relay this printer's camera through go2rtc when the camera is enabled. "
              "Needs LAN mode live view switched on at the printer."),

    # ---- cost --------------------------------------------------------------
    dict(path="cost.currency", default="€", label="Currency", kind="text", group="Cost", live=True,
         maxlen=4),
    dict(path="cost.price_per_kwh", default=0, label="Electricity price per kWh", kind="money",
         group="Cost", live=True, min=0, max=100),

    # ---- filament ----------------------------------------------------------
    dict(path="filament.default_per_kg", default=0, label="Default price per kg", kind="money",
         group="Filament", live=True, min=0, max=100000,
         help="Used when no more specific rule matches."),
    dict(path="filament.bambu", default={}, label="Bambu, per material", kind="matrix",
         group="Filament", live=True,
         help="Price per kg for genuine spools, by material. 'default' catches the rest."),
    dict(path="filament.other", default={}, label="Third-party, per material", kind="matrix",
         group="Filament", live=True),
    dict(path="filament.per_type", default={}, label="Override by material", kind="matrix",
         group="Filament", live=True, help="Beats the brand tables. Rarely needed."),
    dict(path="filament.per_slot", default={}, label="Override by AMS slot", kind="matrix",
         group="Filament", live=True),
    dict(path="filament.per_filament_id", default={}, label="Override by SKU", kind="matrix",
         group="Filament", live=True),
    dict(path="filament.prices_from_orders", default=True, label="Price from imported invoices",
         kind="bool", group="Filament", live=True,
         help="Genuine spools are priced from your own orders, list price, ahead of "
              "the tables above."),
    dict(path="filament.low_pct", default=15, label="Low-stock threshold %", kind="int",
         group="Filament", live=True, min=0, max=100),
    dict(path="filament.store_region", default="eu", label="Store region", kind="select",
         group="Filament", live=True, options=["eu", "us", "uk", "de", "jp"],
         help="Which Bambu store the Reorder link points at."),
    dict(path="filament.store_host", default="", label="Store address override", kind="text",
         group="Filament", live=True,
         help="Leave empty unless the region list has the wrong address for you."),
    dict(path="filament.color_names", default={}, label="Extra colour names", kind="pairs",
         group="Filament", live=True,
         help="Hex code to name, for colours the built-in list gets wrong."),

    # ---- controls ----------------------------------------------------------
    dict(path="filament.allow_slot_assign", default=False, label="Allow assigning AMS slots",
         kind="bool", group="Controls", live=True,
         help="Rejected by current firmware (HMS 0500_0500_0001_0007)."),
    dict(path="controls.allow_gcode", default=False, label="Allow sending G-code", kind="bool",
         group="Controls", live=True, danger=True,
         help="Sends raw G-code to the printer. Rejected by current firmware, and this "
              "page has no login - leave off unless you need it."),

    # ---- recording ---------------------------------------------------------
    dict(path="storage.sample_interval_sec", default=20, label="Telemetry sample interval (s)",
         kind="int", group="Recording", live=True, min=1, max=3600),
    dict(path="storage.retention_days", default=30, label="Keep telemetry for (days)", kind="int",
         group="Recording", live=True, min=1, max=3650),
    dict(path="storage.auto_tail_min", default=10, label="Keep recording after a print (min)",
         kind="int", group="Recording", live=True, min=0, max=1440),

    # ---- power -------------------------------------------------------------
    # The plug someone owns is not something this app gets to choose, so the
    # source is a provider (see power_providers.py) and everything below the
    # switch belongs to one of them. `show_if` keeps the other one's fields off
    # the page rather than presenting eleven boxes of which five apply.
    dict(path="power.enabled", default=False, label="Power monitoring enabled", kind="bool",
         group="Power", live=False),
    dict(path="power.provider", default="tapo", label="Meter", kind="select", group="Power",
         live=False, options=["tapo", "mqtt"],
         option_labels={"tapo": "Tapo (TP-Link P110/P115)",
                        "mqtt": "MQTT (Zigbee2MQTT, Shelly, Tasmota)"},
         help="tapo = TP-Link P110/P115 over WiFi. mqtt = anything publishing to a broker: "
              "Zigbee2MQTT (IKEA INSPELNING and other Zigbee plugs), Shelly, Tasmota, "
              "Home Assistant."),

    dict(path="power.host", label="Plug IP", kind="text", group="Power", live=False,
         show_if=("power.provider", "tapo")),
    dict(path="power.model", default="p110", label="Plug model", kind="select", group="Power",
         live=False, options=["p110", "p110m", "p115"],
         show_if=("power.provider", "tapo")),
    # One Tapo account for every plug, whichever printer it is on - nobody runs
    # two plugs off two accounts. So these are the workshop's, not a printer's
    # (ACCOUNT_GROUP), and keep the flat keys the first plug always had.
    dict(path="power.email", label="Tapo account", kind="text", group="Plug account",
         live=False, help="The account the Tapo app is signed in with. One for every plug."),
    dict(path="power.password", label="Tapo password", kind="secret", group="Plug account",
         live=False),
    dict(path="power.poll_sec", default=20, label="Poll every (s)", kind="int", group="Power",
         live=True, min=5, max=3600, show_if=("power.provider", "tapo")),
    # Nothing needs the plug's reading while nothing prints and nobody looks:
    # a print's energy is integrated from readings taken while it runs, and
    # the standby figures come from the plug's own monthly counter.
    dict(path="power.idle_poll", default="300", label="Poll when idle", kind="select",
         group="Power", live=True, options=["always", "60", "300", "900", "viewing"],
         option_labels={"always": "as often as while printing", "60": "every minute",
                        "300": "every 5 minutes", "900": "every 15 minutes",
                        "viewing": "only while the page is open"},
         show_if=("power.provider", "tapo"),
         help="While a print runs, for 10 minutes after it and while the page is "
              "open the plug is read as often as set above. A print starting is "
              "noticed at once either way."),

    # MQTT: a Zigbee plug has no address of its own, so the reading is read from
    # whatever bridge it is paired to rather than from the plug.
    dict(path="power.mqtt.host", label="Broker address", kind="text", group="Power",
         live=False, show_if=("power.provider", "mqtt"),
         help="Where Zigbee2MQTT / Home Assistant publishes. Often the same machine as this app."),
    dict(path="power.mqtt.port", default=1883, label="Broker port", kind="int", group="Power",
         live=False, min=1, max=65535, show_if=("power.provider", "mqtt")),
    # empty is a real answer here, not an unanswered question - most home
    # brokers allow anonymous - so it has a default and the page says "default"
    dict(path="power.mqtt.user", default="", label="Broker user", kind="text",
         group="Power", live=False,
         show_if=("power.provider", "mqtt"), help="Leave empty if the broker allows anonymous."),
    dict(path="power.mqtt.password", label="Broker password", kind="secret", group="Power",
         live=False, show_if=("power.provider", "mqtt")),
    dict(path="power.mqtt.topic", label="Topic", kind="text", group="Power", live=False,
         show_if=("power.provider", "mqtt"),
         help="The plug's own topic, e.g. zigbee2mqtt/printer. "
              "tools/sniff_power_mqtt.py lists what a broker is publishing."),
    dict(path="power.mqtt.watts_field", default="power", label="Field: watts", kind="text",
         group="Power", live=False, show_if=("power.provider", "mqtt"),
         help="Key in the message holding the current draw. 'power' for Zigbee2MQTT; "
              "nested keys are written with dots."),
    dict(path="power.mqtt.energy_field", default="energy", label="Field: energy total",
         kind="text", group="Power", live=False, show_if=("power.provider", "mqtt"),
         help="A counter that only goes up. Today and this month are worked out from it."),
    dict(path="power.mqtt.energy_unit", default="kWh", label="Energy unit", kind="select",
         group="Power", live=False, options=["kWh", "Wh"],
         show_if=("power.provider", "mqtt")),
    dict(path="power.mqtt.tls", default=False, label="Broker uses TLS", kind="bool",
         group="Power", live=False, show_if=("power.provider", "mqtt")),

    # ---- cloud -------------------------------------------------------------
    dict(path="cloud.enabled", default=False, label="Bambu Cloud enabled", kind="bool", group="Cloud",
         live=False),
    dict(path="cloud.email", label="Bambu account", kind="text", group="Cloud", live=False),
    dict(path="cloud.password", label="Bambu password", kind="secret", group="Cloud",
         live=False),
    dict(path="cloud.token", label="Cloud token", kind="secret", group="Cloud", live=False,
         help="Filled in automatically after a successful sign-in."),
    dict(path="cloud.poll_min", default=10, label="Sync every (min)", kind="int", group="Cloud",
         live=True, min=1, max=1440),

    # ---- slicer ------------------------------------------------------------
    # Reads the sliced file the printer keeps on its USB drive. No account and
    # no extra credentials: the same LAN access code that MQTT already uses is
    # the FTPS password. Off by default, because a printer with no drive in it
    # would otherwise log a failure after every print.
    dict(path="slicer.enabled", default=False, label="Read slicer data from the printer",
         kind="bool", group="Slicer", live=True,
         help="After a print, read its layer height, profile and exact filament "
              "weight out of the sliced file on the printer's USB drive. Needs a "
              "drive in the printer; about 80 KB is read per print."),
    dict(path="slicer.backfill", default=True, label="Also fill in earlier prints",
         kind="bool", group="Slicer", live=True,
         help="Files stay on the drive after the job, so prints from before this "
              "was switched on can still be filled in - as long as their file is "
              "still there."),
    dict(path="slicer.timeout_sec", default=20, label="Connection timeout (s)", kind="int",
         group="Slicer", live=True, min=5, max=120),

    # ---- camera ------------------------------------------------------------
    dict(path="camera.enabled", default=False, label="Camera enabled", kind="bool", group="Camera",
         live=False),
    dict(path="camera.src", default="bambu", label="Stream name", kind="text", group="Camera", live=False),
    dict(path="camera.rtsp_port", default=322, label="RTSP port", kind="int", group="Camera",
         live=False, min=1, max=65535),
    dict(path="camera.api_port", default=1984, label="go2rtc port", kind="int", group="Camera",
         live=False, min=1, max=65535),
    dict(path="camera.webrtc_port", default=8555, label="WebRTC port", kind="int", group="Camera",
         live=False, min=1, max=65535),
    dict(path="camera.bin", default="go2rtc/go2rtc_linux_arm64", label="go2rtc binary",
         kind="text", group="Camera", live=False, maxlen=300,
         help="Relative to the app folder. The default is the Synology's ARM64 build."),
]

BY_PATH = {s["path"]: s for s in SCHEMA}
SECRETS = {s["path"] for s in SCHEMA if s["kind"] == "secret"}
GROUPS = list(dict.fromkeys(s["group"] for s in SCHEMA))

# ---- more than one printer ---------------------------------------------------
# The printer and its plug are per machine; everything else (prices, cloud
# account, recording) is per workshop. The first printer was here before there
# could be a second, so it keeps the flat keys its install already has - the
# same choice the Tapo meter made for power.* - and printer two onwards keeps
# the identical settings under printer.<id>. No data moves, and a database
# that has only ever known one printer reads exactly as it did.
PRIMARY = "p1"
PRINTER_GROUPS = ("Printer", "Power")
# the plugs' shared login: shown with the plugs on the overview, not as a tab
ACCOUNT_GROUP = "Plug account"
PRINTER_SPECS = [s for s in SCHEMA if s["group"] in PRINTER_GROUPS]
_PRINTER_RELATIVE = {s["path"] for s in PRINTER_SPECS}
_ID_OK = set("abcdefghijklmnopqrstuvwxyz0123456789")


def valid_printer_id(pid) -> bool:
    return (isinstance(pid, str) and 1 <= len(pid) <= 12
            and set(pid) <= _ID_OK)


def printer_prefix(pid: str) -> str:
    """Where a printer's settings live: '' for the first, 'printer.<id>.' else."""
    return "" if pid == PRIMARY else f"printer.{pid}."


def split_printer_path(path: str):
    """'printer.p2.power.host' -> ('p2', 'power.host'); a flat path that is per
    printer -> ('p1', path); anything else -> (None, path)."""
    if path.startswith("printer."):
        _, pid, rest = (path.split(".", 2) + ["", ""])[:3]
        if valid_printer_id(pid) and pid != PRIMARY and rest in _PRINTER_RELATIVE:
            return pid, rest
        return None, path
    if path in _PRINTER_RELATIVE:
        return PRIMARY, path
    return None, path


def printer_spec(spec: dict, pid: str) -> dict:
    """One printer's copy of a per-printer setting, paths and show_if rewritten."""
    pre = printer_prefix(pid)
    out = dict(spec, path=pre + spec["path"])
    if spec.get("show_if"):
        out["show_if"] = (pre + spec["show_if"][0], spec["show_if"][1])
    return out


def spec_for(path: str):
    """The schema entry for any editable path, a further printer's included."""
    spec = BY_PATH.get(path)
    if spec is not None:
        return spec
    pid, rest = split_printer_path(path)
    if pid and pid != PRIMARY:
        return printer_spec(BY_PATH[rest], pid)
    return None


def is_secret(path: str) -> bool:
    spec = spec_for(path)
    return bool(spec) and spec["kind"] == "secret"


class Invalid(ValueError):
    pass


def coerce(path: str, value):
    """Validate one incoming value and return it in the form it is stored in."""
    spec = spec_for(path)
    if spec is None:
        raise Invalid(f"{path} is not an editable setting")
    kind = spec["kind"]

    if kind == "bool":
        if isinstance(value, bool):
            return value
        if str(value).lower() in ("true", "1", "yes", "on"):
            return True
        if str(value).lower() in ("false", "0", "no", "off"):
            return False
        raise Invalid(f"{spec['label']}: expected true or false")

    if kind in ("int", "float", "money"):
        try:
            n = float(str(value).replace(",", "."))
        except (TypeError, ValueError):
            raise Invalid(f"{spec['label']}: not a number")
        if kind == "int":
            if n != int(n):
                raise Invalid(f"{spec['label']}: whole numbers only")
            n = int(n)
        if "min" in spec and n < spec["min"]:
            raise Invalid(f"{spec['label']}: must be at least {spec['min']}")
        if "max" in spec and n > spec["max"]:
            raise Invalid(f"{spec['label']}: must be at most {spec['max']}")
        return n

    if kind == "select":
        if value not in spec["options"]:
            raise Invalid(f"{spec['label']}: must be one of {', '.join(spec['options'])}")
        return value

    if kind in ("text", "secret"):
        s = "" if value is None else str(value)
        if len(s) > spec.get("maxlen", 200):
            raise Invalid(f"{spec['label']}: too long")
        return s

    if kind == "pairs":
        # text to text, where a matrix is text to number
        if not isinstance(value, dict):
            raise Invalid(f"{spec['label']}: expected a table of name to value")
        out = {}
        for k, v in value.items():
            k = str(k).strip()
            if not k:
                raise Invalid(f"{spec['label']}: a row has no name")
            out[k] = str(v).strip()
        return out

    if kind == "matrix":
        # {name: price} - the shape the pricing rules already read
        if not isinstance(value, dict):
            raise Invalid(f"{spec['label']}: expected a table of name to price")
        out = {}
        for k, v in value.items():
            k = str(k).strip()
            if not k:
                raise Invalid(f"{spec['label']}: a row has no name")
            try:
                out[k] = float(str(v).replace(",", "."))
            except (TypeError, ValueError):
                raise Invalid(f"{spec['label']}: '{k}' is not a number")
            if out[k] < 0:
                raise Invalid(f"{spec['label']}: '{k}' cannot be negative")
        return out

    raise Invalid(f"{path}: unknown kind {kind}")
