#!/usr/bin/env python3
"""Deck gate: machine-checkable design rules for deck.json. Stdlib only.

Run BEFORE building. Exits 1 on any ERROR; WARN lines are judgment calls to
review. Rules come from the layout capacity matrix (references/layouts.md) —
budgets exist so slides physically cannot overflow; do not fight them, split
the slide instead.

Usage: python3 validate.py deck.json [--json]
"""
import argparse
import json
import re
import sys

# layout -> field -> (max_items, max_chars) ; None = unlimited
MATRIX = {
    "cover":      {"title": (1, 60), "subtitle": (1, 110), "author": (1, 40),
                   "date": (1, 24), "meta": (1, 60)},
    "section":    {"title": (1, 55), "blurb": (1, 130), "n": (1, 4)},
    "kpis":       {"title": (1, 70), "items": (4, None), "items.value": (1, 8),
                   "items.label": (1, 44), "items.note": (1, 44),
                   "takeaway": (1, 120)},
    "chart":      {"title": (1, 90), "takeaway": (1, 110), "source": (1, 60)},
    "chart-text": {"title": (1, 90), "bullets": (4, 90), "source": (1, 60)},
    "charts-duo": {"title": (1, 90), "charts": (2, None), "charts.title": (1, 52),
                   "takeaway": (1, 110)},
    "compare":    {"title": (1, 80), "left.label": (1, 26), "right.label": (1, 26),
                   "left.items": (4, 76), "right.items": (4, 76)},
    "timeline":   {"title": (1, 80), "steps": (6, None), "steps.label": (1, 26),
                   "steps.desc": (1, 90)},
    "cards":      {"title": (1, 80), "cards": (6, None), "cards.title": (1, 34),
                   "cards.desc": (1, 120)},
    "quote":      {"text": (1, 200), "attribution": (1, 60)},
    "image":      {"title": (1, 80), "bullets": (4, 84), "caption": (1, 80)},
    "table":      {"title": (1, 80), "columns": (5, 22), "rows": (8, None),
                   "takeaway": (1, 110)},
    "bullets":    {"title": (1, 80), "bullets": (5, 100)},
    "closing":    {"title": (1, 40), "takeaways": (3, 100), "contact": (1, 60)},
}
CHART_LIMITS = {  # type -> (max categories, max series)
    "column": (8, 3), "bar": (10, 1), "line": (12, 3), "area": (12, 1),
    "donut": (5, 1),
}
REQUIRED = {
    "cover": ["title"], "section": ["title"], "kpis": ["title", "items"],
    "chart": ["title", "chart"], "chart-text": ["title", "chart", "bullets"],
    "charts-duo": ["title", "charts"], "compare": ["title", "left", "right"],
    "timeline": ["title", "steps"], "cards": ["title", "cards"],
    "quote": ["text"], "image": ["title", "src"], "table": ["title", "columns", "rows"],
    "bullets": ["title", "bullets"], "closing": ["takeaways"],
}


def cjk_weight(s):
    """CJK chars count double against latin budgets (they render ~2x wide)."""
    return sum(2 if ord(c) > 0x2E7F else 1 for c in str(s))


def check_len(problems, where, field, val, limit):
    if limit and cjk_weight(val) > limit:
        problems.append(("ERROR", where,
                         f"{field} is {cjk_weight(val)} weighted chars (max {limit}): "
                         f"{str(val)[:50]!r}… — shorten or split the slide"))


def check_chart(problems, where, spec):
    t = spec.get("type")
    if t not in CHART_LIMITS:
        problems.append(("ERROR", where, f"unknown chart type {t!r} "
                         f"(allowed: {', '.join(CHART_LIMITS)})"))
        return
    maxc, maxs = CHART_LIMITS[t]
    cats = spec.get("categories", [])
    series = spec.get("series", [])
    if not cats or not series:
        problems.append(("ERROR", where, "chart needs categories and series"))
        return
    if len(cats) > maxc:
        problems.append(("ERROR", where, f"{t} chart: {len(cats)} categories (max {maxc})"))
    if len(series) > maxs:
        problems.append(("ERROR", where, f"{t} chart: {len(series)} series (max {maxs})"
                         + (" — use column for grouped comparisons" if t == "bar" else "")))
    for s in series:
        if len(s.get("values", [])) != len(cats):
            problems.append(("ERROR", where,
                             f"series {s.get('name')!r}: {len(s.get('values', []))} values "
                             f"vs {len(cats)} categories"))


def validate(deck):
    problems = []
    slides = deck.get("slides", [])
    if not slides:
        return [("ERROR", "deck", "no slides")]

    numeric_re = re.compile(r"\d[\d,.]*\s*(%|x|B|M|K|\$)?", re.I)
    consecutive_text = 0
    for i, s in enumerate(slides):
        where = f"slide {i + 1}"
        lay = s.get("layout")
        if lay not in MATRIX:
            problems.append(("ERROR", where, f"unregistered layout {lay!r} "
                             f"(registry: {', '.join(MATRIX)})"))
            continue
        for req in REQUIRED[lay]:
            if not s.get(req):
                problems.append(("ERROR", where, f"{lay} requires field {req!r}"))
        for field, (max_n, max_len) in MATRIX[lay].items():
            if "." in field:
                parent, child = field.split(".")
                container = s.get(parent, [])
                if isinstance(container, dict):
                    container = [container]
                for j, item in enumerate(container):
                    v = item.get(child) if isinstance(item, dict) else None
                    if not v:
                        continue
                    if isinstance(v, list):
                        if len(v) > max_n:
                            problems.append(("ERROR", where,
                                             f"{field}: {len(v)} items (max {max_n})"))
                        for k, sub in enumerate(v):
                            check_len(problems, where, f"{field}[{k}]", sub, max_len)
                    else:
                        check_len(problems, where, f"{field}[{j}]", v, max_len)
            else:
                v = s.get(field)
                if v is None:
                    continue
                if isinstance(v, list):
                    if len(v) > max_n:
                        problems.append(("ERROR", where,
                                         f"{field}: {len(v)} items (max {max_n}) — split the slide"))
                    if max_len:
                        for j, item in enumerate(v):
                            if isinstance(item, str):
                                check_len(problems, where, f"{field}[{j}]", item, max_len)
                            elif isinstance(item, list):
                                for cell in item:
                                    check_len(problems, where, f"{field}[{j}] cell", cell, 40)
                else:
                    check_len(problems, where, field, v, max_len)
        if s.get("chart"):
            check_chart(problems, where, s["chart"])
        for c in s.get("charts", []):
            if c.get("chart"):
                check_chart(problems, where, c["chart"])

        # chart-first rule: text slides carrying 3+ numbers should be charts
        if lay in ("bullets", "compare", "cards"):
            text_blob = json.dumps(s, ensure_ascii=False)
            nnums = len(numeric_re.findall(text_blob))
            if nnums >= 6:
                problems.append(("WARN", where,
                                 f"{lay} slide contains ~{nnums} numbers — consider a "
                                 "chart/kpis layout (chart-first rule)"))
        consecutive_text = consecutive_text + 1 if lay == "bullets" else 0
        if consecutive_text >= 2:
            problems.append(("WARN", where,
                             "2+ consecutive bullets slides — vary the layout "
                             "(chart, compare, cards, timeline…)"))

    # deck-level rhythm
    lays = [s.get("layout") for s in slides]
    if lays[0] != "cover":
        problems.append(("WARN", "deck", "first slide is not a cover"))
    if len(slides) >= 8 and "section" not in lays and "quote" not in lays:
        problems.append(("WARN", "deck", "8+ slides with no section/quote breathing page"))
    n_visual = sum(1 for s in slides if s.get("layout") in
                   ("chart", "chart-text", "charts-duo", "kpis", "image", "timeline", "donut"))
    if len(slides) >= 6 and n_visual / len(slides) < 0.4:
        problems.append(("WARN", "deck",
                         f"only {n_visual}/{len(slides)} visual slides — chartdeck decks "
                         "should be chart-forward (target ≥40%)"))
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    with open(args.deck) as f:
        deck = json.load(f)
    problems = validate(deck)
    errors = [p for p in problems if p[0] == "ERROR"]
    if args.json:
        print(json.dumps([{"level": l, "where": w, "msg": m} for l, w, m in problems],
                         indent=2, ensure_ascii=False))
    else:
        for l, w, m in problems:
            print(f"{l:5s} {w:9s} {m}")
        # ghost-deck test: titles alone must tell the story — review this list
        print("\nGhost deck (titles in order — do they tell the story?):")
        for i, s in enumerate(deck.get("slides", [])):
            print(f"  {i + 1:2d}. {s.get('title', s.get('text', '—'))}")
        print(f"\n{len(errors)} error(s), {len(problems) - len(errors)} warning(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
