// Colour contracts for the palette, whatever the palette currently is.
//
// This started as a check on one two-colour pair and kept being wrong about the
// next one: a rule saying "the brand colour is never the accent" was really a
// proxy for "the accent must be readable", and an ink-picker check pinned an
// exact return value that only held while the brand colour was pale. What
// survives is the part that is true of every scheme - the contrast of each pair
// the stylesheet actually renders together, in both themes and both documents.
// The app source, relative to this file rather than an absolute path.
const _path = require("path");
const SRC_DIR = process.env.BAMBU_SRC || _path.join(__dirname, "..");
const _src = n => _path.join(SRC_DIR, n);
const fs = require("fs");

const hex = h => [1,3,5].map(i => parseInt(h.slice(i,i+2),16));
const lin = v => { v /= 255; return v <= .03928 ? v/12.92 : ((v+.055)/1.055)**2.4; };
const lum = h => { const [r,g,b] = hex(h); return .2126*lin(r)+.7152*lin(g)+.0722*lin(b); };
const ratio = (a,b) => { const [x,y] = [lum(a),lum(b)].sort((p,q)=>q-p);
                         return (x+.05)/(y+.05); };

function tokens(css, sel){
  const at = css.indexOf(sel + "{");
  if (at < 0) throw new Error("no " + sel + " block");
  const body = css.slice(at + sel.length + 1, css.indexOf("}", at));
  const out = {};
  for (const m of body.matchAll(/(--[\w-]+)\s*:\s*([^;]+)/g)) out[m[1]] = m[2].trim();
  return out;
}

for (const file of ["dashboard.html"]) {
  const css = fs.readFileSync(_src(file), "utf8")
    .match(/<style>([\s\S]*?)<\/style>/)[1];
  const themes = {
    light: tokens(css, ":root:root"),
    dark:  tokens(css, ':root:root[data-theme="dark"]'),
  };
  console.log(`\n${file}`);
  for (const [name, t] of Object.entries(themes)) {
    checkPairs(file, name, t);
  }
  // A pale colour cannot be text on a light ground. That used to be asserted as
  // "the brand colour is never --accent", which was a PROXY for the real rule
  // and wrong for any pair whose brand colour is a mid-tone: #3447AA is 8:1 on
  // white and makes a perfectly good accent. The real rule is the contrast of
  // whatever is actually used as text, which the pairs above already cover - so
  // what is left to state is that the fill/ink split is honest.
  for (const [name, t] of Object.entries(themes)) checkAccent(name, t);

  // one place for colours: past the two token blocks only the camera's black, the
  // shade behind a dialog and the ink of a finished fill may be written out
  const rest = css.slice(css.indexOf("/* ---------- base"));
  const loose = [...rest.matchAll(/#[0-9a-fA-F]{3,8}\b/g)].map(m => m[0]).filter(c => c !== "#000");
  if (loose.length) throw new Error("colours outside the token blocks: " + loose.join(" "));
  console.log("  no colour hardcoded outside the token blocks");
}

// One stylesheet. The page used to carry three on top of each other - a base, a
// layer over it and a look over that - and each drifted from the others. Every
// token is defined once per theme, and there is no second block to define more.
{
  const html = fs.readFileSync(_src("dashboard.html"), "utf8");
  const blocks = (html.match(/<style[ >]/g) || []).length;
  if (blocks !== 1) throw new Error(`${blocks} <style> blocks - the page has one stylesheet`);
  if (/data-look/.test(html)) throw new Error("a look layered over the stylesheet is back (data-look)");
  const base = html.match(/<style>([\s\S]*?)<\/style>/)[1];
  if ((base.match(/--bg:/g) || []).length !== 2)
    throw new Error("--bg has to be defined twice: once light, once dark");
  for (const [name, sel] of [["light", ":root:root"], ["dark", ':root:root[data-theme="dark"]']]) {
    const t = tokens(base, sel);
    // the lighter accent used for links on dark
    const r = ratio(t["--accent-fg"], t["--surface"]);
    if (r < 4.5) throw new Error(`${name}: --accent-fg is ${r.toFixed(2)}:1 on the card`);
  }
  // the setup page stands alone, so its colours are a copy - of these
  const setup = fs.readFileSync(_src("setup.html"), "utf8").match(/<style>([\s\S]*?)<\/style>/)[1];
  for (const [sel, mine] of [[":root:root", ":root"], [':root:root[data-theme="dark"]', ':root:not([data-theme="light"])']]) {
    const a = tokens(base, sel), b = tokens(setup, mine);
    for (const k of Object.keys(b)) if (a[k] && a[k] !== b[k])
      throw new Error(`setup.html ${mine} has ${k} ${b[k]}, the dashboard ${a[k]}`);
  }
  console.log("\none stylesheet, every token defined once per theme, setup.html in the same colours");
}

function checkAccent(name, t){
  const asText = ratio(t["--accent"], t["--surface"]);
  const asFill = ratio(t["--accent-ink"], t["--accent"]);
  console.log(`  ${name}: accent as text ${asText.toFixed(1)}:1, ` +
              `fill ${t["--accent"]} with ${t["--accent-ink"]} on it ${asFill.toFixed(1)}:1`);
  // a colour too pale to be text must not be the one carrying links
  if (asText < 4.5)
    throw new Error(`${name}: --accent ${t["--accent"]} is only ${asText.toFixed(2)}:1 ` +
                    "on the card - it cannot carry links or the active subnav");
}

function checkPairs(file, name, t){
    // every pair the stylesheet actually renders together
    const pairs = [
      ["body text",        t["--text"],      t["--bg"],       4.5],
      ["secondary text",   t["--text-2"],    t["--surface"],  4.5],
      ["muted text",       t["--text-3"],    t["--surface"],  4.5],
      ["text on a card",   t["--text"],      t["--surface"],  4.5],
      ["muted on a head",  t["--text-3"],    t["--surface-2"], 4.5],
      // the selected half of a switch is the page turned inside out
      ["switch, selected", t["--surface"],   t["--text"],     4.5],
      // what is running: its tag and its spool
      ["running tag",      t["--accent-fg"], t["--surface"],  4.5],
      // accent as TEXT: links, the active subnav, sort arrows
      ["accent as text",   t["--accent"],    t["--surface"],  4.5],
      // accent as a FILL with --accent-ink on it
      ["ink on accent",    t["--accent-ink"], t["--accent"],  4.5],
      // a failure message is the one solid status fill
      ["ink on danger",    t["--bg"],        t["--danger"],   4.5],
      ["good as text",     t["--good"],      t["--surface"],  4.5],
      ["warning as text",  t["--warn"],      t["--surface"],  4.5],
      ["danger as text",   t["--danger"],    t["--surface"],  4.5],
      // chart series have to be visible against the plot ground
      ["series noz0",      t["--s-noz0"],    t["--surface"],  3.0],
      ["series noz1",      t["--s-noz1"],    t["--surface"],  3.0],
      ["series bed",       t["--s-bed"],     t["--surface"],  3.0],
      ["series chamber",   t["--s-chamber"], t["--surface"],  3.0],
      ["series power",     t["--s-power"],   t["--surface"],  3.0],
    ];
    for (const [what, fg, bg, min] of pairs) {
      if (!fg || !bg) throw new Error(`${name}: ${what} has an undefined token`);
      const r = ratio(fg, bg);
      const mark = r >= min ? "ok " : "FAIL";
      if (name === "light" && file === "dashboard.html")
        console.log(`  ${mark} ${what.padEnd(16)} ${fg} on ${bg}  ${r.toFixed(1)}:1 (min ${min})`);
      if (r < min)
        throw new Error(`${file} ${name}: ${what} is ${r.toFixed(2)}:1, needs ${min} (${fg} on ${bg})`);
    }
    console.log(`  ${name}: all ${pairs.length} pairs pass`);
}

// A state is a word in its own colour, in a tag or a table row, never a solid
// fill - so what has to hold is that every state colour is readable on the
// darkest thing it stands on (a table head, a hovered row), in both themes.
const STATES = ["--accent", "--good", "--warn", "--danger", "--info", "--text-3"];
for (const file of ["dashboard.html"]) {
  const css = fs.readFileSync(_src(file), "utf8")
    .match(/<style>([\s\S]*?)<\/style>/)[1];
  const themes = {light: tokens(css, ":root:root"),
                  dark:  tokens(css, ':root:root[data-theme="dark"]')};
  for (const [name, t] of Object.entries(themes)) {
    for (const s of STATES) {
      const r = ratio(t[s], t["--surface-2"]);
      if (file === "dashboard.html")
        console.log(`  ${name.padEnd(5)} ${s.padEnd(10)} on the chip  ${r.toFixed(1)}:1`);
      if (r < 3.0)
        throw new Error(`${file} ${name}: ${s} is ${r.toFixed(2)}:1 on the state chip`);
    }
  }
}
console.log("every state colour reads on the chip");

// Orange means running, selected or the main action. The rail's current section
// is the one solid block of it in the frame; the tabs under it get a line, a
// switch is inverted, a state is outlined.
const shell = fs.readFileSync(_src("dashboard.html"), "utf8")
  .match(/<style>([\s\S]*?)<\/style>/)[1];
if (!/\.rsec\.on\{[^}]*background:var\(--accent\); color:var\(--accent-ink\)/.test(shell))
  throw new Error("the rail's current section is not marked, or its label has the wrong ink");
// What is banned is a solid block of accent, not the accent itself: a TINT
// (--accent-soft) plus a marker edge is how selection is meant to read.
for (const [what, re] of [
  ["the logo",            /\.logo\{[^}]*background:var\(--accent\)/],
  ["the active AMS slot", /\.spool\.active\{[^}]*background:var\(--accent\)/],
  ["the open tab",        /\.subnav button\.on\{[^}]*background:var\(--accent\)/],
  ["a switch",            /\.seg button\.on\{[^}]*background:var\(--accent\)/],
  ["a state tag",         /\.tag(?:\.\w+)?\{[^}]*background:var\(--accent\)/],
]) {
  if (re.test(shell)) throw new Error(what + " is filled with the accent again");
}
console.log("one accent block in the frame; tabs, switches, tags and the loaded slot are not");

// The loaded AMS slot has to differ from an idle one by more than a border
// shade. It regressed to exactly that - the neutralising pass gave it the same
// background value as the base tile - and the result was invisible.
const act  = (shell.match(/\.spool\.active\{([^}]*)\}/) || [])[1] || "";
const base = (shell.match(/\n  \.spool\{([^}]*)\}/) || [])[1] || "";
const bg = t => ((t.match(/background:([^;}]+)/) || [])[1] || "").trim();
if (!bg(act)) throw new Error("the loaded AMS slot sets no background of its own");
if (bg(act) === bg(base))
  throw new Error(`the loaded AMS slot has the same background as an idle one (${bg(act)})`);
if (!/box-shadow:\s*inset/.test(act))
  throw new Error("the loaded AMS slot has no marker edge");
console.log(`the loaded slot is tinted (${bg(act)} vs ${bg(base)}) and marked`);
console.log("ok");
