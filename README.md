# chartdeck

Chart-first presentation skill for Claude Code. One deck spec → three
synchronized outputs:

- **deck.pptx** — native PowerPoint, every text box and chart bar editable
- **index.html** — single self-contained file: keyboard/touch deck, speaker
  notes, slide index; no CDN, no webfonts, works offline
- **deck.pdf** — pixel-identical print of the HTML (1 slide = 1 page, 16:9)

Point it at a corporate .pptx template and all three formats mimic its fonts,
colors, slide size, and footer.

## Why another ppt skill

- **Charts as data, not drawings.** A chart is 6 lines of JSON; the engine
  renders it as inline SVG (HTML/PDF) and native shapes (pptx) with direct
  labels, one accent, no chartjunk.
- **Budgets, not hope.** Every layout has machine-checked content budgets
  (`scripts/validate.py`) so slides can't overflow; the fix is always "split
  or cut", decided before rendering.
- **Enterprise-proof.** All scripts are Python 3.8+ **stdlib only**. No pip,
  no npm, no network, no fonts to install. PDF export uses whatever Chromium
  browser the machine already has (Chrome/Edge/Chromium/Brave — or
  LibreOffice as fallback).

## Install

```bash
# Claude Code (personal skills — flat folder, no plugin machinery):
git clone https://github.com/<you>/chartdeck ~/.claude/skills/chartdeck
```

Locked-down machine (no git/network): copy the `chartdeck/` folder into
`~/.claude/skills/` (Windows: `%USERPROFILE%\.claude\skills\`) by any means —
USB, internal artifact store, `scp`. The folder is self-contained; nothing
else to install. Verify with: `python3 ~/.claude/skills/chartdeck/scripts/validate.py --help`.

Requirements: Python 3.8+ (stdlib only). Optional: any Chromium-family browser
(PDF + QA screenshots), LibreOffice (alternate PDF path), Pillow (QA contact
sheet), matplotlib (exotic chart types as images).

## Usage (via Claude)

> make me a 15-minute deck on Q2 results from this spreadsheet, matching
> our corporate template.pptx — I need pptx and pdf

Claude clarifies, outlines with assertion titles, writes `deck.json`,
validates, builds, visually QAs, and delivers `out/` + the JSON sources.

## Manual CLI

```bash
S=~/.claude/skills/chartdeck/scripts
python3 $S/extract_theme.py corp.pptx -o theme.json   # optional: match a template
python3 $S/validate.py deck.json                      # gate: budgets, chart limits
python3 $S/build_html.py deck.json --theme theme.json -o out/index.html
python3 $S/build_pptx.py deck.json --theme theme.json --template corp.pptx -o out/deck.pptx
python3 $S/export_pdf.py out/index.html -o out/deck.pdf --pptx out/deck.pptx
python3 $S/snapshot.py out/index.html --outdir out/qa # per-slide PNG + contact sheet
```

`--theme` accepts a preset name (`boardroom` · `editorial` · `swiss` ·
`terminal` · `dune`) or a theme.json path. `CHARTDECK_BROWSER=/path/to/chrome`
overrides browser detection.

## Docs

- `SKILL.md` — the workflow Claude follows
- `references/layouts.md` — 14 layouts + capacity budgets
- `references/charts.md` — chart spec + selection + taste rules
- `references/themes.md` — presets, custom themes, template extraction
- `references/checklist.md` — pre-delivery audit + failure ledger

## Design lineage

Borrowed with gratitude: layout registries, seed templates and battle-scar
checklists (guizang-ppt-skill); raw-OOXML template fidelity and adversarial
visual QA (anthropics/skills pptx); per-field character budgets and
machine-readable gates (Mck-ppt-design-skill); content-density limits and
style-preview discovery (frontend-slides); assertion titles and the ghost-deck
test (academic pptx practice).
