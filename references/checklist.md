# Pre-delivery checklist + experience ledger

Audit the deck against this before delivering. Format: symptom → root cause →
fix → self-check. P0 = never ship; P1 = fix unless user waived; P2 = polish.

**This file compounds.** When a real failure slips past the validator or the
QA loop, append it here (and, if machine-checkable, add a rule to
`scripts/validate.py`).

---

## P0 — never ship

### Text overflows its region / collides with the footer
- **Root cause**: budget violated (or a new layout bug).
- **Fix**: cut words or split the slide. If content was within budget, it's a
  skill bug — fix the layout geometry in BOTH `build_html.py` and
  `build_pptx.py`, then append the case here.
- **Check**: `python3 scripts/validate.py deck.json` exits 0, AND the
  contact-sheet review found no clipping.

### Placeholder content left in the deck
- Missing images render as `[image: path]` boxes by design — visible on the
  contact sheet.
- **Check**: `grep -iE "lorem|xxxx|TBD|TODO|\[image:" out/index.html` → empty
  (the `[image:` grep also catches pptx, both builders share deck.json).

### Chart data mismatch
- **Symptom**: series values shifted vs categories; wrong bar highlighted.
- **Root cause**: hand-transposed data.
- **Check**: validator catches length mismatches; eyeball each chart's numbers
  against the source material once, on the contact sheet.

### pptx won't open / repair dialog
- **Root cause**: builder bug (rels/content-types/XML escaping).
- **Check**: `python3 -c "import zipfile;zipfile.ZipFile('out/deck.pptx').testzip()"`,
  open the file (or `qlmanage -t`/`soffice --convert-to pdf`). If PowerPoint
  offers to "repair", treat as P0 skill bug: reproduce with a 1-slide deck,
  find the offending layout, fix, append here.

## P1 — fix unless waived

### Ghost-deck test fails
- Titles read in sequence don't tell the story (topic labels, not assertions).
- **Check**: validator prints the title list; read it aloud.

### Text-wall deck
- <40% visual slides on a data topic; 3+ bullets slides.
- **Check**: validator WARNs; renegotiate the outline, don't just reshuffle.

### One accent rule broken
- Multiple highlight colors competing (e.g. two `highlight`ed charts plus
  accent2 sneaking into text).
- **Check**: accent2 appears only inside multi-series charts, never as text
  color or a second highlight.

### Source lines missing on data slides
- **Check**: every `chart`/`charts-duo`/`chart-text`/`table` slide built from
  real data has `"source"`.

### CJK deck with latin-tuned sizes
- CJK glyphs are ~2x wide; budgets already weight them, but check headline
  wrapping on the contact sheet — Chinese titles >12 chars may wrap badly.
- **Fix**: shorten the title (中文标题宜 ≤12 字), keep assertions punchy.

## P2 — polish

- Footer text present and correct (`meta.footer` or theme.footer.text).
- Numbers rounded to ≤3 significant figures; units on every KPI value.
- `notes` written for presenter-facing decks (N key in HTML).
- Deck ends on `closing` takeaways, not a bare "Thank you".
- File names: `<topic>-<audience>-<yyyymmdd>` for the out/ folder.

---

## Experience ledger (append below)

### 2026-07-05 · takeaway and source collided on chart slides
- **Symptom**: "Source: …" overprinted the takeaway text on `chart` slides.
- **Root cause**: both were absolutely positioned into the same bottom band.
- **Fix**: shared takeaway band — takeaway left, source right (both builders).
- **Check**: chart slide with BOTH takeaway and source on the contact sheet.

### 2026-07-12 · visual QA silently no-oped when running as root
- **Symptom**: `snapshot.py` exited 0 with zero PNGs in containers/CI —
  the mandatory QA gate passed without ever looking at a slide.
- **Root cause**: Chromium refuses to run sandboxed as root; snapshot.py
  swallowed stderr and never checked results. `export_pdf.py` had the same
  sandbox failure and also gave up instead of falling back to LibreOffice.
- **Fix**: browser runs retry once with `--no-sandbox` on failure (covers
  root AND non-root containers with user namespaces blocked; sticky for the
  rest of the process). snapshot exits 1 with browser stderr when ANY
  requested slide fails to capture, and removes stale slide PNGs + contact
  sheet first. export_pdf falls through browser → soffice → manual
  instructions (timeouts included), writes success to a temp file and moves
  it into place — stale output can't pass the success check and a failed
  run keeps the previous artifact.
- **Check**: `snapshot.py` on a good deck as root produces N PNGs; with a
  broken browser it exits nonzero and prints stderr — a partial or empty
  capture never exits 0.

### 2026-07-05 · macOS QuickLook renders Consolas as serif
- **Symptom**: pptx thumbnails show mono text as serif on macOS.
- **Root cause**: QuickLook doesn't resolve Consolas; PowerPoint (which ships
  it) renders fine. Not a bug — remember when judging thumbnails.
- **Check**: judge fonts in PowerPoint or the HTML/PDF, not QuickLook.
