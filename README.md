# BambuForge

A self-hosted dashboard for the **Bambu Lab X2D** that answers the question the
printer never does: *what did that print actually cost?*

It talks to the printer over its **local MQTT** interface — no cloud account
needed — records every print, measures real electricity draw from a smart plug,
prices the filament, and serves a single-page dashboard. It is built to run
unattended on a **Synology NAS**, and runs just as happily on a laptop.

> Written specifically around the X2D (two nozzles, heated chamber, AMS), but the
> core is the standard Bambu schema and works on other Bambu printers with minor
> tweaks. It watches [more than one printer](#more-than-one-printer) at once - an
> X2D and a P2S, say - each with its own plug, camera and maintenance.

![The Now page during a two-colour print](docs/screenshots/now.png)

---

## Contents

- [Features](#features)
- [Screenshots](#screenshots)
- [Installation](#installation)
  - [What you need](#what-you-need)
  - [Try it on your own computer first](#try-it-on-your-own-computer-first)
  - [Installing on a Synology NAS](#installing-on-a-synology-nas)
  - [Optional extras](#optional-extras)
- [Updating](#updating)
- [Configuration](#configuration)
  - [More than one printer](#more-than-one-printer)
- [Backup and restore](#backup-and-restore)
- [HTTP API](#http-api)
- [Project layout](#project-layout)
- [Troubleshooting](#troubleshooting)
- [Disclaimer](#disclaimer)
- [License](#license)

---

## Features

**Live view of the machine.** Job state, progress, layers, time remaining and the
wall-clock finish time (with the weekday for overnight jobs). Both nozzles, bed,
chamber, all four fans on a 0–100 % scale, Wi-Fi, speed. Per-slot AMS filament
with type, brand, colour and remaining, and the humidity and temperature of each
AMS unit - an AMS HT included, named HT-A like on the printer. HMS health warnings in the
top bar, each one acknowledgeable. Pushed to the browser over SSE — the page never
polls.

**Cost accounting**, which is why the app exists. A Tapo or Zigbee/MQTT smart plug
gives real watts, integrated per print into kWh and money. Filament is priced from
a rule chain — a price you typed beats one learned from your invoices, which beats
a brand × material matrix — and finished jobs carry the exact grams the slicer
computed. Every print row shows power, material and total, always rounded up, so a
quote can never come out under the real cost.
While a print runs, the Now page shows what it has cost so far and what it
will come to: power from the plug, material from the sliced file's grams scaled
by progress (marked as an estimate), next to the last print of the same model.

**Print history** that stays useful. Rename jobs, group the plates of one model
under a collapsible header with its own subtotals, override the grams, close a
print the app missed the end of, delete test prints. Jobs sliced from MakerWorld
link to it, and open it on the MakerWorld tab. An expandable panel
per print shows everything known about it.

**MakerWorld, inside the app.** Browse trending models and the categories, search,
and open a model's page: pictures, description, and every print profile with its
time, weight and filaments. Profiles made or re-sliced for your printer come
first, and each filament is checked against what is loaded in the AMS and what
is on the shelf — *Slot 2 ✓*, *similar colour in Slot 3*, *on the shelf: Sunlu
PLA Red*, or *not in stock* — so you know before opening the slicer whether you
can print it today. **My collections** shows the collections of your MakerWorld
account — the same Bambu account the Cloud sign-in uses — including private
ones. Any collection also opens from its link, and ones opened that way are
kept in the list. **Channels I follow** lists the creators you follow, opens each
one's models, and has a feed of what is new from all of them. Printing itself still happens in Bambu Studio or Bambu Handy.
This tab needs internet: the NAS asks `api.bambulab.com`, and the browser loads
the pictures from MakerWorld's image server.

**Filament inventory.** Every spool ever seen, named in full from its RFID colour
code (`PLA Basic · Jade White`), and remembered long after it is used up.
Bought-vs-used tracking from pasted or uploaded order confirmations, remaining
grams with a correction anchor, low-stock flags and one-click reorder links.
Third-party spools can be named and priced by hand — and doing so re-costs the
prints that already happened, so the totals never contradict the number you just
typed.

**Slicer data, read from the printer.** After a print, the app reads that job's
sliced file off the printer's USB drive and records the layer height, profile,
infill, supports, model height and exact filament weight — none of which any MQTT
frame or cloud response contains. It reads about 150 KB of a file that may be
hundreds of megabytes. For a running print the file is read once, early on, for
the one figure the printer never reports: how many **filament changes** the
print makes. The live view shows them next to the layer — `3 / 12`, with how
many are still to come.

**USB drive overview.** What is on the stick, how full it is, and which print each
file belongs to.

**Statistics, maintenance reminders and a notes tab** with images, for the things
that otherwise live on a sticky note.

**Machine controls** — pause, resume, stop, light, speed, AMS slot assignment —
behind a confirm, with the commands the firmware rejects switched off by default.

**Live camera view** (optional), relayed locally through go2rtc, with the print's
progress and the nozzle, bed and chamber temperatures beside the picture. No
cloud, no Docker.

**Runs quiet.** A three-state recording toggle; in **Off** the app drops the
connection entirely so the NAS disks can sleep.

**English and German**, and **light or dark**, both under Settings › Appearance.

---

## Screenshots

One screenshot per page, in the order of the navigation. Every figure, print and
model in them is **demo data** — the app was run against a seeded database and
a simulated printer, so nothing here is a real workshop.

- [Printer › Overview](#printer--overview) · [Now](#printer--now) · [Hardware](#printer--hardware) · [USB drive](#printer--usb-drive) · [Raw data](#printer--raw-data)
- [Prints › History](#prints--history) · [Statistics](#prints--statistics)
- [Filament › Inventory](#filament--inventory) · [Purchases](#filament--purchases)
- [Workshop › Maintenance](#workshop--maintenance) · [Notes](#workshop--notes)
- [MakerWorld › Discover](#makerworld--discover) · [Model page](#makerworld--model-page)
- [Settings](#settings) · [Setup wizard](#setup-wizard)

#### Printer › Overview

Every printer side by side, one column each — with one printer as with several.
Read across a row to compare: the job with its percent, time left, finish time
and how long it has been running; layer, layer height and filament changes; the
temperatures; every spool with what is left on it, the one feeding marked, and
the AMS humidity; power, cost so far and at the end, material and energy of the
job; what each made today; speed mode, part cooling, nozzle size, Wi-Fi and a
waiting firmware update. An idle printer shows its last print (time, duration,
grams, cost, marked if it failed). Below, **Today** adds the printers up and
draws the day as one lane per printer, with a running print reaching to its
expected end. The page only shows — a click on a column opens that printer's Now
page, where the controls are.

![Overview](docs/screenshots/overview.png)

#### Printer › Now

The running job at a glance: progress, layer, remaining time and the wall-clock
finish, filament changes done and still to come, and the layer height from the
sliced file. The band under the percentage is the print's colour stack, layer by
layer, with the current layer marked. On the right, what the print has cost so
far and what it will come to — power from the smart plug, material from the
sliced grams — split per spool and compared with the last print of the same
model. Pause, stop and the speed mode sit below, behind a confirm. Temperatures
for both nozzles, bed and chamber stand beside it, the AMS slots and the power
draw underneath.

![Now](docs/screenshots/now.png)

#### Printer › Hardware

Everything the printer reports about itself that is not the job: all four fans
on a 0–100 % scale, the vent box and airflow mode, the AI monitoring switches,
internal storage, Wi-Fi, firmware and update state for printer, AMS and
toolhead, build plate and the nozzles fitted.

![Hardware](docs/screenshots/hardware.png)

#### Printer › USB drive

How full the stick in the printer is (as the printer reports it) and what is
on it, largest first. Each sliced file is tied back to the print in the
history that made it, so the list reads as *Lantern Lamp Shade*, not as a
filename.

![USB drive](docs/screenshots/usb-drive.png)

#### Printer › Raw data

The last complete MQTT report, unmodified. Keys the app reads are highlighted,
the rest are greyed out — handy when a firmware update adds a field.

![Raw data](docs/screenshots/raw-data.png)

#### Prints › History

Prints per day (or filament, print time, energy, cost) over 30 days, 90 days
or a year, the running totals, and the full print log with power, material and
total cost per job. MakerWorld prints link to their model.
A search over names, models, files and groups, and filters for result, material
and period, cover the whole history; a click on a day in the chart does the same.
Rows can be renamed, grouped under one model, corrected or deleted, and each
one expands to everything known about it.

![History](docs/screenshots/history.png)

#### Prints › Statistics

Totals since the first recorded print, success rate and average print time,
power and material cost for today, this week and this month, cost per month
split into material and power, the most-printed models, and which pricing rule
the material costs came from.

![Statistics](docs/screenshots/statistics.png)

#### Filament › Inventory

What is loaded right now — each AMS slot and the external spool with colour,
name, grams and metres left, a low-stock flag and a reorder link — followed by
every filament ever used: how much was printed with it, bought, is left, what
it costs per kg and when it was last used. Searchable and filterable.
**+ Add filament** puts a spool on the list by hand — material, vendor, product,
colour, grams and price — without the AMS, a print or an order.

![Filament inventory](docs/screenshots/filament-inventory.png)

#### Filament › Purchases

Order confirmations, pasted or uploaded as PDF, turned into order lines and
matched to the filaments they bought. Group by product, material, colour or
order; the price paid per kg feeds the material cost of every print.

![Filament purchases](docs/screenshots/filament-purchases.png)

#### Workshop › Maintenance

Bambu's maintenance tasks, counted in actual print hours rather than calendar
time: what is due, what is coming up, and a **Done** button to reset each one.
Intervals can be adjusted to how the printer is used.

![Maintenance](docs/screenshots/maintenance.png)

#### Workshop › Notes

A place for everything that would otherwise be a sticky note on the printer:
settings that worked, tips, project ideas. Notes have categories and can carry
pictures.

![Notes](docs/screenshots/notes.png)

#### MakerWorld › Discover

MakerWorld inside the app: Trending and the categories, search, your own
collections and the channels you follow (with the Bambu Cloud sign-in).

![MakerWorld](docs/screenshots/makerworld.png)

#### MakerWorld › Model page

One model with its pictures, description and every print profile — time,
weight and filaments, with the profiles for your printer first. Each filament
is checked against the AMS and the shelf (*Slot 2 ✓*, *on the shelf*, *not in
stock*), and the page says how often the model has been printed here already.

![MakerWorld model page](docs/screenshots/makerworld-model.png)

#### Settings

Behind the gear at the bottom of the navigation. Everything is stored in the
database and grouped into tabs — Printers & plugs, one per printer, Cost, Filament, Controls, Recording,
Cloud, Slicer, Camera — plus Database and Backup. **Appearance** holds the
language and light or dark. Each field says
whether it applies immediately or needs a restart; **Restart app** at the top
of the page (or **Restart now** under a save that needs one) does that from the
browser. The page comes back by itself, and a running print is picked up again.

![Settings](docs/screenshots/settings.png)

#### Setup wizard

What a fresh install shows instead of the dashboard: five steps from the
database to the printer, plug and prices, each with a **Test** button. Finish
writes the connection file and restarts into the dashboard.

![Setup wizard](docs/screenshots/setup-wizard.png)

> The optional **Live** view (camera via go2rtc) appears as a tab beside the printer's pages only
> when the camera is switched on, and is not shown here.

---

## Installation

### What you need

| | |
|---|---|
| **The printer's IP, serial and LAN access code** | All three are on the printer: **Settings › Network**. The access code is the MQTT *and* the FTPS password. |
| **Python 3.9 or newer** | 3.9 is what the Synology package gives you; anything newer is fine. |
| **A database** | SQLite needs nothing at all. MariaDB or MySQL is recommended for a NAS install. |
| **A web server** | **None.** The app serves its own dashboard on port `8770`. A reverse proxy is optional — see [below](#optional-a-nicer-address). |

The printer does **not** need LAN-Only or Developer Mode. Telemetry works with
Cloud mode on.

---

### Try it on your own computer first

Ten minutes, no database to set up, and it tells you whether the printer talks to
you at all:

```bash
git clone <this repo>
cd bambuforge
pip install -r requirements.txt
python app.py
```

There is no config file to write. The first start has nothing to connect to, so it
serves a **setup wizard** instead of the dashboard — open
<http://localhost:8770> and answer it. Choose **SQLite** on the first page and it
needs nothing but a filename. The app restarts itself and the page turns into the
dashboard.

---

### Installing on a Synology NAS

This is the real deployment: the app runs on the NAS, so nothing depends on a PC
being switched on. Steps 1–6 are one-time.

#### 1. Install Python 3

Python **3.11 or newer** is recommended: with it the smart plugs also report
voltage and current (the `tapo` library needs 3.11 for that). Synology's own
Package Center only offers 3.9, so add the SynoCommunity source
(**Package Center → Settings → Package Sources → Add**, location
`https://packages.synocommunity.com/`) and install **Python 3.12** from the
**Community** section. It lands at `/usr/local/bin/python3.12`.

Python 3.9 from Synology's **Package Center** works too; the plugs then report
watts and energy but no voltage or current.

> Synology also ships an older `python3` in `/bin`. Use the package's interpreter -
> the commands below do.

#### 2. Create the database

Skip this if you want SQLite (fine for one printer; the app just writes a file).
For MariaDB or MySQL:

1. **Package Center** → install **MariaDB 10** if it isn't there already.
2. Open its settings and tick **Enable TCP/IP connection** (port 3306). The app
   connects over TCP, not the PHP socket — without this it cannot log in.
3. Run [`deploy/schema_and_user.sql`](deploy/schema_and_user.sql), after replacing
   `REPLACE_WITH_STRONG_PASSWORD` with a password you choose. Easiest through
   **phpMyAdmin** (Package Center → install → SQL tab → paste → Go), or over SSH.

That script creates a `bambu_monitor` database and a least-privilege `bambu` user.
**The app creates its own tables** on first start — you never run migrations by
hand.

#### 3. Copy the app onto the NAS

Create or reuse a shared folder and copy the project to
**`/volume1/apps/bambuforge`**. File Station drag-and-drop is fine.

> Putting it elsewhere is fine too — edit `APP_DIR` at the top of
> [`deploy/start.sh`](deploy/start.sh) to match. Nothing else hardcodes a path.

#### 4. Create a virtualenv and install dependencies

Enable SSH (**Control Panel → Terminal & SNMP → Enable SSH service**), then:

```sh
cd /volume1/apps/bambuforge
/usr/local/bin/python3.12 -m venv venv
# or, with Synology's Python 3.9: /var/packages/Python3.9/target/usr/bin/python3.9 -m venv venv
./venv/bin/python3 -m pip install --upgrade pip
./venv/bin/python3 -m pip install -r requirements.txt
```

#### 5. Start it and answer the wizard

```sh
./venv/bin/python3 app.py
```

It prints `not configured yet`. From any device on your LAN open
**`http://<NAS-IP>:8770`** — you get the setup wizard:

1. **Database** — MariaDB (or MySQL), host `127.0.0.1`, port `3306`, user `bambu`,
   the password from step 2, database `bambu_monitor`. Press **Test connection**
   first: it opens the connection, checks it can create a table, and says exactly
   what is wrong if it cannot.
2. **Printer** — IP, serial and LAN access code. **Test printer** confirms them.
3. **Plug, cloud, camera & slicer** — all optional, skip what you do not have.
4. **Costs & filament** — your electricity price and per-kg filament prices.
5. **Recording & safety** — the defaults are right for most people.

**Finish** writes the connection to `instance/db.json`, stores everything else in
the database, and restarts the app. The page reloads into the dashboard on its own.
Press `Ctrl+C` once you have seen live data.

#### 6. Make it start on its own

**Control Panel → Task Scheduler → Create → Triggered Task → User-defined script**,
user `root`, event **Boot-up**:

```sh
sh /volume1/apps/bambuforge/deploy/start.sh
```

Then add a second, **scheduled** task running the same line every 5 minutes as a
watchdog. `start.sh` is idempotent — it starts the app only if it is not already
running — so the watchdog is safe.

> Older tasks that call `sh /volume1/apps/bambuforge/start.sh` (without `deploy/`)
> still work: that file just hands over to `deploy/start.sh`.

#### 7. Open it

**`http://<NAS-IP>:8770`**. Bookmark it; that is the whole app.

If the Synology firewall is on, allow TCP **8770**. To use a different port, set
the `BAMBU_PORT` environment variable.

#### Optional: a nicer address

To reach it as `https://printer.yournas.local` instead of an IP and a port:
**Control Panel → Login Portal → Advanced → Reverse Proxy** (DSM 7; *Application
Portal* on DSM 6) → **Create**, source `printer.<your-nas>` on 443, destination
`localhost:8770`. Enable **WebSocket** on the destination so the live updates keep
working.

> Do not expose it to the internet. It has no authentication, and it holds your
> printer's access code.

---

### Optional extras

All of these are off until you switch them on, and each is a page in **Settings**
(the gear, top right).

**Smart plug — the cost figures depend on it.** Two kinds are supported:

- **Tapo P110/P110M**: enter your TP-Link account e-mail, password and the plug's
  IP. `python tools/setup_power.py` verifies it from the command line.
- **Any plug that publishes to MQTT** (Zigbee2MQTT, Shelly, Tasmota, an IKEA
  INSPELNING via a Zigbee bridge): enter your broker and the topic.
  `python tools/sniff_power_mqtt.py` listens and prints the topics it hears,
  marking the ones that look like a power meter.

Without a plug everything else still works; the app says "not configured" rather
than showing 0 W.

**Slicer data — needs a USB stick in the printer.** With one plugged in, the
printer writes each sliced job to it, and the app reads the layer height, profile
and exact filament weight out of that file after the print. Switch on
**Settings → Slicer**. This also makes exact filament weights available *without* a
Bambu account.

**Camera.** On the printer, enable **LAN Mode Live View** (under LAN Only on the
touchscreen — it does not require LAN-Only mode). Download the
[go2rtc](https://github.com/AlexxIT/go2rtc) binary for your NAS architecture into
`go2rtc/` (ARM64 Synology → `go2rtc_linux_arm64`), then tick
**Settings → Camera** and restart. A **Live view** tab appears.

The printer serves **one** camera client at a time — if the Handy app or Bambu
Studio is watching, the relay gets silence. go2rtc needs TCP **1984** and UDP
**8555** if your firewall is on.

**Bambu Cloud** (optional). Enriches finished prints with the exact filament used.
Not needed if you use the slicer reader above. `python tools/setup_cloud.py` signs
in and stores a token.

**Your own buttons.** Not a setting but a file: HTML in `instance/toolbar.html` is
placed at the top right of the page, for a link to your own start page, say. The
folder is git-ignored, so it stays on your machine.

---

## Updating

> Still installed under `/volume1/apps/bambu-monitor`, from before the rename to
> BambuForge? Move it once first:
> [Moving from the old folder](deploy/DEPLOY.md#moving-from-the-old-folder-bambu-monitor).

Copy the changed files over, then:

```sh
sh /volume1/apps/bambuforge/deploy/start.sh restart
```

`restart` kills the running instance and **waits for it to exit** before starting
the new one — a plain kill-then-start races and can silently start nothing.

New database columns are added automatically on startup; the log shows
`[store] migrated: added …`. `dashboard.html` is served fresh per request, so
changing only the page needs no restart at all — just reload.

> **Editing on Windows:** do not round-trip source files through PowerShell
> `Get-Content -Raw` + `Set-Content`. PowerShell 5.1 mis-encodes UTF-8 and will
> double-encode every `°`, `·`, `€` and umlaut in the file. Use a UTF-8-aware
> editor.

---

## Configuration

**There is no config file to edit.** Everything lives in the database and is
editable from the **Settings** page — the gear in the top right. The single
exception is the database connection itself, which obviously cannot live in the
database: the wizard writes it to `instance/db.json` (seven keys, `chmod 600`,
git-ignored).

Settings are grouped into tabs. **Printers & plugs** comes first: every printer
with its address, serial, firmware and status, every plug with what it reads
now, and the buttons to add a printer or a plug. Then one tab per printer,
named after it, holding its own settings and its plug's; then Cost, Filament,
Cloud, Slicer, Camera, Recording, Controls, a read-only **Database** tab and a
**Backup** tab. Each field says whether it takes effect immediately or needs a
restart.

Two environment variables exist: `BAMBU_PORT` (default `8770`) and `BAMBU_HOST`.

> Upgrading from a pre-wizard version with a `printer.config.json`? Copy it across
> and the wizard arrives prefilled from it, credentials included; on finish it is
> renamed to `.imported` and never read again. Headless equivalent:
> `python tools/import_config.py --write`.

### More than one printer

**Settings → Printers & plugs → Add a printer** takes a name and a model,
nothing else, so a printer that has been ordered but not delivered can be added
ahead of time. It then shows in the band at the top as *not set up yet* and connects to
nothing. Once it is there, fill in its address, serial and LAN access code on
its own tab (the tab carries its name) and save: it connects there and then.
**Add a plug** on the same page switches on the plug of a printer that has none;
it starts reading as soon as its details are saved. No restart for either - only
changing a connection that is already running needs one.

What each printer has to itself: its MQTT connection, its smart plug (address,
model, poll interval), its camera stream, its USB drive, its raw data, its
maintenance schedule and hours, and its telemetry. What they share: filament
stock, purchases, prices, notes, the cloud account, the **Tapo account** (entered
once on *Printers & plugs*, used by every plug), the recording mode.

- **Overview shows all of them**: one column per printer, side by side, and
  the day added up below (see [Printer › Overview](#printer--overview)). It
  only shows; a click on a column opens that printer's own Now page, where the
  controls are. Now stays one printer's page.
- **The band at the top**, on every page, has each printer with its state,
  progress and time left; a click picks which one the printer pages, Live and
  Maintenance show.
- **History and Statistics** show all printers, each print marked with the one
  that made it, and narrow to one with the filter beside the tabs. Statistics
  also splits the totals by printer.
- **A spool** in either AMS counts as loaded, and the inventory says which
  printer it is in.

**Plugs, idle and standby.** A Tapo plug is read every 20 s (its *Poll every*)
while its printer prints, for the cool-down after and while a page is open;
otherwise at its *Poll when idle* pace - every 5 minutes by default, down to
not at all. A print starting is noticed on its first report either way. With
`tapo` 0.12.2 or newer (Python 3.11+) the plug also reports voltage and
current. **Statistics → Standby** shows, per printer and month, what the plug
drew while nothing printed - the plug's own monthly total minus the prints'
energy - with its cost and, for this month, the average idle draw.

With one printer the band has one entry and the history no printer column; Settings
still opens on *Printers & plugs*, with that one printer's tab beside it. The first printer keeps the settings it always had;
everything recorded before a second one existed belongs to it. Removing a printer
keeps its prints in the history, under its name.

> **P2S, on delivery:** switch on LAN mode live view at the printer for the
> camera, and capture one report with `python tools/capture_sample.py` - the
> P2S is read as a one-nozzle printer that sends partial reports, which is the
> cautious reading until a real report confirms it
> ([internals](docs/INTERNALS.md#more-than-one-printer)).

---

## Backup and restore

The print history is the part nothing else has a copy of. **Settings → Backup**
downloads everything worth keeping — prints, filaments, purchases, notes and
settings — as one JSON file.

Telemetry is deliberately left out (a temperature sample every 20 s: the bulk of
the database, and the only table nothing is computed from), and credentials are
left out unless you ask for them, because a backup gets e-mailed and synced.

Restoring offers two modes and tells you what it will do before it does it:
**merge** inserts what is missing and never overwrites, **replace** empties each
table first and says how many rows that will delete.

For a backup that happens on its own, point the Synology task scheduler at:

```sh
/volume1/apps/bambuforge/venv/bin/python3 \
    /volume1/apps/bambuforge/tools/backup.py export \
    --out /volume1/backup/bambu --keep 30
```

---

## HTTP API

Everything the dashboard does is a plain HTTP endpoint.

| Method & path | Purpose |
|---|---|
| `GET /` | The dashboard (a single HTML file). |
| `GET /events` | **SSE** stream of every printer's live state; each carries its `printer_id`. |
| `GET /api/printers` | The printers, and what each is doing. |
| `POST /api/printers/add` · `POST /api/printers/remove` | Add a printer (`name`, `model`) or take one off the list. |
| `GET /api/state` | One printer's state, once. |
| `GET /api/history?hours=` | Telemetry time-series for the charts. |
| `GET /api/prints?limit=` | Print history with costs. Narrowed by `printer=`, `q=` (words in name, model, file, group), `state=` (`finished`, `failed`, `running`), `material=`, `from=` / `to=` (epoch seconds) and `grouped=` (`1`, `0`); `total` and `sum` cover every match. |
| `GET /api/stats` | Aggregates for the Statistics tab, split by printer; `printer=` narrows it. |
| `GET /api/filaments` | Inventory: identities, usage, stock, prices. |
| `GET /api/storage` | What is on the printer's USB drive, and how full it is. |
| `GET /api/slicer` | What the slicer reader has been doing. |
| `GET /api/settings` · `POST /api/settings` | Read and write settings. |
| `GET /api/backup` · `POST /api/backup/restore` | Export / import everything. |
| `POST /api/restart` | Restart the app in place (same PID, so `start.sh` keeps track of it). Linux only; on Windows restart it from the console. |
| `POST /api/prints/label` | Rename a print. |
| `POST /api/prints/group` | Group prints (`job_ids`, or `group` for all of an existing group) under a name; a blank name ungroups. |
| `POST /api/prints/filament` | Override the filament grams. |
| `POST /api/prints/layerheight` | Set the layer height by hand (`0,2`, `0.2 mm`, `200 µm`). |
| `POST /api/prints/slicer` | Read a print's sliced file from the printer now. |
| `POST /api/prints/finish` | Close a print that never got an end time. |
| `POST /api/prints/delete` | Delete one print (refuses a running job). |
| `POST /api/filaments/add` | Add a filament by hand (`type`, plus `color_name` or `color`; optional `vendor`, `product`, `grams`, `price_per_kg`). |
| `POST /api/filaments/left` | Correct a spool's remaining grams. |
| `POST /api/control` | Pause / resume / stop / light / speed. |
| `POST /api/cloud/refresh` | Trigger a cloud enrichment pass. |
| `GET /api/mw/navs` | MakerWorld: Trending and the categories. |
| `GET /api/mw/browse?nav=&q=&offset=` | MakerWorld: one page of a category, or of a search. |
| `GET /api/mw/design/<id>` | One model, its profiles, and each filament matched against the AMS and the shelf. |
| `GET /api/mw/briefs?ids=` | Title and picture for the models in the print history. |
| `GET /api/mw/collections` | Your MakerWorld collections (needs the Cloud sign-in). |
| `GET /api/mw/collection/<id>?offset=` | One collection and a page of its models. |
| `GET /api/mw/following` | The channels your MakerWorld account follows (needs the Cloud sign-in). |
| `GET /api/mw/creator/<uid>?offset=` | One channel and a page of its models. |
| `GET /api/diag` | What the app is writing, and how often. |

Everything about one machine - state, history, storage, raw data, maintenance,
the print controls, the light, slot assignment, a MakerWorld model's AMS match -
takes `?printer=<id>` (or `"printer"` in a POST body) and means the first printer
without it.

---

## Project layout

| Path | What it is |
|---|---|
| `app.py` | The whole backend: MQTT thread, Flask routes, SSE, background workers. |
| `bambu_state.py` | Turns the printer's messy report into a clean state dict. Pure, with a self-test. |
| `printers.py` | One object per printer: its settings, state, print being watched, plug reading; the maintenance schedule per model. |
| `storage.py` | One store, three backends (SQLite / MariaDB / MySQL). |
| `gcode_meta.py` | Reads slicer metadata off the printer's USB drive over FTPS. |
| `filament_catalog.py` | Colour-code → colour-name table and the order-confirmation parser. |
| `makerworld.py` | Reads MakerWorld through the API behind the website, cached, reduced to a shape of our own. Self-test for the offline parts. |
| `dashboard.html` | The entire frontend — HTML, CSS, JS, i18n. No build step, no external assets. |
| `bootstrap.py` · `config_store.py` · `settings_schema.py` | The connection file, the settings store, and the one table describing every setting. |
| `setup_wizard.py` · `setup.html` | First-run setup, served instead of the dashboard when there is no connection on file. |
| `backup.py` | Export and restore. |
| `deploy/` | `DEPLOY.md`, the SQL for the database, `start.sh`. |
| `tools/` | One-off helpers: cloud login, plug setup, MQTT sniffing, scheduled backups, diagnostics. |
| `tests/` | The test suite — `pwsh tests/runall.ps1`. |
| `docs/INTERNALS.md` | Why the awkward parts are the way they are. Only needed if you change the code. |
| `docs/screenshots/` | The pictures in this README, taken with demo data. |
| `docs/design/` | The design drafts the current pages were built against. |

**Stack:** Python 3 + Flask (threaded, SSE), paho-mqtt over TLS, PyMySQL, optional
`tapo` and `pypdf`, go2rtc for the camera. The frontend is one hand-written HTML
file — vanilla JS, CSS Grid, inline-SVG charts, no framework and no external
assets, which matters on a NAS with no internet access.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Tiles stuck on **"Connecting…"** | Recording mode is **Off**, which intentionally drops the stream. Switch to Auto or On. |
| Dashboard loads but no telemetry | Check `app.log` for a traceback; confirm the printer IP and access code, and that only one instance is running. |
| MQTT keeps connecting and disconnecting | Two instances fighting over the printer's single `bblp` login. `start.sh` guards against this — check for a stray process. |
| `caching_sha2_password cannot be loaded` (MySQL 8) | PyMySQL needs `cryptography`: `./venv/bin/python3 -m pip install -r requirements.txt`. |
| `#1054 Unknown column …` | The schema is behind. Restart the app — columns are migrated on startup. If it persists, check the connection didn't get flipped to SQLite. |
| A print is stuck **"running"** with a runaway duration | The app was down when it ended. Press **Refresh** for cloud enrichment, or click its **Duration** cell and type how long it took (`5h 20m`). |
| No slicer data, or **"no sliced file on the drive"** | There is no USB stick in the printer, or that print's file has since been deleted. Only jobs whose file is still on the stick can be read. |
| A spool shows a **code** (`A00-N04`) instead of a colour name | That code isn't in the built-in table yet. Add it under Settings → Filament. |
| A purchase says **"ambiguous — colour unclear"** | Several colours of that product are on record and the name doesn't single one out (often a German name against an English one). Fix the line's **colour code**, not its name. |
| Uploading a PDF says **"pypdf is not installed"** | It must go in the app's venv: `./venv/bin/python3 -m pip install pypdf`. Or paste the invoice text instead. |
| Live view spins, no picture | The printer serves **one** camera client at a time — close the Handy app and Bambu Studio. If it stays wedged, power-cycle the printer and re-enable LAN Mode Live View. |
| Controls do nothing / "printer not connected" | Recording is **Off**; controls need a live connection. |
| **My collections** or **Channels I follow** is empty or says the login expired | `./venv/bin/python3 tools/why_no_collections.py` (from the app folder) makes the same call with the stored Cloud sign-in and says what came back. An expired login is fixed by signing in again under Settings → Cloud. Meanwhile any collection still opens from its link. |
| **HMS 0500_0500_0001_0007** after a control | The firmware rejected the command. Nothing was written and nothing is damaged — this is why the gcode-based controls ship off. |
| Garbled `°` / `€` / umlauts after editing | A file was round-tripped through PowerShell. Re-edit with a UTF-8-aware tool. |

---

## Disclaimer

This is an independent, unofficial hobby project. It is **not affiliated with,
authorized, sponsored, or endorsed by Bambu Lab or TP-Link (Tapo)**. "Bambu Lab",
"X2D", "AMS", "Tapo" and other product names are trademarks of their respective
owners and are used here only to describe what this software interoperates with.

The tool talks to your own printer over its **local** interfaces and to a smart
plug on your own network. The optional Bambu Cloud enrichment uses an unofficial
API and may be subject to Bambu Lab's terms of service; it is **disabled by
default** — enable it at your own discretion and risk.

Provided **as is**, with no warranty (see [LICENSE](LICENSE)). Credentials are
stored in plaintext (in the database, and the database password in
`instance/db.json`, which is `chmod 600` and git-ignored). That is fine for a
trusted LAN, but the app has no authentication and should **not be exposed to the
public internet**.

## License

Released under the [MIT License](LICENSE).
