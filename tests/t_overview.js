// The overview (Printer > Overview, a tab of its own), against the real source.
//
// What matters: a card says what its own printer is doing and nothing of the
// other's; a printer that is not talking shows no figures at all (they would be
// old ones); a job name from the printer cannot inject markup; the cost and the
// feeding spool appear while it prints; the strip on top adds the printers up;
// and the overview is a tab of its own while Now stays one printer's page.
const path = require("path");
const SRC_DIR = process.env.BAMBU_SRC || path.join(__dirname, "..");
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(path.join(SRC_DIR, "dashboard.html"), "utf8")
  .match(/<script>([\s\S]*?)<\/script>/)[1];
const lines = src.split("\n");
function grab(sig) {
  const s = lines.findIndex(l => l.startsWith(sig));
  if (s < 0) throw new Error("not found: " + sig);
  let e = s; while (lines[e] !== "}" && lines[e] !== "};") e++;
  return lines.slice(s, e + 1).join("\n");
}
const line = sig => {
  const l = lines.find(x => x.startsWith(sig));
  if (!l) throw new Error("not found: " + sig);
  return l;
};

const ctx = {
  t: s => s, ico: n => `<svg data-i="${n}"></svg>`, LANG: "en", ceil2: x => Math.ceil(x * 100) / 100,
  ovPrints: [], ovCur: "€", PRINTERS_LIST: [], PRINTERS_LOADED: true,
};
vm.createContext(ctx);
vm.runInContext([
  grab("const STATE_TOKEN"), line("const STATE_TAG"), line("const BUSY_STATES"), line("const dec"),
  line("const multiPrinter"), line("const kgF"),
  line("const ovIsToday"), line("const ovGrams"), line("const ovHm"), line("const ovOnline"),
  lines.slice(lines.findIndex(l => l.startsWith("const ovWhen")), lines.findIndex(l => l.startsWith("const ovWhen")) + 2).join("\n"),
  grab("function esc("), grab("function money("), grab("function fmtMoney("),
  grab("function fmtEta("), grab("function fmtEnd("), grab("function amsTrays("), grab("function amsClimate("), grab("function slotSwitch("),
  lines.slice(lines.findIndex(l => l.startsWith("const slotName")), lines.findIndex(l => l.startsWith("const slotName")) + 2).join("\n"),
  grab("function filLine("), grab("function filChip("), grab("function activeTray("), grab("function printerStatus("),
  grab("function printerDot("), grab("function trayTitle("), grab("function fmtDur("),
  grab("function ovLast("), grab("function ovFacts("), grab("function ovBody("),
  grab("function ovSum("), grab("function ovDay("), grab("const NAV = {"),
  "var STATES = {};",
].join("\n"), ctx);

const P = (id, extra) => Object.assign({id, name: id.toUpperCase(), model: "X2D", configured: true}, extra);
const state = (id, job, extra) => Object.assign({
  printer_id: id, connected: true, stream_enabled: true, job,
  temps: {nozzles: [{temp: 220, target: 220, label: "Nozzle 1"}, {temp: 40, target: 0, label: "Nozzle 2"}],
          bed: {cur: 60, target: 60}, chamber: {cur: 35, target: 0}},
  ams: {active_tray: 1, units: [{trays: [
    {id: 0, type: "PLA", color: "#ffffff", brand: "Bambu PLA Basic", remain_pct: 80},
    {id: 1, type: "PETG", color: "#000000", brand: "Bambu PETG HF", remain_pct: 35},
    {id: 2}, {id: 3}]}], external: []},
  power: {watts: 180.4, today_wh: 1234},
  speed: {level: "Sport"}, fans: {cooling: 80},
  printer: {wifi_dbm: -52}, machine: {firmware_update: "01.02.03.00"},
  hms: [], errors: {},
}, extra || {});
// the cells of one printer's column, by row
const html = (p, s) => Object.values(vm.runInContext("ovBody", ctx)(p, s)).join("\n");

// --- printing: progress, times, cost, the spool feeding ---------------------
const busy = state("p1", {state_label: "Printing", state: "RUNNING", percent: 42, remaining_min: 97,
  layer: 118, total_layers: 280, name: "Bracket <img src=x onerror=alert(1)>.3mf",
  stage: "Changing filament", stage_id: 4, fil_changes: {done: 3, total: 12},
  slice: {layer_h: 0.2},
  live_cost: {so_far: 0.38, projected: 0.91, currency: "€", grams_so_far: 20.4, grams_total: 48,
              energy_wh: 310}});
const T0 = Math.floor(Date.now() / 1000);
ctx.ovPrints = [{printer_id: "p1", job_id: "9", started_at: T0 - 2 * 3600 - 300, name: "Bracket"}];
let h = html(P("p1"), busy);
assert(h.includes(">42 %<"), "the percent is missing");
assert(h.includes("1h 37m"), "the remaining time is missing");
assert(h.includes("118 / 280"), "the layer is missing");
assert(!h.includes("<img"), "a job name from the printer was written as markup");
assert(h.includes("&lt;img"), "the job name is not shown escaped");
assert(h.includes("€ 0.38") && h.includes("€ 0.91"), "cost so far / at the end missing: " + h);
assert(h.includes("180 W"), "the plug's watts are missing");
assert(h.includes("PETG"), "the feeding spool (slot 2) is not named");
assert((h.match(/ov-sp[^"]*\bon\b/g) || []).length === 1, "not exactly one slot marked as feeding");
assert(h.includes("A1 · 80%") || h.includes("1 · 80%"), "a spool's remaining share is missing: " + h);
assert(h.includes("height:35%"), "the spool level is not drawn to what is left");
assert(h.includes("Changing filament"), "the stage within the print is missing");
assert(h.includes("3 / 12"), "the filament changes are missing");
assert(h.includes("0.20 mm"), "the layer height is missing");
assert(h.includes(">Sport<") && h.includes("80 %"), "speed or part cooling missing");
assert(h.includes("20 / 48 g") && h.includes("0.31 kWh"), "material or energy of the job missing");
assert(h.includes("2h 5m"), "how long it has been running is missing: " + h);
assert(h.includes("-52 dBm") && h.includes("01.02.03.00"), "Wi-Fi or the waiting update missing");
assert(h.includes('class="tag run"'), "a printing column has no state tag");
assert(h.includes("220°") && h.includes("/ 220°"), "nozzle temperature/target missing");
console.log("printing: percent, times, layer, stage, changes, cost, material, spools, machine");

// --- idle: the state, the printer's OWN last print, no pill, no cost --------
ctx.ovPrints = [
  {printer_id: "p2", started_at: T0 - 600, ended_at: T0 - 60, name: "Star", total_cost: 1.89, filament_g: 99},
  {printer_id: "p1", started_at: T0 - 4000, ended_at: T0 - 400, name: "Hook", total_cost: 0.2,
   filament_g: 12, final_state: "FAILED"},
];
const idle = state("p1", {state_label: "Idle", state: "IDLE",
  live_cost: {so_far: 9, projected: 9}});
h = html(P("p1"), idle);
assert(h.includes("Ready"), "idle is not called Ready");
assert(h.includes("Hook") && !h.includes("Star"), "the last print is not this printer's own: " + h);
assert(!vm.runInContext("ovBody", ctx)(P("p1"), idle).head.includes('class="tag'),
  "idle shows the state twice (tag by the name and headline)");
assert(!h.includes("€ 9"), "a leftover live cost is shown while idle");
assert(h.includes("1.23 kWh"), "idle shows no energy for today");
assert(h.includes("Failed"), "a failed last print is not marked as failed");
assert(h.includes("12 g") && !h.includes("99 g"), "today's filament is not this printer's own: " + h);
assert(h.includes("1 print finished"), "idle shows nothing of today");
console.log("idle: Ready, its own last print, no tag, no stale cost");

// --- not talking: no figures at all -----------------------------------------
// printerStatus() reads STATES, as the page does: the card is drawn from the same frame
const off = state("p2", {state_label: "Printing", percent: 50}, {connected: false});
vm.runInContext("STATES", ctx).p2 = off;
h = html(P("p2"), off);
assert(h.includes("Offline"), "an offline printer is not called Offline");
assert(!h.includes("%") && !h.includes(" W<"), "an offline printer shows old figures: " + h);
h = html(P("p3", {configured: false}), undefined);
assert(h.includes("not set up yet"), "a printer that is not set up does not say so");
console.log("offline / not set up: status only, no figures");

// --- no AMS, one spool on the external holder: that one is printing ---------
const p2s = state("p2", {state_label: "Printing", state: "RUNNING", percent: 10, remaining_min: 30},
  {ams: {active_tray: null, units: [], external: [{type: "PLA", color: "#ff0000", brand: "Sunlu PLA"}]}});
h = html(P("p2"), p2s);
assert(h.includes("Sunlu PLA"), "the external spool is not named while it prints: " + h);
assert(/ov-sp[^"]*\bon\b/.test(h), "the external spool is not marked as feeding");
h = html(P("p2"), Object.assign({}, p2s, {ams: {active_tray: null, units: [],
  external: [{type: "PLA", color: "#ff0000", remain_pct: 0}]}}));
assert(!h.includes("EXT · 0%") && h.includes("height:100%"), "the external spool's 0 is shown as empty: " + h);
console.log("no AMS: the external spool is the one printing");

// --- the strip: what the printers add up to ---------------------------------
ctx.PRINTERS_LIST = [P("p1"), P("p2")];
const st = vm.runInContext("STATES", ctx);
st.p1 = busy;
st.p2 = state("p2", {state_label: "Idle", state: "IDLE"}, {power: {watts: 9.6, today_wh: 766}});
h = vm.runInContext("ovSum", ctx)();
assert(h.includes("190 W") && h.includes("2.00 kWh"), "power now / today not summed: " + h);
assert(h.includes("2 prints finished") && h.includes("111 g"), "today's finished prints not added up: " + h);
// one printer: the line is still there, with nothing of a second one in it
ctx.PRINTERS_LIST = [P("p1")];
h = vm.runInContext("ovSum", ctx)();
assert(h.includes("180 W") && !h.includes("190 W"), "one printer's line is wrong: " + h);
console.log("today's line: prints, filament, energy, power now");

// --- the day: one lane a printer, what ran in it, nothing that is not there --
ctx.PRINTERS_LIST = [P("p1"), P("p2")];
const N = Math.floor(Date.now() / 1000), D = new Date().setHours(0, 0, 0, 0) / 1000;
ctx.ovPrints = [
  {printer_id: "p1", started_at: N - 60, name: "Now <b>"},                          // printing
  {printer_id: "p2", started_at: N - 60, name: "Ghost"},                            // p2 is idle: not running
  {printer_id: "p2", started_at: D - 7200, ended_at: D - 3600, name: "Yesterday"},
  {printer_id: "p2", started_at: D - 3600, ended_at: D + 60, name: "Overnight", final_state: "FAILED"},
];
h = vm.runInContext("ovDay", ctx)();
assert.strictEqual((h.match(/class="lane"/g) || []).length, 2, "not one lane per printer");
assert(h.includes("Now &lt;b&gt;") && h.includes("job run"), "the running print is not in its lane: " + h);
assert(!h.includes("Ghost"), "a print the printer no longer knows about is drawn as running");
assert(!h.includes("Yesterday"), "a print that ended yesterday is drawn into today");
assert(/job fail"[^>]*left:0\.0%/.test(h), "a print from last night does not start at midnight: " + h);
assert(![...h.matchAll(/left:([\d.]+)%;width:([\d.]+)%/g)].some(m => +m[1] + +m[2] > 100.11), "a print runs past midnight");
console.log("the day: a lane each, cut at midnight, no ghosts");

// --- the overview is a tab of its own; Now stays one printer's page ---------
const NAV = vm.runInContext("NAV", ctx);
assert.strictEqual(NAV.printer.slice(0, 2).map(v => v[0]).join(","), "all,now",
  "Overview is not the first tab with Now beside it");
assert.strictEqual(NAV.printer[0][1], "Overview");
console.log("Overview first, Now beside it");
console.log("ok");
