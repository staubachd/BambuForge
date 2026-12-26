// The expandable detail row under a print, against the real source.
//
// This is where a wrong MakerWorld link showed up as a real bug: the row builds
// its own URL from design_id, so a row with no model of its own must produce no
// link at all rather than the last one it saw. The rest is about a table that
// stays aligned - a full-width row must span exactly as many columns as the
// header has - and about not inventing values it does not have.
const path = require("path");
const SRC_DIR = process.env.BAMBU_SRC || path.join(__dirname, "..");
const fs = require("fs"), vm = require("vm");
const html = fs.readFileSync(path.join(SRC_DIR, "dashboard.html"), "utf8");
const src = html.match(/<script>([\s\S]*?)<\/script>/)[1];
const lines = src.split("\n");
function grab(sig) {
  const s = lines.findIndex(l => l.startsWith(sig));
  if (s < 0) throw new Error("not found: " + sig);
  let e = s; while (lines[e] !== "}") e++;
  return lines.slice(s, e + 1).join("\n");
}

const ctx = {
  t: s => s, ico: n => `<svg data-i="${n}"></svg>`,
  esc: s => String(s == null ? "" : s).replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;"),
  money: (v, c) => `${c} ${Number(v || 0).toFixed(2)}`,
  kgF: g => (Math.abs(g) >= 1000 ? (g / 1000).toFixed(2) + " kg" : Math.round(g) + " g"),
  fmtDur: (a, b) => (a && b ? Math.round((b - a) / 60) + " min" : "—"),
  swatch: c => `<i data-c="${c}"></i>`,
  filName: f => f.product || f.type || "?",
  mwBriefs: {},       // the models looked up for the history; none yet here
};
vm.createContext(ctx);
// detailRow leans on these; grabbed from the page rather than stubbed, so the
// panel is exercised with the real precedence and the real formatting
// ceil2 is a one-liner, so it is taken by its line rather than grabbed
vm.runInContext(lines.find(l => l.startsWith("function ceil2(")), ctx);
{ const i = lines.findIndex(l => l.startsWith("const slotName"));
  vm.runInContext(lines.slice(i, i + 2).join("\n"), ctx); }
for (const fn of ["function paidDiffers(", "function fmtLH(", "function lhOf(", "function fmtMin(",
                  "function sliceBlock(", "function slotLine(",
                  "function mwBriefBlock(", "function detailRow("]) {
  vm.runInContext(grab(fn), ctx);
}
const detail = r => vm.runInContext("detailRow(" + JSON.stringify(r) + ", '€')", ctx);

const BASE = {job_id: "j1", name: "bracket.3mf", started_at: 1750000000,
              ended_at: 1750003600, total_layers: 120, filament_g: 61.5,
              filament_detail: [], energy_wh: 180, cost: 0.05};

// --- a print of a MakerWorld model links to it -----------------------------
let h = detail({...BASE, design_id: "424242", profile_id: "7"});
if (!/makerworld\.com\/models\/424242/.test(h))
  throw new Error("no link for a print that has a model id: " + h.slice(0, 300));
if (!/profileId-7/.test(h)) throw new Error("the plate is missing from the link");
console.log("a model print links to:", h.match(/https:\/\/makerworld[^"']+/)[0]);
if (!/data-mw="424242"/.test(h))
  throw new Error("no way to open the model on the MakerWorld tab");
// and once the model has been looked up, the panel names it
ctx.mwBriefs["424242"] = {title: "Bracket <v2>", cover: "https://x/c.webp", creator: "me"};
h = detail({...BASE, design_id: "424242"});
if (!/Bracket &lt;v2&gt;/.test(h) || !/ me</.test(h))
  throw new Error("the model's title and maker are not shown (or not escaped)");
delete ctx.mwBriefs["424242"];
console.log("it opens on the MakerWorld tab, with the model's title once known");

// --- a self-sliced print links to nothing ----------------------------------
h = detail({...BASE});
if (/makerworld/.test(h))
  throw new Error("a print with no model id still produced a MakerWorld link - "
                  + "this is exactly how a row showed the PREVIOUS print's model");
console.log("a self-sliced print produces no link at all");

// --- it names the printer that made it, always - one printer or several -------
h = detail({...BASE, printer_id: "p2", printer_name: "P2S <neu>"});
if (!/P2S &lt;neu&gt;/.test(h))
  throw new Error("the detail panel does not say which printer made the print (or does not escape it)");
if (!/P1/.test(detail({...BASE})))
  throw new Error("a print from before there were printer ids names no printer");
console.log("the panel names the printer the print was made on");

// --- a model with no plate still links, without a dangling fragment --------
h = detail({...BASE, design_id: "424242"});
if (!/makerworld\.com\/models\/424242/.test(h)) throw new Error("no link: " + h);
if (/profileId-(?:undefined|null|")/.test(h))
  throw new Error("the link has an empty plate fragment: "
                  + h.match(/https:\/\/makerworld[^"']*/)[0]);
console.log("a model with no plate:", h.match(/https:\/\/makerworld[^"']+/)[0]);

// --- the id goes through the URL encoder -----------------------------------
h = detail({...BASE, design_id: 'x"><script>alert(1)</script>'});
if (/<script>alert/.test(h))
  throw new Error("a model id broke out of the href and became markup");
console.log("a hostile model id is encoded, not executed");

// --- what it does not know, it does not invent -----------------------------
h = detail({job_id: "j2", name: "x", filament_detail: []});
if (/NaN|undefined|null/.test(h))
  throw new Error("a row with almost no data rendered NaN/undefined: "
                  + h.replace(/\s+/g, " ").slice(0, 240));
console.log("a nearly empty row renders no NaN and no undefined");

// an error is shown when there is one, and the line is absent when there is not
if (!/Error/.test(detail({...BASE, error_code: "0300_1"})))
  throw new Error("a failed print does not show its error code");
if (/Error/.test(detail({...BASE})))
  throw new Error("a clean print shows an empty Error line");
console.log("the error line appears only when there is an error");

// --- a manual weight override wins over the cloud's estimate ---------------
h = detail({...BASE, filament_g: 61.5, filament_g_manual: 70});
if (!/70/.test(h))
  throw new Error("a hand-corrected weight is not shown: " + h.replace(/\s+/g, " ").slice(0, 300));
console.log("a hand-corrected weight is what the detail shows");

// --- the colour of a past print stays readable ------------------------------
// This is the whole point of the per-slot block: "Bambu PLA" names a dozen
// blacks, so a print whose colour is only a stored hex is a print you cannot
// repeat. The swatch, the name and the copyable code all have to survive.
const SLOT = {slot: 1, brand: "Bambu", type: "PLA", grams: 28.3,
              color: "AA0000", color_name: "Scarlet Red"};
h = detail({...BASE, filament_detail: [{...SLOT, slot: 129}]});
if (!/Slot HT-A /.test(h)) throw new Error("a print from the AMS HT does not say so");
h = detail({...BASE, filament_detail: [SLOT]});
// The stored hex has no '#'. Written into a custom property as-is it is invalid
// at computed-value time and every swatch renders colourless - which is exactly
// how the colour went missing from the history in the first place.
let sw = h.match(/--sw:([^"';]+)/);
if (!sw) throw new Error("the slot line lost its swatch");
if (!/^#[0-9A-F]{6}$/i.test(sw[1].trim()))
  throw new Error(`the swatch is set to "${sw[1].trim()}" - a CSS colour needs `
                  + "the '#', or the dot renders colourless");
if (!/Scarlet Red/.test(h)) throw new Error("the colour's name is not shown: " + h);
if (!/data-hex="#AA0000"/.test(h))
  throw new Error("the colour code is not there to copy: " + h);
console.log("a slot shows swatch", sw[1].trim(), "· name · copyable code");

// a print from before the names existed still renders, without inventing one
h = detail({...BASE, filament_detail: [{slot: 1, type: "PLA", grams: 5}]});
if (/undefined|null|NaN/.test(h))
  throw new Error("a slot with no colour invented one: " + h.replace(/\s+/g, " ").slice(0, 240));
if (/hexchip/.test(h)) throw new Error("a slot with no colour offered a code to copy");
console.log("a slot with no recorded colour shows no swatch colour and no code");

// --- the price actually paid rides along, only when it differs -------------
h = detail({...BASE, filament_cost: 2.5, total_cost: 2.55,
            filament_cost_paid: 2.0, total_cost_paid: 2.05});
if (!/At price paid/.test(h) || !/€ 2\.05/.test(h))
  throw new Error("a discounted print does not show what it cost at the price paid");
h = detail({...BASE, filament_cost: 2.5, total_cost: 2.55,
            filament_cost_paid: 2.5, total_cost_paid: 2.55});
if (/At price paid/.test(h))
  throw new Error("an undiscounted print repeats its total as the price paid");
console.log("the at-price-paid line shows for a discount and stays away without one");

// --- the table stays aligned ------------------------------------------------
// Every full-width row must span exactly as many columns as the header has, or
// it tears the alignment of the whole table.
const head = html.slice(html.indexOf("tb.innerHTML =\n"));
const cols = (head.slice(0, head.indexOf("` +")).match(/<th[ >]/g) || []).length;
if (cols < 5) throw new Error("could not count the history header columns");
for (const [what, re] of Object.entries({
  "detail panel": /<tr class="detail"><td colspan="(\d+)">/,
  "divider": /<tr class="divider"><td colspan="(\d+)">/,
})) {
  const m = html.match(re);
  if (!m) throw new Error(`the ${what} row is gone`);
  if (+m[1] !== cols)
    throw new Error(`the ${what} spans ${m[1]} columns; the header has ${cols}`);
}
// a group's sums stand under the same headings as the prints' own figures, so
// its row has the header's cells one for one, classes included - a column shed
// on a narrow table has to go from both
const cellsOf = (s, tag) => [...s.matchAll(new RegExp(`<${tag}(?: class="([^"$]*))?`, "g"))]
  .map(m => ((m[1] || "").match(/\bc-\w+|\bsel\b|\bdel\b|\bexp\b/) || [""])[0]);
const want = cellsOf(head.slice(0, head.indexOf("` +")), "th(?=[ >])").join(" ");
for (const fn of ["function groupHead(", "function printRow("]) {
  const got = cellsOf(grab(fn), "td(?=[ >])").join(" ");
  if (got !== want) throw new Error(`${fn}) has other cells than the header:\n  ${got}\n  ${want}`);
}
console.log(`${cols} columns: panel and divider span them, group and print rows match them`);

// --- on a laptop the total must not end up past the right edge -------------
// Narrow tables shed columns instead of scrolling the total out of view; the
// total itself must never be one of them.
const hdr = head.slice(0, head.indexOf("` +"));
const totTh = hdr.match(/<th class="([^"]*)">\$\{t\("Total"\)\}<\/th>/);
if (!totTh || /\bc-/.test(totTh[1])) throw new Error("the Total column can be hidden");
for (const c of ["c-pow", "c-fcost", "c-wh", "c-lay", "c-g"]) {
  if (!new RegExp(`<th class="[^"]*\\b${c}\\b`).test(hdr))
    throw new Error(`the header has no ${c} column to shed`);
  if (!new RegExp(`@container[^{]*\\{[^}]*\\.${c}\\b`).test(html))
    throw new Error(`nothing sheds ${c} on a narrow table`);
}
if (!/\.hist-scroll\{[^}]*container-type:inline-size/.test(html))
  throw new Error("the history table's box is no longer a size container");
console.log("a narrow table sheds the split columns, never the total");

// --- and the day filter drills into this same table ------------------------
// The server does the filtering, so what matters is the query the page asks:
// the picked day as [midnight, next midnight), also across a clock change.
const f = {URLSearchParams, HIST_PRINTER: "", dayFilter: null, histView: "timeline",
           histF: {q: "", state: "", material: "", period: "", from: "", to: ""}};
vm.createContext(f);
for (const s of ["const histQ =", "const dayStart =", "const dayKey ="])
  vm.runInContext(lines.find(l => l.startsWith(s)).replace(/^const /, "var "), f);
for (const fn of ["function histRange(", "function histFQ("]) vm.runInContext(grab(fn), f);
const ask = () => Object.fromEntries(new URLSearchParams(vm.runInContext("histFQ()", f)));
if (Object.keys(ask()).length) throw new Error("no filter set, yet the query narrows: " + JSON.stringify(ask()));
f.dayFilter = "2026-10-25";
let a = ask();
if (+a.from !== new Date(2026, 9, 25).getTime() / 1000 || +a.to !== new Date(2026, 9, 26).getTime() / 1000)
  throw new Error("the day picked in the chart is not the period asked for: " + JSON.stringify(a));
f.dayFilter = null;
Object.assign(f.histF, {q: "a&b=c", state: "failed", material: "PLA-CF", period: "custom",
                        from: "2026-12-01", to: "2026-12-05"});
f.HIST_PRINTER = "p2"; f.histView = "groupsonly";
a = ask();
if (a.q !== "a&b=c" || a.state !== "failed" || a.material !== "PLA-CF" || a.printer !== "p2" || a.grouped !== "1")
  throw new Error("a filter got lost or mangled on the way out: " + JSON.stringify(a));
if (+a.to !== new Date(2026, 11, 6).getTime() / 1000)
  throw new Error("the last day of a period has to be in it");
console.log("the table asks for the picked day, and for every filter set");
console.log("ok");
