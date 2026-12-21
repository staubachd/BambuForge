# Design reference

## The current look: Leitstand

Drafted in [`neu/`](neu/) before it was built, and the reference the live pages
were built against. [`neu/leitstand-komplett.html`](neu/leitstand-komplett.html)
shows it on every page, clickable, with dialogs, an idle printer and the setup;
open it in a browser. All figures in it are invented.

What holds it together, in `dashboard.html`:

- **One stylesheet.** The page used to carry three on top of each other.
  Colours are tokens, defined once for light and once for dark; type has seven
  sizes (`--t1` … `--t7`). `setup.html` stands alone and carries the same colours.
  `tests/t_palette.js` checks both, and the contrast of every pair in use.
- **Orange means running, selected or the main action** – nothing else. A state
  is a word in its own colour, never a filled block.
- **The band at the top** shows every printer on every page; the narrow rail
  leaves the width to the tables.
- **Model pictures only on the MakerWorld pages.**

Where the built page differs from the draft, the built page is right: it shows
only what the app actually knows, and leaves out a panel rather than fill it
with a guess.

It was chosen from three drafts, each with the overview, the Now page and the
history, light and dark. The model pictures were rendered for them.

- [`neu/leitstand.html`](neu/leitstand.html) – dense and technical, both printers
  in a status band on every page; chosen, in Kammer's colours
- [`neu/werkbank.html`](neu/werkbank.html) – led by the model pictures, neutral
  surfaces, colour comes from the filament
- [`neu/schichtbuch.html`](neu/schichtbuch.html) – rules instead of boxes, the
  layer column as the recurring sign

## The look before: Kammer

The look the pages had until December 2026. Its colours live on in the current
one; layout, type and components do not. The **Printer › Now** page:

- [`jetzt-entwurf.html`](jetzt-entwurf.html) – the draft as static HTML (open it
  in a browser; all figures in it are sample data)
- [`jetzt-entwurf.png`](jetzt-entwurf.png) – the same, as a picture

The other pages, one static HTML file each: `entwurf-*.html` (Hardware, USB
drive, raw data, live view, history, statistics, filament inventory and
purchases, maintenance, notes, MakerWorld list and model page, settings, setup
wizard, and the Now page at phone width).
