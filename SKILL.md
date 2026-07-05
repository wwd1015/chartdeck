---
name: chartdeck
description: >
  Chart-first presentation builder producing pptx + single-file HTML + PDF from
  one deck spec. Can mimic an existing .pptx template (fonts, colors, footer)
  across all three formats. Use when the user wants to create a presentation,
  deck, slides, pptx, ppt, keynote-style talk, business/data report deck, or
  says "make me slides" / "turn this into a presentation" / "做PPT" — especially
  when the content is data-heavy or must match a corporate template.
---

# Chartdeck

One deck spec (`deck.json`) + one theme (`theme.json`) → three synchronized
outputs: **native editable .pptx**, **single-file .html** (offline, no CDN),
**.pdf** (pixel-identical to the HTML). Charts are first-class citizens:
declared as data, rendered as native shapes in pptx and inline SVG in HTML/PDF
from the same spec.

## Quick reference

| Task | Do this |
|---|---|
| New deck, no brand template | Workflow below, theme = preset (`boardroom` default) |
| Deck matching a corporate .pptx | `scripts/extract_theme.py template.pptx` → theme.json, and pass `--template template.pptx` to build_pptx |
| Only HTML or only pptx needed | Same workflow, skip the other builders |
| Iterate on an existing chartdeck | Edit `deck.json`, re-run validate + builders (never hand-edit outputs) |
| Layout schemas + budgets | `references/layouts.md` (read before writing deck.json) |
| Chart types + taste rules | `references/charts.md` |
| Theme presets / custom themes | `references/themes.md` |
| Pre-delivery audit | `references/checklist.md` |

All scripts are Python 3.8+ **stdlib only** — no pip, no npm, no network.
PDF/screenshots need any Chromium browser (Chrome/Edge/Chromium/Brave,
auto-detected; override with `CHARTDECK_BROWSER=/path/to/browser`).

## Workflow

### Step 1 · Clarify (before anything else)

If the user gave complete source material and constraints, skip ahead. If not,
ask (batched, 1 round):

1. **Audience + occasion?** (exec review / conference / team share / client)
2. **Duration?** → slide count: 15 min ≈ 10, 30 min ≈ 16, 45 min ≈ 22
3. **Formats needed?** default: all three (pptx + html + pdf)
4. **Template to match?** any .pptx whose look must be mimicked
5. **Source material?** docs, data, links — data is gold: chartdeck is chart-first
6. **Hard constraints?** (must-include numbers, confidentiality footer, language)

### Step 2 · Outline with a visual plan

Write the outline as a table and get user sign-off before writing deck.json:

```
# | layout     | title (assertion!)                        | visual plan
1 | cover      | <deck title>                              | —
2 | kpis       | Four numbers tell the story               | 4 stat cards
3 | chart      | Agent-written code exceeds half of merges | line, 2 series
...
```

Rules for this table:
- **Assertion titles.** Every content slide's title states the takeaway as a
  sentence ("Cost collapsed while quality held"), never a topic label
  ("Cost analysis"). The **ghost-deck test**: reading titles 1→N alone must
  tell the whole story.
- **Chart-first.** Any point supported by ≥3 numbers becomes a `chart` /
  `charts-duo` / `kpis` slide, not bullets. Target ≥40% visual slides.
- **Narrative arc**: hook (1) → context (1-2) → core (3-6, vary layouts) →
  shift (1) → takeaways (1). Insert a `section` or `quote` page every 4-5
  slides as a breathing break.
- **≤2 `bullets` slides per deck**, never adjacent.

### Step 3 · Theme

- **Template given**: `python3 scripts/extract_theme.py corp.pptx -o theme.json`
  — then READ the printed report. The extractor takes accent1/accent2 from the
  theme scheme; if the template's real brand color lives in accent3-6 (it
  prints the full scheme), edit theme.json. Never guess brand colors.
- **No template**: pick a preset by content mood (see `references/themes.md`):
  `boardroom` (default, exec/consulting) · `editorial` (human/story) ·
  `swiss` (design/engineering) · `terminal` (dark, infra/dev) · `dune` (creative).
  If the user cares about looks, offer to render 2-3 candidate covers
  (build a 1-slide deck per preset) and let them pick — show, don't tell.

### Step 4 · Write deck.json

Read `references/layouts.md` for the 14 layout schemas and their budgets, and
`references/charts.md` before writing any chart spec. Put the talk track in
each slide's `"notes"` field. Budgets are physical constraints, not
suggestions — when content exceeds a budget, **split the slide or cut words;
never plan to shrink fonts.**

### Step 5 · Gate

```bash
python3 scripts/validate.py deck.json
```
Fix every ERROR (rebuild-blocking). Read the WARNs and the printed ghost-deck
title list; fix what's real. Re-run until clean.

### Step 6 · Build + visual QA (mandatory, adversarial)

```bash
python3 scripts/build_html.py deck.json --theme theme.json -o out/index.html
python3 scripts/snapshot.py out/index.html --outdir out/qa
```
Read `out/qa/contact-sheet.png` (or individual slide PNGs) **assuming there are
problems — your job is to find them**: text touching edges/footer, orphan
words, cramped charts, uneven spacing, unreadable contrast, leftover
placeholder text, two slides looking identical in a row. Fix deck.json (or
report a skill bug per `references/checklist.md`), rebuild, re-verify. Do not
declare success without at least one fix-and-verify cycle unless the sheet is
genuinely clean.

### Step 7 · pptx + pdf

```bash
python3 scripts/build_pptx.py deck.json --theme theme.json -o out/deck.pptx
# with a corporate template:
python3 scripts/build_pptx.py deck.json --theme theme.json --template corp.pptx -o out/deck.pptx
python3 scripts/export_pdf.py out/index.html -o out/deck.pdf --pptx out/deck.pptx
```
Verify the pptx opens (macOS: `qlmanage -t -s 1200 -o out out/deck.pptx` gives
a slide-1 thumbnail; `soffice` renders all pages if installed; otherwise open
in PowerPoint). Template mode inherits the template's slide size — 4:3
templates produce 4:3 decks automatically.

### Step 8 · Deliver

Ship the whole `out/` folder **plus `deck.json` + `theme.json`** (they are the
source; edits = change JSON, re-run builders). Tell the user:
- HTML keys: ← → navigate · ESC index · N speaker notes · print = PDF
- pptx is native: every text box and chart bar is editable in PowerPoint
- To restyle later: swap theme.json, rebuild — content untouched

## Hard rules (taste — violating any reads as AI slop)

1. One accent color per deck. Highlight = accent; everything else ink/muted.
2. Assertion titles; no topic-label titles on content slides.
3. Direct labels on charts, no legends for single series, no gridline forests,
   no 3D, no shadows, no rounded bars.
4. Data slides carry a `source`.
5. No emoji as icons. No decorative clip art.
6. Budgets are law. Split slides, don't shrink type.
7. Footer + page number on every slide (theme handles it — don't fight it).
8. Respect the deck's language: CJK budgets count ~2x (validator handles it).

## Files

```
chartdeck/
├── SKILL.md                ← this file
├── README.md               ← install (incl. enterprise) + CLI docs
├── assets/base.pptx        ← seed package for scratch-mode pptx
├── references/
│   ├── layouts.md          ← 14 layout schemas + capacity budgets
│   ├── charts.md           ← chart spec + chart-choice + taste rules
│   ├── themes.md           ← presets, custom themes, template extraction
│   └── checklist.md        ← P0/P1/P2 battle scars + experience ledger
└── scripts/                (all stdlib-only)
    ├── validate.py         ← machine gate for deck.json
    ├── build_html.py       ← deck.json → single-file HTML
    ├── build_pptx.py       ← deck.json → native pptx (scratch or template mode)
    ├── export_pdf.py       ← HTML → PDF via local browser (or soffice)
    ├── snapshot.py         ← per-slide PNGs + contact sheet for QA
    ├── extract_theme.py    ← corporate .pptx → theme.json
    ├── charts.py           ← shared chart engine (SVG + DrawingML backends)
    └── theme.py            ← shared theme presets/loader
```
