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

### Standard (Claude Code personal skill)

```bash
git clone https://github.com/wwd1015/chartdeck ~/.claude/skills/chartdeck
```

That's it — skills in `~/.claude/skills/` are auto-discovered as a flat
top-level folder (no plugin machinery needed). Start a new Claude Code session
and ask for a presentation; the skill triggers automatically, or invoke it
explicitly with `/chartdeck`.

### Locked-down / enterprise machine (no git, no network)

1. Get the `chartdeck/` folder onto the machine by any approved channel —
   internal artifact store, file share, USB, `scp`. Nothing to build.
2. Place it at `~/.claude/skills/chartdeck` (Windows:
   `%USERPROFILE%\.claude\skills\chartdeck`).
3. Verify: `python3 ~/.claude/skills/chartdeck/scripts/validate.py --help`

Requirements: **Python 3.8+ only** (every script is stdlib-only — no pip).
Optional extras, each auto-detected and skippable:

| Optional tool | Enables | Without it |
|---|---|---|
| Chrome / Edge / Chromium / Brave | PDF export, QA screenshots | print HTML to PDF manually (page size is preset) |
| LibreOffice (`soffice`) | alternate pptx→PDF path | — |
| Pillow | QA contact sheet | per-slide PNGs still produced |
| matplotlib | exotic chart types as images | 5 built-in chart types |

## Instructions

### A. Let Claude drive (recommended)

Ask in Claude Code, e.g.:

> make me a 15-minute deck on Q2 results from this spreadsheet, matching
> our corporate template.pptx — I need pptx and pdf

Claude will clarify audience/duration/format, propose an outline with
assertion titles for sign-off, write `deck.json`, validate it against the
layout budgets, build all requested formats, visually QA them, and deliver an
`out/` folder plus the JSON sources.

### B. Manual, step by step

**1. Write `deck.json`** — content as data. Minimal example:

```json
{
  "meta": {"title": "Q2 Results", "footer": "Acme — Confidential",
           "author": "Alan", "date": "July 2026"},
  "slides": [
    {"layout": "cover", "title": "Q2 Results", "subtitle": "Revenue, margin, outlook"},
    {"layout": "chart", "kicker": "REVENUE",
     "title": "Revenue grew 40% quarter over quarter",
     "chart": {"type": "column", "categories": ["Q3", "Q4", "Q1", "Q2"],
               "series": [{"name": "Revenue", "values": [42, 58, 71, 96]}],
               "unit": "M"},
     "takeaway": "Growth accelerated after the March launch",
     "source": "Finance close, 2026-07"},
    {"layout": "closing", "takeaways": ["Growth is compounding",
     "Margin held through the ramp", "Double down on the launch playbook"]}
  ]
}
```

All 14 layouts (cover, section, kpis, chart, chart-text, charts-duo, compare,
timeline, cards, quote, image, table, bullets, closing) and their content
budgets are specified in [`references/layouts.md`](references/layouts.md);
chart specs in [`references/charts.md`](references/charts.md).

**2. Pick a look.**

- Preset: pass `--theme boardroom` (or `editorial` / `swiss` / `terminal` /
  `dune`) straight to the builders — no file needed.
- Match a corporate template:
  `python3 scripts/extract_theme.py corp.pptx -o theme.json`
  then review the printed report (brand color sometimes lives in accent3-6 —
  edit `theme.json` if so). Details: [`references/themes.md`](references/themes.md).

**3. Validate, build, QA, export:**

```bash
S=~/.claude/skills/chartdeck/scripts
python3 $S/validate.py deck.json                      # gate: budgets, chart limits, rhythm
python3 $S/build_html.py deck.json --theme theme.json -o out/index.html
python3 $S/snapshot.py out/index.html --outdir out/qa # per-slide PNGs + contact sheet — look at it
python3 $S/build_pptx.py deck.json --theme theme.json -o out/deck.pptx
#   …or, to inherit a template's masters/fonts/slide size:
python3 $S/build_pptx.py deck.json --theme theme.json --template corp.pptx -o out/deck.pptx
python3 $S/export_pdf.py out/index.html -o out/deck.pdf --pptx out/deck.pptx
```

**4. Iterate.** Edit `deck.json` (content) or `theme.json` (look) and re-run
step 3 — never hand-edit the outputs. Restyling a finished deck is a one-flag
rebuild.

**Viewing the HTML deck**: ← → / space / wheel / swipe to navigate · ESC for
the slide index · N for speaker notes (`"notes"` field per slide) · deep-link
with `?slide=7` · print from the browser for an ad-hoc PDF (page size preset).

### Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `validate.py` ERROR about chars/items | Content over the layout budget — split the slide or cut words (see layouts.md); don't shrink fonts |
| PDF export exits 2 | No renderer found, or every renderer failed (the printed report names which and why) — set `CHARTDECK_BROWSER=/path/to/chrome`, or open the HTML and print |
| pptx fonts look wrong in QuickLook thumbnails | macOS QuickLook lacks Office fonts (e.g. Consolas); judge in PowerPoint or the HTML |
| Template's brand color didn't come through | Template keeps it in accent3-6 or hardcoded — extractor prints the full scheme; edit `colors.accent` in theme.json |
| Image slide shows `[image: path]` box | `src` path is relative to deck.json and the file is missing |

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
