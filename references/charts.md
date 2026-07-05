# Chart specs + taste rules

One chart spec renders identically in all formats: `charts.py` emits inline SVG
for HTML/PDF and native editable DrawingML shapes for pptx. You declare data
and intent; the engine owns geometry, labeling, and color.

## Spec

```json
{
  "type": "column | bar | line | area | donut",
  "categories": ["Q1", "Q2", "Q3", "Q4"],
  "series": [{"name": "Revenue", "values": [42, 58, 71, 96]}],
  "unit": "%",          // optional — appended to value labels ("96M", "55%")
  "highlight": 0,       // optional — index of the category to emphasize:
                        //   that mark gets accent color, the rest go muted
  "value_fmt": ",.1f"   // optional python format spec for labels
}
```

## Choosing the type (decision table)

| Your data says… | Use |
|---|---|
| Trend over time (1-3 series) | `line` |
| Magnitude over time, single series, few periods | `column` |
| Ranking / comparison across named things | `bar` (horizontal — labels stay readable) |
| Share of a whole (2-5 parts) | `donut` (highlight the part that matters) |
| Cumulative growth feel, single series | `area` |
| 2-4 headline numbers, no shape | not a chart — `kpis` layout |
| label+number table | `bar`, not `table` |

## Capacity limits (validator-enforced)

| type | max categories | max series |
|---|---|---|
| column | 8 | 3 |
| bar | 10 | 1 |
| line | 12 | 3 |
| area | 12 | 1 |
| donut | 5 | 1 |

More data than that → aggregate ("top 6 + other"), or split into charts-duo.

## What the engine does for you (don't fight it)

- **Direct labeling**: values on marks, series names at line ends. No legends
  except multi-series column (compact inline key). No y-axes: bar/column carry
  value labels instead; lines get 3 whisper-light gridlines.
- **Color discipline**: single series = accent. Multi-series = accent for the
  first (put the series you're arguing for first), ink/muted for the rest.
  `highlight` flips one category to accent and mutes the rest — use it in every
  ranking (`bar`) chart to point at the row the title talks about.
- **Number formatting**: integers get thousands separators; use `value_fmt`
  + `unit` rather than pre-formatting values as strings.

## Taste rules for chart *content*

1. The slide title states what the chart proves; the takeaway adds the "so
   what". If you can't write that title, the chart isn't ready.
2. Sort `bar` categories by value (descending) unless the order is semantic
   (time, funnel stages).
3. Round aggressively: 3 significant figures max. 41.37% is chartjunk; 41% is
   a message.
4. One message per chart. Two messages = `charts-duo`.
5. Cite the `source` field on every data slide.
6. Series names ≤14 chars (they render at line ends / in keys).

## When these five types aren't enough

Exotic needs (scatter density, maps, sankey…): if `matplotlib` is available,
render a PNG at 2224x860 (or 1412x860 for chart-text) with theme colors, save
under `images/`, and use the `image` layout with the chart title as the slide
title. Match the theme: no default matplotlib style, white/paper background,
no chart border, direct labels. This keeps pptx/html/pdf consistent (all three
embed the same PNG).
