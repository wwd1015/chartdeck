#!/usr/bin/env python3
"""Dual-backend chart engine: one chart spec -> inline SVG (html/pdf) or DrawingML shapes (pptx).

Stdlib only. Geometry is computed once in a pixel space (W x H), then emitted
either as SVG elements or as PowerPoint shapes (1 px = 9525 EMU @96dpi).

Chart spec (JSON):
{
  "type": "column" | "bar" | "line" | "area" | "donut",
  "categories": ["A", "B", ...],
  "series": [{"name": "2025", "values": [1, 2, ...]}, ...],
  "unit": "%",            # optional, appended to value labels
  "highlight": 2,         # optional, index of category to emphasize (accent; rest muted)
  "value_fmt": ",.0f",    # optional python format spec for labels
  "baseline": 0           # optional
}

Design rules encoded (do not fight them):
- Direct labeling: value labels on marks, category labels under/beside marks. No legends
  for single series; small inline swatch labels for multi-series.
- No y-axis or gridlines when every mark carries a value label (default for bar/column
  with <= 12 categories). Lines get 3 light gridlines max.
- One accent color; other series/categories use ink tints. `highlight` makes one mark
  accent and the rest muted.
- No 3D, no shadows, no rounded bars, no chartjunk.
"""
import math

EMU_PER_PX = 9525

# ---------------------------------------------------------------- primitives

class P:  # primitive kinds
    RECT, TEXT, LINE, POLYLINE, POLYGON, DONUTSEG, CIRCLE = range(7)

def _fmt(v, spec_fmt, unit=""):
    if spec_fmt:
        s = format(v, spec_fmt)
    elif v == int(v) and abs(v) < 100000:
        s = format(int(v), ",d")
    else:
        s = f"{v:,.1f}"
    return s + (unit or "")

def _nice_max(v):
    if v <= 0:
        return 1.0
    exp = math.floor(math.log10(v))
    for m in (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10):
        if m * 10 ** exp >= v * 0.999:
            return m * 10 ** exp
    return 10 ** (exp + 1)

# ---------------------------------------------------------------- geometry

def layout(spec, W, H, theme):
    """Return list of primitive dicts in px space."""
    t = spec["type"]
    if t in ("column",):
        return _layout_column(spec, W, H, theme)
    if t in ("bar",):
        return _layout_bar(spec, W, H, theme)
    if t in ("line", "area"):
        return _layout_line(spec, W, H, theme, area=(t == "area"))
    if t == "donut":
        return _layout_donut(spec, W, H, theme)
    raise ValueError(f"unknown chart type {t!r}")

def _series_colors(n, theme):
    """First series accent, rest ink tints (dark->light)."""
    if n == 1:
        return [theme["accent"]]
    tints = [theme["accent"], theme["ink"], theme["muted"],
             theme.get("accent2", theme["muted"]), theme["grid"]]
    return [tints[i % len(tints)] for i in range(n)]

def _cat_color(i, spec, theme, series_color):
    hl = spec.get("highlight")
    if hl is None:
        return series_color
    return theme["accent"] if i == hl else theme["muted"]

LABEL_SIZE = 13.5   # value labels px (at 1280x720 ref)
CAT_SIZE = 13.5     # category labels
NAME_SIZE = 13      # series name labels

def _layout_column(spec, W, H, theme):
    cats, series = spec["categories"], spec["series"]
    prims = []
    top_pad = LABEL_SIZE * 1.9
    bot = H - CAT_SIZE * 2.0
    plot_h = bot - top_pad
    vmax = _nice_max(max(max(s["values"]) for s in series))
    n, m = len(cats), len(series)
    group_w = W / n
    bar_w = min(group_w * 0.62 / m, 110.0)
    gap_in = bar_w * 0.12 if m > 1 else 0
    for ci, cat in enumerate(cats):
        gx = ci * group_w + group_w / 2
        total_w = m * bar_w + (m - 1) * gap_in
        for si, s in enumerate(series):
            v = s["values"][ci]
            h = plot_h * (v / vmax)
            x = gx - total_w / 2 + si * (bar_w + gap_in)
            color = _cat_color(ci, spec, theme, _series_colors(m, theme)[si])
            prims.append(dict(k=P.RECT, x=x, y=bot - h, w=bar_w, h=h, fill=color))
            if m == 1 or si == 0 or True:
                prims.append(dict(k=P.TEXT, x=x + bar_w / 2, y=bot - h - LABEL_SIZE * 0.55,
                                  text=_fmt(v, spec.get("value_fmt"), spec.get("unit", "")),
                                  size=LABEL_SIZE, anchor="middle", color=theme["ink"],
                                  weight=600 if m == 1 else 400))
        prims.append(dict(k=P.TEXT, x=gx, y=bot + CAT_SIZE * 1.35, text=str(cat),
                          size=CAT_SIZE, anchor="middle", color=theme["muted"]))
    prims.append(dict(k=P.LINE, x1=0, y1=bot, x2=W, y2=bot, color=theme["grid"], w=1))
    if len(series) > 1:
        prims += _series_key(series, theme, W)
    return prims

def _layout_bar(spec, W, H, theme):
    cats, series = spec["categories"], spec["series"]
    s = series[0]  # horizontal bars: single series only (rule: use column for grouped)
    prims = []
    label_w = max(len(str(c)) for c in cats) * CAT_SIZE * 0.62 + 12
    val_w = max(len(_fmt(v, spec.get("value_fmt"), spec.get("unit", ""))) for v in s["values"]) \
        * LABEL_SIZE * 0.62 + 10
    plot_w = W - label_w - val_w
    vmax = _nice_max(max(s["values"]))
    n = len(cats)
    row_h = H / n
    bar_h = min(row_h * 0.62, 44.0)
    for i, (cat, v) in enumerate(zip(cats, s["values"])):
        y = i * row_h + row_h / 2
        w = plot_w * (v / vmax)
        color = _cat_color(i, spec, theme, theme["accent"])
        prims.append(dict(k=P.TEXT, x=label_w - 10, y=y + CAT_SIZE * 0.36, text=str(cat),
                          size=CAT_SIZE, anchor="end", color=theme["ink"]))
        prims.append(dict(k=P.RECT, x=label_w, y=y - bar_h / 2, w=w, h=bar_h, fill=color))
        prims.append(dict(k=P.TEXT, x=label_w + w + 8, y=y + LABEL_SIZE * 0.36,
                          text=_fmt(v, spec.get("value_fmt"), spec.get("unit", "")),
                          size=LABEL_SIZE, anchor="start", color=theme["ink"], weight=600))
    return prims

def _layout_line(spec, W, H, theme, area=False):
    cats, series = spec["categories"], spec["series"]
    prims = []
    top_pad = LABEL_SIZE * 2.0
    bot = H - CAT_SIZE * 2.0
    plot_h = bot - top_pad
    vmax = _nice_max(max(max(s["values"]) for s in series))
    n = len(cats)
    xpad = W * 0.03
    rpad = xpad
    multi = len(series) > 1
    if multi:  # reserve room for series-name labels at line ends
        rpad = max(len(s["name"]) for s in series) * NAME_SIZE * 0.62 + 20
    xs = [xpad + (W - xpad - rpad) * (i / (n - 1 if n > 1 else 1)) for i in range(n)]
    for g in (1, 2, 3):
        gy = bot - plot_h * g / 3
        prims.append(dict(k=P.LINE, x1=0, y1=gy, x2=W, y2=gy, color=theme["grid"], w=1))
    prims.append(dict(k=P.LINE, x1=0, y1=bot, x2=W, y2=bot, color=theme["grid"], w=1))
    colors = _series_colors(len(series), theme)
    if len(series) == 1:
        colors = [theme["accent"]]
    for si, s in enumerate(series):
        pts = [(xs[i], bot - plot_h * (v / vmax)) for i, v in enumerate(s["values"])]
        if area and si == 0:
            poly = pts + [(xs[-1], bot), (xs[0], bot)]
            prims.append(dict(k=P.POLYGON, points=poly, fill=colors[si], opacity=0.12))
        prims.append(dict(k=P.POLYLINE, points=pts, color=colors[si], w=2.5))
        label_idx = (len(pts) - 1,) if multi else (0, len(pts) - 1)
        for j in label_idx:  # endpoint labels only — no clutter
            x, y = pts[j]
            v = s["values"][j]
            prims.append(dict(k=P.CIRCLE, x=x, y=y, r=3.5, fill=colors[si]))
            prims.append(dict(k=P.TEXT, x=x, y=y - LABEL_SIZE * 0.7,
                              text=_fmt(v, spec.get("value_fmt"), spec.get("unit", "")),
                              size=LABEL_SIZE, anchor="middle", color=theme["ink"], weight=600))
        if multi:
            prims.append(dict(k=P.TEXT, x=pts[-1][0] + 10, y=pts[-1][1] + NAME_SIZE * 0.36,
                              text=s["name"], size=NAME_SIZE, anchor="start",
                              color=colors[si], weight=600))
    for i, cat in enumerate(cats):
        if n <= 8 or i % max(1, n // 8) == 0 or i == n - 1:
            prims.append(dict(k=P.TEXT, x=xs[i], y=bot + CAT_SIZE * 1.35, text=str(cat),
                              size=CAT_SIZE, anchor="middle", color=theme["muted"]))
    return [p for p in prims if p]

def _layout_donut(spec, W, H, theme):
    cats, series = spec["categories"], spec["series"]
    vals = series[0]["values"]
    total = sum(vals)
    prims = []
    cx, cy = H * 0.5, H * 0.5   # donut on left, labels on right
    r_out = H * 0.46
    r_in = r_out * 0.62
    hl = spec.get("highlight", 0)
    colors = [theme["accent"] if i == hl else
              [theme["ink"], theme["muted"], theme["grid"],
               theme.get("accent2", theme["muted"])][i % 4] for i in range(len(vals))]
    a0 = -90.0
    for i, v in enumerate(vals):
        sweep = 360.0 * v / total
        prims.append(dict(k=P.DONUTSEG, cx=cx, cy=cy, r_out=r_out, r_in=r_in,
                          a0=a0, a1=a0 + sweep - 1.2, fill=colors[i]))
        a0 += sweep
    big = _fmt(vals[hl], spec.get("value_fmt"), spec.get("unit", ""))
    prims.append(dict(k=P.TEXT, x=cx, y=cy + H * 0.045, text=big, size=H * 0.13,
                      anchor="middle", color=theme["ink"], weight=700))
    lx = H + 30
    ly0 = H / 2 - (len(cats) - 1) * (CAT_SIZE * 2.4) / 2
    for i, (cat, v) in enumerate(zip(cats, vals)):
        y = ly0 + i * CAT_SIZE * 2.4
        prims.append(dict(k=P.RECT, x=lx, y=y - CAT_SIZE * 0.75, w=CAT_SIZE * 0.9,
                          h=CAT_SIZE * 0.9, fill=colors[i]))
        val = _fmt(v, spec.get('value_fmt'), spec.get('unit', ''))
        if spec.get("unit") != "%":
            val += f"  ({100 * v / total:.0f}%)"
        prims.append(dict(k=P.TEXT, x=lx + CAT_SIZE * 1.6, y=y,
                          text=f"{cat}  ·  {val}",
                          size=CAT_SIZE, anchor="start", color=theme["ink"]))
    return prims

def _series_key(series, theme, W):
    """Inline swatch key, top-right, for multi-series charts."""
    prims = []
    colors = _series_colors(len(series), theme)
    x = W
    for si in range(len(series) - 1, -1, -1):
        name = series[si]["name"]
        tw = len(name) * NAME_SIZE * 0.6
        x -= tw + 4
        prims.append(dict(k=P.TEXT, x=x, y=NAME_SIZE, text=name, size=NAME_SIZE,
                          anchor="start", color=theme["ink"]))
        x -= NAME_SIZE * 1.1
        prims.append(dict(k=P.RECT, x=x, y=NAME_SIZE * 0.15, w=NAME_SIZE * 0.8,
                          h=NAME_SIZE * 0.8, fill=colors[si]))
        x -= 18
    return prims

# ---------------------------------------------------------------- SVG emitter

def to_svg(spec, W, H, theme, font_stack):
    prims = layout(spec, W, H, theme)
    out = [f'<svg viewBox="0 0 {W} {H}" xmlns="http://www.w3.org/2000/svg" '
           f'role="img" style="width:100%;height:100%;font-family:{font_stack}">']
    for p in prims:
        k = p["k"]
        if k == P.RECT:
            o = f' opacity="{p["opacity"]}"' if p.get("opacity") else ""
            out.append(f'<rect x="{p["x"]:.1f}" y="{p["y"]:.1f}" width="{p["w"]:.1f}" '
                       f'height="{p["h"]:.1f}" fill="{p["fill"]}"{o}/>')
        elif k == P.TEXT:
            w = p.get("weight", 400)
            out.append(f'<text x="{p["x"]:.1f}" y="{p["y"]:.1f}" font-size="{p["size"]:.1f}" '
                       f'text-anchor="{p["anchor"]}" fill="{p["color"]}" font-weight="{w}">'
                       f'{_esc(p["text"])}</text>')
        elif k == P.LINE:
            out.append(f'<line x1="{p["x1"]:.1f}" y1="{p["y1"]:.1f}" x2="{p["x2"]:.1f}" '
                       f'y2="{p["y2"]:.1f}" stroke="{p["color"]}" stroke-width="{p["w"]}"/>')
        elif k == P.POLYLINE:
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in p["points"])
            out.append(f'<polyline points="{pts}" fill="none" stroke="{p["color"]}" '
                       f'stroke-width="{p["w"]}" stroke-linejoin="round" stroke-linecap="round"/>')
        elif k == P.POLYGON:
            pts = " ".join(f"{x:.1f},{y:.1f}" for x, y in p["points"])
            o = f' opacity="{p["opacity"]}"' if p.get("opacity") else ""
            out.append(f'<polygon points="{pts}" fill="{p["fill"]}"{o}/>')
        elif k == P.CIRCLE:
            out.append(f'<circle cx="{p["x"]:.1f}" cy="{p["y"]:.1f}" r="{p["r"]}" '
                       f'fill="{p["fill"]}"/>')
        elif k == P.DONUTSEG:
            out.append(_svg_donutseg(p))
    out.append("</svg>")
    return "\n".join(out)

def _svg_donutseg(p):
    def pt(r, a):
        rad = math.radians(a)
        return p["cx"] + r * math.cos(rad), p["cy"] + r * math.sin(rad)
    a0, a1 = p["a0"], p["a1"]
    large = 1 if (a1 - a0) > 180 else 0
    x0o, y0o = pt(p["r_out"], a0); x1o, y1o = pt(p["r_out"], a1)
    x0i, y0i = pt(p["r_in"], a1); x1i, y1i = pt(p["r_in"], a0)
    d = (f"M {x0o:.1f} {y0o:.1f} A {p['r_out']:.1f} {p['r_out']:.1f} 0 {large} 1 "
         f"{x1o:.1f} {y1o:.1f} L {x0i:.1f} {y0i:.1f} A {p['r_in']:.1f} {p['r_in']:.1f} 0 "
         f"{large} 0 {x1i:.1f} {y1i:.1f} Z")
    return f'<path d="{d}" fill="{p["fill"]}"/>'

def _esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

# ---------------------------------------------------------- DrawingML emitter

def to_drawingml(spec, x_px, y_px, W, H, theme, id_start=100, font="+mn-lt"):
    """Emit <p:sp> elements for the chart, offset to (x_px, y_px) on the slide."""
    prims = layout(spec, W, H, theme)
    out, sid = [], id_start
    for p in prims:
        sid += 1
        k = p["k"]
        if k == P.RECT:
            out.append(_dml_rect(sid, x_px + p["x"], y_px + p["y"], p["w"], p["h"],
                                 p["fill"], p.get("opacity")))
        elif k == P.TEXT:
            out.append(_dml_text(sid, x_px + p["x"], y_px + p["y"], p))
        elif k == P.LINE:
            out.append(_dml_line(sid, x_px + p["x1"], y_px + p["y1"],
                                 x_px + p["x2"], y_px + p["y2"], p["color"], p["w"]))
        elif k in (P.POLYLINE, P.POLYGON):
            out.append(_dml_path(sid, x_px, y_px, p, closed=(k == P.POLYGON)))
        elif k == P.CIRCLE:
            out.append(_dml_ellipse(sid, x_px + p["x"] - p["r"], y_px + p["y"] - p["r"],
                                    2 * p["r"], 2 * p["r"], p["fill"]))
        elif k == P.DONUTSEG:
            out.append(_dml_donutseg(sid, x_px, y_px, p))
    return "\n".join(out)

def _emu(v):
    return str(int(round(v * EMU_PER_PX)))

def _fill(color, opacity=None):
    c = color.lstrip("#").upper()
    alpha = f'<a:alpha val="{int(opacity*100000)}"/>' if opacity else ""
    return f'<a:solidFill><a:srgbClr val="{c}">{alpha}</a:srgbClr></a:solidFill>'

def _sp_head(sid, name, x, y, w, h, geom='<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'):
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{sid}" name="{name}{sid}"/><p:cNvSpPr/><p:nvPr/>'
            f'</p:nvSpPr><p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(max(w, 1))}" cy="{_emu(max(h, 1))}"/></a:xfrm>{geom}')

def _dml_rect(sid, x, y, w, h, fill, opacity=None):
    return (_sp_head(sid, "cRect", x, y, w, h) + _fill(fill, opacity) +
            '<a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>')

def _dml_ellipse(sid, x, y, w, h, fill):
    g = '<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
    return (_sp_head(sid, "cDot", x, y, w, h, g) + _fill(fill) +
            '<a:ln><a:noFill/></a:ln></p:spPr>'
            '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>')

def _dml_line(sid, x1, y1, x2, y2, color, w):
    x, y = min(x1, x2), min(y1, y2)
    return (f'<p:cxnSp><p:nvCxnSpPr><p:cNvPr id="{sid}" name="cLine{sid}"/><p:cNvCxnSpPr/>'
            f'<p:nvPr/></p:nvCxnSpPr><p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(abs(x2-x1))}" cy="{_emu(abs(y2-y1))}"/></a:xfrm>'
            f'<a:prstGeom prst="line"><a:avLst/></a:prstGeom>'
            f'<a:ln w="{int(w*12700)}"><a:solidFill><a:srgbClr val="{color.lstrip("#").upper()}"/>'
            f'</a:solidFill></a:ln></p:spPr></p:cxnSp>')

def _dml_text(sid, x, y, p):
    """SVG text y = baseline; DrawingML box: position so text centers on baseline-ish.
    Anchored box of width 4*size around the anchor point."""
    size = p["size"]
    bw = max(len(str(p["text"])) * size * 0.75, size * 2) + 8
    bh = size * 1.5
    anchor = p["anchor"]
    if anchor == "middle":
        bx = x - bw / 2; algn = "ctr"
    elif anchor == "end":
        bx = x - bw; algn = "r"
    else:
        bx = x; algn = "l"
    by = y - size * 1.05
    b = ' b="1"' if p.get("weight", 400) >= 600 else ""
    c = p["color"].lstrip("#").upper()
    return (_sp_head(sid, "cLbl", bx, by, bw, bh) +
            '<a:noFill/><a:ln><a:noFill/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="none" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t"/>'
            f'<a:lstStyle/><a:p><a:pPr algn="{algn}"/><a:r>'
            f'<a:rPr lang="en-US" sz="{int(size*75)}"{b} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{c}"/></a:solidFill>'
            f'<a:latin typeface="+mn-lt"/><a:ea typeface="+mn-ea"/></a:rPr>'
            f'<a:t>{_esc(p["text"])}</a:t></a:r></a:p></p:txBody></p:sp>')

def _dml_path(sid, ox, oy, p, closed):
    xs = [pt[0] for pt in p["points"]]; ys = [pt[1] for pt in p["points"]]
    x0, y0, x1, y1 = min(xs), min(ys), max(xs), max(ys)
    w, h = max(x1 - x0, 1), max(y1 - y0, 1)
    # custom geometry in path space sized w x h (px -> path units 1:1)
    pts = [(int(px - x0), int(py - y0)) for px, py in p["points"]]
    d = f'<a:moveTo><a:pt x="{pts[0][0]}" y="{pts[0][1]}"/></a:moveTo>'
    for px, py in pts[1:]:
        d += f'<a:lnTo><a:pt x="{px}" y="{py}"/></a:lnTo>'
    if closed:
        d += '<a:close/>'
    geom = (f'<a:custGeom><a:avLst/><a:gdLst/><a:ahLst/><a:cxnLst/>'
            f'<a:rect l="0" t="0" r="{int(w)}" b="{int(h)}"/>'
            f'<a:pathLst><a:path w="{int(w)}" h="{int(h)}">{d}</a:path></a:pathLst></a:custGeom>')
    head = _sp_head(sid, "cPath", ox + x0, oy + y0, w, h, geom)
    if closed:
        body = _fill(p["fill"], p.get("opacity")) + '<a:ln><a:noFill/></a:ln>'
    else:
        body = ('<a:noFill/>' +
                f'<a:ln w="{int(p["w"]*12700)}" cap="rnd"><a:solidFill>'
                f'<a:srgbClr val="{p["color"].lstrip("#").upper()}"/></a:solidFill>'
                f'<a:round/></a:ln>')
    return head + body + '</p:spPr><p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'

def _dml_donutseg(sid, ox, oy, p):
    """Approximate arc segment with a polygon path (12 steps per 90deg)."""
    steps = max(2, int(abs(p["a1"] - p["a0"]) / 7.5))
    pts = []
    for i in range(steps + 1):
        a = math.radians(p["a0"] + (p["a1"] - p["a0"]) * i / steps)
        pts.append((p["cx"] + p["r_out"] * math.cos(a), p["cy"] + p["r_out"] * math.sin(a)))
    for i in range(steps + 1):
        a = math.radians(p["a1"] + (p["a0"] - p["a1"]) * i / steps)
        pts.append((p["cx"] + p["r_in"] * math.cos(a), p["cy"] + p["r_in"] * math.sin(a)))
    return _dml_path(sid, ox, oy, dict(points=pts, fill=p["fill"], w=1), closed=True)
