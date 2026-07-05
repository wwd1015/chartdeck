# Themes

theme.json is the single design source of truth consumed by every renderer —
fonts, colors, footer. Change the theme, rebuild, and all three formats
restyle together while content stays put.

## Presets (pick one — do not invent color sets)

| preset | canvas | heading | accent | reaches for |
|---|---|---|---|---|
| `boardroom` | white | Helvetica Neue bold | confident blue #1F6FEB | exec reviews, consulting, default |
| `editorial` | warm paper | Georgia serif | burnt amber #B45309 | stories, culture, human topics |
| `swiss` | white | Helvetica light | Klein blue #002FA7 | design, engineering, manifestos |
| `terminal` | dark #0D1117 | Consolas | github blue #58A6FF | infra, dev tooling, night-stage demos |
| `dune` | sand #F5EFE6 | Georgia | rust #C2410C | creative, gallery, brand work |

Use a preset by name: `--theme boardroom`. All presets use fonts preinstalled
on Windows + macOS — no webfonts, no CDN, safe for offline machines.

Anti-slop guardrails baked in (keep them when customizing): never #6366F1
indigo-on-purple-gradient, no rounded-corner cards with left accent borders,
no drop shadows, one accent per deck.

## Custom theme.json

```json
{
  "name": "acme",
  "fonts": {
    "heading": "Georgia", "body": "Verdana", "mono": "Consolas",
    "heading_stack": "Georgia, 'Times New Roman', serif",
    "body_stack": "Verdana, Geneva, sans-serif",
    "mono_stack": "Consolas, Menlo, monospace",
    "heading_weight": 600
  },
  "colors": {
    "ink": "#1A2733", "paper": "#FFFFFF", "paper_tint": "#F2F4F6",
    "accent": "#0E7C5B", "accent2": "#B45309",
    "muted": "#7A8794", "grid": "#DFE4E9"
  },
  "footer": {"text": "Acme Corp — Confidential", "show_number": true}
}
```

- `ink`/`paper` = text/background (swap luminance for a dark theme).
- `paper_tint` = card fill, slightly off paper. `muted` ≈ 45% ink/paper blend,
  `grid` ≈ 85% blend (hairlines, axis lines).
- `fonts.heading/body` are the literal pptx typeface names; `*_stack` are the
  HTML fallbacks. Keep them describing the same face.
- Missing keys inherit from the `boardroom` preset (or the preset named in
  `"name"`).

## Mimicking a corporate template

```bash
python3 scripts/extract_theme.py corp.pptx -o theme.json
```

Reads the template package directly (theme1.xml color + font schemes, slide
master footer placeholders, slide size) and writes a matching theme.json. Then:

- **Read the printed report.** Templates often keep the real brand color in
  accent3-6 or hardcoded on shapes; the report prints the full scheme so you
  can swap `colors.accent` if accent1 looks generic (Office-default blue
  #4472C4 is a strong hint the scheme is untouched — check the report's full
  scheme and any slide screenshots you have).
- Footer text found in the master lands in `footer.text` — override if stale.
- Fonts: the pptx builder keeps `+mj-lt/+mn-lt` references, so in **template
  mode** (`build_pptx.py --template corp.pptx`) PowerPoint resolves the
  template's own fonts natively; HTML/PDF use the extracted stacks. Fonts not
  installed on the viewing machine fall back per the stack — check
  `heading_stack` lists a sane relative.
- Template mode also inherits slide size (4:3 templates → 4:3 deck) and keeps
  the template's masters/layouts inside the file, so brand headers/footers
  and any theme edits made later in PowerPoint stay coherent.
