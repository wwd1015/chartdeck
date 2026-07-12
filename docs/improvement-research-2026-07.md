# Toolkit improvement research — July 2026

Competitive research on the AI-presentation-skill ecosystem (prompted by the
viral Xiaohongshu "做PPT十大Skill榜" rankings), plus a hands-on audit of
chartdeck v0.1, distilled into a prioritized improvement plan.

Method: three parallel research passes over the ranked projects (HTML-slide
skills, native-PPTX skills, reveal.js skills + ecosystem trends), verified
against GitHub repos/SKILL.md files/issue trackers on 2026-07-12, plus a
full build-validate-snapshot-export run of chartdeck's own sample deck in a
clean Linux container. Facts below are verified unless marked *(inference)*.

---

## 1. The landscape

The market has settled into three camps, and users state the trade-off
plainly: **HTML decks are beautiful but not editable; native PPTX is editable
but visually constrained; image-per-slide is beautiful but frozen and costs
per image.**

### Who's who (stars as of 2026-07-12)

| Project | Stars | Camp | Route |
|---|---|---|---|
| anthropics/skills (pptx) | 160k (repo) | pptx | PptxGenJS create + raw-OOXML edit of existing files |
| ui-ux-pro-max | 104k | (design DB) | BM25-searchable CSV knowledge base, not a generator |
| ppt-master (hugohe3) | 38.4k | pptx | agent writes 1 SVG/slide → mechanical SVG→DrawingML translation |
| frontend-slides (zarazhangrui) | 25.1k | HTML | free-form single-file HTML, 12 presets + 34 templates, density modes |
| huashu-design (alchaincyf) | 21.3k | HTML | free-form HTML, 40-style library, html2pptx DOM translation, MP4 export |
| guizang-ppt-skill (op7418) | 21.0k | HTML | locked template skeletons (22 Swiss layouts), regex lint validator |
| MiniMax-AI/skills (pptx-generator) | 13.0k | pptx | PptxGenJS, one JS module per slide, 5 fixed page types |
| visual-explainer (nicobailon) | 9.2k | HTML | per-content-type rendering (Mermaid/Chart.js/CSS grid) |
| html-ppt-skill / "html-ppt-studio" (lewislulu) | 7.1k | HTML | 36 themes / 31 layouts / 15 deck templates; real presenter mode |
| codex-ppt (ningzimu) | 3.4k | image | one AI image per slide → assembled into pptx |
| CyberPPT | 1.1k | pptx | consulting decks; evidence ledger + 16-gate validator |
| ppt-agent-skills (sunbigfly) | 850 | HTML→pptx | multi-agent state machine, screenshot + LLM pixel audit |
| revealjs-presenter (jwynia/agent-skills) | 117 (repo) | HTML | prompt-only reveal.js authoring, per-theme word budgets |
| make-revealjs (pamelafox/presentation-skills) | 92 | HTML | reveal.js from template; part of a 14-skill speaker workflow |

Notable: ryanbbrown/revealjs-skill (369★) is the most-starred standalone
reveal.js skill — Playwright overflow detection, DeckTape PDF, click-to-edit
browser editor.

### What the market is telling us (verified pain points)

1. **Charts are the ecosystem's open wound.** huashu-design's top user issue
   (#21): models invent chart data ("画的完全错误"); codex-ppt charts are
   painted pixels; the official Anthropic skill has no chart pipeline;
   ppt-master's native charts are opt-in and "render differently across
   Office apps". Nobody passes user data through verbatim to data-bound
   marks in every output format. **This is chartdeck's core thesis, and it
   is validated.**
2. **Overflow is the #1 engineering battle** and the state of the art is
   expensive post-hoc render-and-inspect (Playwright, LibreOffice→PDF→PNG,
   subagent visual QA — which breaks outside Claude Code, anthropics/skills
   #624). Deterministic pre-render budgets are genuinely differentiated.
   Where budget approaches fail in practice: letter-spacing, serif glyph
   width, CJK width/locale (ppt-master #199, #192).
3. **Export is broken everywhere else.** Gamma pptx exports take users
   15–45 min of fixing; Slidev's pptx is images-only; guizang (#33) and
   lewislulu ecosystems rely on screenshot-pptx. One spec → co-equal
   presentable HTML + genuinely editable pptx + PDF **has no incumbent** —
   the seat chartdeck targets is open. *(inference from verified complaints)*
4. **"Change one word → regenerate" is the loudest HTML-camp complaint.**
   The emerging pattern is click-to-edit in the browser (ryanbbrown,
   NextPPT, frontend-slides' `E` edit mode).
5. **Presenting features matter for rankings.** lewislulu is ranked "the
   only one with a real presenter mode" (BroadcastChannel second window:
   current/next/script/timer). reveal.js skills get speaker view, fragments,
   overview for free — it's why "tech talk" rankings default to them.
6. **Distribution is a failure mode.** `npx skills add` dropped
   subdirectories/symlinks and silently broke guizang (#41), frontend-slides
   (multiple issues), visual-explainer for weeks. Skills also spread by
   being vendored into collections (MIT helps) and via awesome-lists and
   CN-platform rankings.
7. **Anti-slop is now a marketed feature** ("no purple gradients, no
   Inter"), as is corporate-template enforcement (MS Copilot GA'd agentic
   PPT with "respects your company's templates", April 2026).

### Ideas worth stealing, by source

- **ppt-master**: fail-closed contracts (closed whitelist of native-object
  fields; unsupported topologies fall back to shapes); SHA256 staleness
  markers on imported assets; spec-lock file re-read before every page for
  20+ page consistency; three separate OOXML workflows for editing existing
  decks (template-fill / beautify / enhance).
- **anthropics/skills pptx**: editing.md's OOXML hygiene (restructure slides
  before editing; relationship-ID discipline; group-level deletion);
  "assume there are problems — your job is to find them" QA framing
  (chartdeck already adopted this).
- **CyberPPT**: evidence ledger — every number on a slide traceable to
  source material; slide manifest as delivery contract; named blocking
  gates.
- **sunbigfly/ppt-agent-skills**: screenshot + LLM pixel audit closed loop
  with *structural* fixes (not padding nudges); stateless resume by
  scanning disk artifacts (long-deck viability).
- **huashu-design**: Brand Asset Protocol — ask → fetch brand pages →
  download SVGs → frequency-rank hex colors → write brand-spec; author
  claims 5× lower output variance. Seconds-based style randomization to
  break LLM minimalism bias.
- **frontend-slides**: 3 real rendered style previews (safe / bold /
  wildcard) auto-opened for the user; named density modes (speaker-led vs
  reading-first); lesson from issue #1 — budgets must be re-checked after
  every edit.
- **guizang-ppt-skill**: zero-dependency regex lint over the *generated
  output* (layout whitelist, banned patterns, image-slot enforcement) —
  complements chartdeck's input-side validation.
- **codex-ppt**: staged confirmation (outline → style → one sample slide →
  batch) to avoid wasted full-deck generation.
- **ui-ux-pro-max**: stdlib BM25 over local CSVs as a design-knowledge
  base with per-industry anti-pattern rules.

---

## 2. Hands-on audit of chartdeck v0.1 (bugs found)

Reproduced in a clean Linux container (the exact environment cloud/CI
Claude Code sessions run in):

1. **P0 — `snapshot.py` fails silently.** Chromium as root refuses to run
   without `--no-sandbox`; snapshot.py swallows stderr
   (`capture_output=True`, result never checked), produces zero PNGs, and
   **exits 0**. The skill's mandatory visual-QA gate (SKILL.md step 6)
   silently becomes a no-op — the agent believes QA passed. Fix: exit
   nonzero + print browser stderr when no screenshots were produced.
2. **P0 — no `--no-sandbox` handling.** Both snapshot.py and export_pdf.py
   fail as root. Fix: append `--no-sandbox` when `os.geteuid() == 0` (or
   retry once with it on failure). This unblocks containers, CI, and
   Claude Code cloud sessions — chartdeck's most important execution
   environment.
3. **P1 — broken fallback chain in `export_pdf.py`.** If a browser is
   *found* but *fails*, it exits instead of trying soffice (`--pptx` was
   provided and soffice existed). The fallback only triggers when no
   browser exists at all.
4. **P2 — `timeline` layout leaves the bottom ~45% of the slide empty**
   (content hugs the title; no vertical centering).
5. **P2 — top-right nav hints render partly outside the slide** at
   1280×720 capture, and snapshot letterboxes the slide inside black
   bezels (window ≠ slide aspect), wasting contact-sheet pixels.

Also verified working: validate → build_html → build_pptx (zip-valid) →
PDF via Chromium (14 slides = 14 pages). LibreOffice in this container was
itself broken (couldn't convert even a .txt), so the soffice path went
untested — worth a CI matrix entry.

---

## 3. Prioritized improvement plan

### P0 — fix now (bugs; small diffs)

| # | Item | Why |
|---|---|---|
| 1 | `--no-sandbox` auto-handling as root + surface browser stderr + nonzero exit when snapshot/export produce nothing | The QA loop silently no-ops in the exact environment agents run in |
| 2 | export_pdf: fall through to soffice when browser fails, not only when absent | Fallback chain currently decorative |
| 3 | snapshot: size window to the slide (no letterbox), print a "0 shots" error | Contact sheet quality; silent-failure kill |

### P1 — highest leverage per effort (this quarter)

1. **Presenter mode in the HTML output.** Second window via
   BroadcastChannel: current slide, next-slide preview, notes, timer.
   `notes` already exist per slide; lewislulu's ranking ("唯一带真演讲者模式")
   proves this single feature drives placement. Zero-dependency JS fits the
   single-file constraint.
2. **Edit loop that writes back to the spec.** In the HTML deck: click text
   → edit → export the *updated deck.json* (download or clipboard). Kills
   the "change one word → regenerate" complaint in a way nobody else can,
   because deck.json is the single source for all three outputs. Re-run
   validate on the edited spec (frontend-slides #1: post-edit overflow is
   the classic regression).
3. **Data provenance (evidence ledger, CyberPPT-style).** Optional
   `"data_source"` per chart / per value list; validate.py gains a
   `--provenance` mode that fails when chart data can't be traced to the
   declared source. Directly weaponizes huashu #21 (fabricated chart data)
   in chartdeck's favor. Cheap: it's all in the JSON already.
4. **Harden the budget engine where budgets actually fail** (ppt-master
   #199/#192): per-script width tables (latin/CJK/mixed) instead of the
   flat 2× CJK weight; account for bold/serif width; a CJK regression
   test deck in `examples/`. Also re-validate rendered output: a
   guizang-style structural lint over the built HTML (banned patterns,
   region overflow via simple text-metric estimation) as a second gate.
5. **Style preview step made concrete** (SKILL.md already hints at it):
   a `preview_themes.py` that builds N one-slide cover decks and a combined
   contact sheet — one command instead of ad-hoc loops; matches
   frontend-slides' proven 3-preview UX and codex-ppt's staged
   confirmation.

### P2 — strategic (next)

6. **Brand Asset Protocol for template-less brand matching**
   (huashu-design): when the user has no .pptx but has a brand, document a
   fetch-logo/frequency-rank-hex → theme.json workflow in themes.md.
   Complements extract_theme.py.
7. **Edit-existing-pptx mode.** The official skill owns this; chartdeck's
   angle *(inference)*: "import a legacy deck → deck.json" (reverse
   direction), reusing extract_theme + a text/shape extractor, so old decks
   enter the spec-driven world. Start read-only (import), not in-place
   OOXML editing.
8. **Markdown authoring layer.** No JSON deck-spec standard exists; Marp/
   Slidev prove markdown ergonomics win authoring. A thin
   `md_to_deck.py` (front-matter + fenced chart blocks → deck.json) keeps
   JSON as the canonical IR while lowering the writing barrier.
9. **Long-deck consistency + resume** (sunbigfly): builders are already
   deterministic, but document a spec-lock pattern for agents (re-read
   theme + layouts before each editing session) and make snapshot/QA
   resumable per-slide for 40+ page decks.
10. **Exotic charts without matplotlib**: scatter + waterfall + slope are
    achievable in the existing SVG/DrawingML engine and cover most of the
    "when 5 types aren't enough" escape hatches currently punted to
    matplotlib images.

### Positioning & distribution (do alongside P1)

- **README comparison table** framing the three camps and chartdeck's seat
  ("one spec → presentable HTML **and** editable pptx **and** PDF") — this
  is literally how ppt-master (38.4k★) positions itself. Name the pains:
  Gamma's 45-minute export fixes, huashu's invented chart data,
  screenshot-pptx.
- **README_CN.md.** The discovery layer that made these skills viral is
  Xiaohongshu/Zhihu/53AI — Chinese-language docs are table stakes there.
  SKILL.md already triggers on "做PPT".
- **Publish to skills.sh** (`npx skills add wwd1015/chartdeck`) + Claude
  Code plugin marketplace manifest + PRs to the awesome-claude-skills
  lists. **Test the installed artifact** — flat, symlink-free layout is
  already right; add a smoke test that runs from an installed copy, since
  `npx skills add` dropping `references/`/`scripts/` broke three top-10
  competitors for weeks.
- MIT license (already) enables the vendoring that spread the reveal.js
  skills. Keep it.

### Explicitly not worth doing

- **Image-per-slide mode** — costs per image, frozen output, data
  hallucination in charts; the camp exists because models draw pretty
  pixels, and chartdeck's whole bet is the opposite.
- **Free-form HTML generation** — abandons the budget/validation moat to
  compete with five 20k★ incumbents on aesthetics.
- **SVG→DrawingML general converter** — ppt-master owns it (38.4k★, a
  dedicated toolchain incl. tspan flattening); chartdeck doesn't need
  arbitrary vector art, it needs data-bound charts, which it already has.
- **reveal.js dependency** — CDN reliance breaks the offline/no-network
  enterprise promise; implement the 3 missing features (presenter view,
  overview exists, fragments maybe) in the existing runtime instead.

---

## 4. Sources

Competitor repos: [hugohe3/ppt-master](https://github.com/hugohe3/ppt-master) ·
[anthropics/skills](https://github.com/anthropics/skills) ·
[zarazhangrui/frontend-slides](https://github.com/zarazhangrui/frontend-slides) ·
[alchaincyf/huashu-design](https://github.com/alchaincyf/huashu-design) ·
[op7418/guizang-ppt-skill](https://github.com/op7418/guizang-ppt-skill) ·
[lewislulu/html-ppt-skill](https://github.com/lewislulu/html-ppt-skill) ·
[MiniMax-AI/skills](https://github.com/MiniMax-AI/skills) ·
[nicobailon/visual-explainer](https://github.com/nicobailon/visual-explainer) ·
[ningzimu/codex-ppt-skill](https://github.com/ningzimu/codex-ppt-skill) ·
[crazyykhllc-bit/CyberPPT](https://github.com/crazyykhllc-bit/CyberPPT) ·
[sunbigfly/ppt-agent-skills](https://github.com/sunbigfly/ppt-agent-skills) ·
[nextlevelbuilder/ui-ux-pro-max-skill](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill) ·
[jwynia/agent-skills](https://github.com/jwynia/agent-skills) ·
[pamelafox/presentation-skills](https://github.com/pamelafox/presentation-skills) ·
[ryanbbrown/revealjs-skill](https://github.com/ryanbbrown/revealjs-skill) ·
[presenton/presenton](https://github.com/presenton/presenton)

Key issues cited: huashu-design #21 (fabricated chart data) · guizang #33
(pptx export request), #41 (installer drops subdirs) · frontend-slides #1
(post-edit overflow) · ppt-master #199 (glyph-width overflow), #192 (CJK
locale) · anthropics/skills #624 (QA loop breaks outside Claude Code), #531
(pptxgenjs migration) · slidev discussion #2417 (images-only pptx) ·
lewislulu #9/#14 (presenter mode) · Gamma export analyses
([slidegmm](https://www.slidegmm.ai/en/blog/gamma-export-powerpoint-quality-guide)) ·
[skills.sh launch](https://vercel.com/changelog/introducing-skills-the-open-agent-skills-ecosystem).

Caveats: star counts move fast; Xiaohongshu post itself not directly
retrievable (skills identified by exact name/description match); several CN
platforms (Zhihu, 53AI, juejin) blocked direct fetch — those claims are
search-snippet-sourced.
