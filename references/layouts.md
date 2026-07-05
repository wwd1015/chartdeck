# Layout registry + capacity budgets

14 registered layouts. Every slide in deck.json is an instance of one — no
freeform slides. Budgets below are enforced by `scripts/validate.py`; they are
sized so content physically fits at the design type scale. **Over budget →
split the slide or cut words. Never shrink type.**

Char budgets are weighted: CJK characters count 2x.

## deck.json envelope

```json
{
  "meta": {
    "title": "Deck title",
    "footer": "Confidential — Acme Corp",   // appears bottom-left of every slide
    "author": "Name", "date": "July 2026"
  },
  "slides": [ { "layout": "...", ..., "notes": "speaker notes (optional)" } ]
}
```

## 1. cover — opening slide (dark canvas)

```json
{"layout": "cover", "title": "The State of AI Coding Agents",
 "subtitle": "How agentic development went from autocomplete to teammates",
 "author": "Alan", "date": "July 2026"}
```
Budgets: title ≤60 · subtitle ≤110 · author ≤40 · date ≤24.

## 2. section — chapter divider (dark canvas)

```json
{"layout": "section", "n": "01", "title": "Adoption crossed the chasm",
 "blurb": "One-line preview of the chapter"}
```
Budgets: n ≤4 · title ≤55 · blurb ≤130. Use every 4-5 slides for rhythm.

## 3. kpis — stat cards row

```json
{"layout": "kpis", "kicker": "ADOPTION", "title": "Four numbers tell the story",
 "items": [{"value": "82%", "label": "of developers use agents weekly",
            "note": "Stack Overflow 2026"}],
 "takeaway": "One-sentence so-what"}
```
2-4 items. Budgets: value ≤8 · label ≤44 · note ≤44 · takeaway ≤120.
Use when the numbers ARE the story; use `chart` when the shape/trend is.

## 4. chart — full-width exhibit (the workhorse)

```json
{"layout": "chart", "kicker": "MARKET",
 "title": "Agent-written code now exceeds half of merges",
 "chart": { ...see charts.md... },
 "takeaway": "The crossover happened in Q4 2025", "source": "GitHub Octoverse 2026"}
```
Budgets: title ≤90 · takeaway ≤110 · source ≤60. Title = the chart's message.

## 5. chart-text — bullets left, chart right

```json
{"layout": "chart-text", "title": "Review agents catch what humans miss",
 "chart": {...}, "bullets": ["point one", "point two"], "source": "..."}
```
1-4 bullets ≤90 each. The bullets explain the chart, not a second topic.

## 6. charts-duo — two related exhibits

```json
{"layout": "charts-duo", "title": "Cost collapsed while quality held",
 "charts": [{"title": "Cost per PR (USD)", "chart": {...}},
            {"title": "Defect escape rate (%)", "chart": {...}}],
 "takeaway": "..."}
```
Exactly 2. chart titles ≤52. Perfect for "X went down AND Y held" arguments.

## 7. compare — before/after, old/new

```json
{"layout": "compare", "title": "The job changed more than the tools",
 "left":  {"label": "2024 · Pilot era", "items": ["...", "..."]},
 "right": {"label": "2026 · Fleet era", "items": ["...", "..."]}}
```
≤4 items/side, each ≤76 · labels ≤26. Right side is the emphasized (accent) one —
put the new/better state there.

## 8. timeline — process or history

```json
{"layout": "timeline", "title": "24 months from autocomplete to autonomy",
 "steps": [{"label": "Copilot era", "desc": "Inline suggestions"}, ...]}
```
3-6 steps · label ≤26 · desc ≤90.

## 9. cards — concept grid

```json
{"layout": "cards", "title": "What the 2026 stack does",
 "cards": [{"title": "Plans before coding", "desc": "..."}, ...]}
```
3-6 cards · card title ≤34 · desc ≤120.

## 10. quote — statement break (dark canvas)

```json
{"layout": "quote", "text": "We stopped asking whether the agent's code is good enough…",
 "attribution": "VP Engineering, Fortune 100 retailer"}
```
text ≤200 · attribution ≤60. One per deck is usually enough.

## 11. image — picture right, bullets left

```json
{"layout": "image", "title": "Reference fleet topology", "src": "images/topology.png",
 "bullets": ["...", "..."], "caption": "Figure 1 — typical fleet, 2026"}
```
src is relative to deck.json. PNG/JPEG/GIF. ≥1400px wide images recommended.
Missing file → visible placeholder box (never ship one).

## 12. table — when structure beats a chart

```json
{"layout": "table", "title": "The market consolidated around four platforms",
 "columns": ["Platform", "Strength", "Weakness", "Share"],
 "rows": [["Claude Code", "Deep reasoning", "Premium pricing", "38%"]],
 "takeaway": "..."}
```
≤5 columns (headers ≤22) · ≤8 rows · cells ≤40. First column auto-emphasized.
If every row is `label, number` — that's a `bar` chart, not a table.

## 13. bullets — plain talking points (use sparingly)

```json
{"layout": "bullets", "kicker": "RISKS", "title": "What keeps CISOs awake",
 "bullets": ["...", "..."]}
```
2-5 bullets ≤100 each. ≤2 per deck, never adjacent — the validator warns.

## 14. closing — takeaways + contact (dark canvas)

```json
{"layout": "closing", "title": "Takeaways",
 "takeaways": ["First takeaway", "Second", "Third"],
 "contact": "alan@example.com"}
```
≤3 takeaways ≤100 each · contact ≤60. End here — not on a "Thank you" void.

## Rhythm cheat sheet

- Dark-canvas layouts (`cover`, `section`, `quote`, `closing`) are the deck's
  breathing pages. 8+ slides need at least one mid-deck (`section`/`quote`).
- Don't run 3 identically-structured slides in a row (e.g. chart, chart, chart
  is fine only if the charts differ in type).
- `kicker` (small accent label above the title) is available on all light
  layouts — use it for chapter names (ADOPTION, ECONOMICS…), uppercase.
