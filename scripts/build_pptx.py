#!/usr/bin/env python3
"""Build a native .pptx from deck.json + theme.json. Python stdlib only.

Two modes:
  scratch  : python3 build_pptx.py deck.json --theme theme.json -o out.pptx
             (uses assets/base.pptx seed; theme1.xml is patched with theme tokens
              so the deck stays theme-aware when edited in PowerPoint)
  template : python3 build_pptx.py deck.json --theme theme.json \
                 --template corp.pptx -o out.pptx
             (copies the user's template package: its theme/masters/layouts/fonts
              survive untouched; existing slides are stripped and chartdeck slides
              are injected referencing the template's blank layout)

All geometry is computed at the canvas size in theme.json (default 1280x720 px,
1 px = 9525 EMU). Charts are drawn as native editable shapes via charts.py.
"""
import argparse
import copy
import json
import os
import re
import struct
import sys
import zipfile
from xml.etree import ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charts
import theme as theme_mod

EMU = 9525  # per px
NSA = "http://schemas.openxmlformats.org/drawingml/2006/main"
NSP = "http://schemas.openxmlformats.org/presentationml/2006/main"
NSR = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT_SLIDE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"
REL_SLIDE = NSR + "/slide"
REL_LAYOUT = NSR + "/slideLayout"
REL_IMAGE = NSR + "/image"

SKILL_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def esc(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


# --------------------------------------------------------------------- shapes

class Ctx:
    """Per-slide emit context: id counter, media registry, geometry scale."""

    def __init__(self, deck, thm, idx, total):
        self.deck, self.thm = deck, thm
        self.idx, self.total = idx, total  # 1-based
        self.sid = 1
        self.rels = []      # (rId, type, target) for this slide
        self.media = []     # (zip_name, bytes)
        self.W = thm["canvas"]["w"]
        self.H = thm["canvas"]["h"]
        self.S = self.W / 1280.0  # scale factor for 1280-based constants
        self.C = thm["colors"]

    def nid(self):
        self.sid += 1
        return self.sid

    def px(self, v):  # scale a 1280-space design constant
        return v * self.S


def _emu(v):
    return str(int(round(v * EMU)))


def rect(ctx, x, y, w, h, fill, line=None, line_w=1.0):
    ln = '<a:ln><a:noFill/></a:ln>'
    if line:
        ln = (f'<a:ln w="{int(line_w * 12700)}"><a:solidFill>'
              f'<a:srgbClr val="{line.lstrip("#")}"/></a:solidFill></a:ln>')
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{ctx.nid()}" name="rect"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(max(w, 1))}" cy="{_emu(max(h, 1))}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom>'
            f'<a:solidFill><a:srgbClr val="{fill.lstrip("#")}"/></a:solidFill>{ln}</p:spPr>'
            f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>')


def hairline(ctx, x, y, w, color=None):
    return rect(ctx, x, y, w, max(1, round(1 * ctx.S)), color or ctx.C["grid"])


def _runs(text, size, color, *, bold=False, italic=False, font="minor",
          spacing=None, ea=True):
    """One or more <a:p> from text (\n splits paragraphs)."""
    face = {"major": "+mj-lt", "minor": "+mn-lt", "mono": None}[font]
    if font == "mono":
        latin = '<a:latin typeface="Consolas"/><a:cs typeface="Consolas"/>'
    else:
        eatag = f'<a:ea typeface="{"+mj-ea" if font == "major" else "+mn-ea"}"/>' if ea else ""
        latin = f'<a:latin typeface="{face}"/>{eatag}'
    b = ' b="1"' if bold else ""
    i = ' i="1"' if italic else ""
    sp = f'<a:lnSpc><a:spcPct val="{int(spacing * 100000)}"/></a:lnSpc>' if spacing else ""
    paras = []
    for line in str(text).split("\n"):
        paras.append(
            f'<a:p><a:pPr>{sp}</a:pPr><a:r>'
            f'<a:rPr lang="en-US" sz="{int(size * 100)}"{b}{i} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color.lstrip("#")}"/></a:solidFill>{latin}</a:rPr>'
            f'<a:t>{esc(line)}</a:t></a:r></a:p>')
    return "".join(paras)


def text(ctx, x, y, w, h, content, size, color=None, *, bold=False, italic=False,
         font="minor", align="l", anchor="t", spacing=None, wrap=True):
    """A text box. size in pt (already final, not scaled — pt is absolute)."""
    color = color or ctx.C["ink"]
    body = _runs(content, size, color, bold=bold, italic=italic, font=font, spacing=spacing)
    body = body.replace("<a:pPr>", f'<a:pPr algn="{align}">')
    wrapv = "square" if wrap else "none"
    return (f'<p:sp><p:nvSpPr><p:cNvPr id="{ctx.nid()}" name="text"/><p:cNvSpPr/><p:nvPr/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(w)}" cy="{_emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/>'
            f'<a:ln><a:noFill/></a:ln></p:spPr>'
            f'<p:txBody><a:bodyPr wrap="{wrapv}" lIns="0" tIns="0" rIns="0" bIns="0" '
            f'anchor="{anchor}"/><a:lstStyle/>{body}</p:txBody></p:sp>')


def _img_size(data):
    """Natural (w, h) px for PNG / JPEG / GIF; None if unknown."""
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        w, h = struct.unpack(">II", data[16:24])
        return w, h
    if data[:2] == b"\xff\xd8":
        i = 2
        while i < len(data) - 9:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3):
                h, w = struct.unpack(">HH", data[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack(">H", data[i + 2:i + 4])[0]
    if data[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", data[6:10])
        return w, h
    return None


def image(ctx, x, y, w, h, path, fit="contain"):
    """Embed an image file, contain-fit inside the box, centered."""
    with open(path, "rb") as f:
        data = f.read()
    ext = os.path.splitext(path)[1].lstrip(".").lower() or "png"
    if ext == "jpg":
        ext = "jpeg"
    n = len(ctx.media) + 1
    zname = f"ppt/media/cdimage{ctx.idx}_{n}.{ext}"
    ctx.media.append((zname, ext, data))
    rid = f"rId{100 + n}"
    ctx.rels.append((rid, REL_IMAGE, f"../media/{os.path.basename(zname)}"))
    nat = _img_size(data)
    if nat and fit == "contain":
        s = min(w / nat[0], h / nat[1])
        iw, ih = nat[0] * s, nat[1] * s
        x, y = x + (w - iw) / 2, y + (h - ih) / 2
        w, h = iw, ih
    return (f'<p:pic><p:nvPicPr><p:cNvPr id="{ctx.nid()}" name="img"/>'
            f'<p:cNvPicPr/><p:nvPr/></p:nvPicPr>'
            f'<p:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></p:blipFill>'
            f'<p:spPr><a:xfrm><a:off x="{_emu(x)}" y="{_emu(y)}"/>'
            f'<a:ext cx="{_emu(w)}" cy="{_emu(h)}"/></a:xfrm>'
            f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr></p:pic>')


def chart_shapes(ctx, spec, x, y, w, h):
    xml = charts.to_drawingml(spec, x, y, w, h, theme_mod.chart_colors(ctx.thm),
                              id_start=ctx.sid + 1)
    ctx.sid += 400  # generous id block per chart
    return xml


def footer(ctx, dark=False):
    thm = ctx.thm
    f = thm["footer"]
    C = ctx.C
    muted = theme_mod.blend(C["paper"], C["ink"], 0.55) if dark else C["muted"]
    out = []
    y = ctx.px(688)
    if f.get("text"):
        out.append(text(ctx, ctx.px(64), y, ctx.px(700), ctx.px(20), f["text"],
                        9.5, muted, font="mono"))
    if f.get("show_number", True):
        out.append(text(ctx, ctx.W - ctx.px(64 + 120), y, ctx.px(120), ctx.px(20),
                        f"{ctx.idx:02d} / {ctx.total:02d}", 9.5, muted,
                        font="mono", align="r"))
    return "".join(out)


# -------------------------------------------------------------------- layouts
# Every function: (ctx, s) -> shapes-xml. `s` is the slide dict from deck.json.
# Geometry constants are in 1280x720 design space, scaled via ctx.px().

def _kicker_title(ctx, s, title_size=27):
    p = ctx.px
    out = []
    y = 54
    if s.get("kicker"):
        out.append(text(ctx, p(64), p(y), p(1152), p(22), str(s["kicker"]).upper(),
                        11, ctx.C["accent"], bold=True, font="mono"))
        y += 26
    out.append(text(ctx, p(64), p(y), p(1152), p(84), s.get("title", ""),
                    title_size, ctx.C["ink"], bold=True, font="major", spacing=1.08))
    return "".join(out), y + (76 if len(s.get("title", "")) > 62 else 48) + 26


def lay_cover(ctx, s):
    p = ctx.px
    C = ctx.C
    out = [rect(ctx, 0, 0, ctx.W, ctx.H, C["ink"])]
    out.append(rect(ctx, p(64), p(214), p(88), p(9), C["accent"]))
    out.append(text(ctx, p(64), p(258), p(1000), p(180), s.get("title", ""),
                    46, C["paper"], bold=True, font="major", spacing=1.1))
    if s.get("subtitle"):
        out.append(text(ctx, p(64), p(452), p(900), p(70), s["subtitle"],
                        18, theme_mod.blend(C["paper"], C["ink"], 0.35), spacing=1.3))
    meta = " · ".join(x for x in (s.get("author"), s.get("date"),
                                  s.get("meta")) if x)
    if meta:
        out.append(text(ctx, p(64), p(620), p(900), p(24), meta, 11,
                        theme_mod.blend(C["paper"], C["ink"], 0.45), font="mono"))
    out.append(footer(ctx, dark=True))
    return "".join(out)


def lay_section(ctx, s):
    p = ctx.px
    C = ctx.C
    out = [rect(ctx, 0, 0, ctx.W, ctx.H, C["ink"])]
    n = s.get("n") or f"{ctx.idx:02d}"
    out.append(text(ctx, p(64), p(150), p(500), p(160), str(n), 96,
                    C["accent"], bold=True, font="mono"))
    out.append(text(ctx, p(64), p(360), p(1000), p(110), s.get("title", ""),
                    36, C["paper"], bold=True, font="major", spacing=1.1))
    if s.get("blurb"):
        out.append(text(ctx, p(64), p(478), p(860), p(90), s["blurb"], 16,
                        theme_mod.blend(C["paper"], C["ink"], 0.35), spacing=1.35))
    out.append(footer(ctx, dark=True))
    return "".join(out)


def lay_kpis(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    items = s.get("items", [])[:4]
    n = len(items)
    gap = 24
    cw = (1152 - gap * (n - 1)) / n
    top, ch = 218, 300
    for i, it in enumerate(items):
        x = 64 + i * (cw + gap)
        out.append(rect(ctx, p(x), p(top), p(cw), p(ch), C["paper_tint"]))
        out.append(text(ctx, p(x + 24), p(top + 46), p(cw - 48), p(90),
                        str(it.get("value", "")), 44, C["accent"], bold=True,
                        font="major", wrap=False))
        out.append(text(ctx, p(x + 24), p(top + 150), p(cw - 48), p(60),
                        it.get("label", ""), 14, C["ink"], bold=True, spacing=1.2))
        if it.get("note"):
            out.append(text(ctx, p(x + 24), p(top + 224), p(cw - 48), p(56),
                            it["note"], 11, C["muted"], spacing=1.25))
    out.append(takeaway_band(ctx, s))
    out.append(footer(ctx))
    return "".join(out)


def takeaway_band(ctx, s):
    """Takeaway (bold, left) and source (mono, right) share one bottom band."""
    p = ctx.px
    C = ctx.C
    out = []
    if not (s.get("takeaway") or s.get("source")):
        return ""
    out.append(hairline(ctx, p(64), p(602), p(1152)))
    if s.get("takeaway"):
        out.append(text(ctx, p(64), p(618), p(860), p(56), s["takeaway"], 14,
                        C["ink"], bold=True, spacing=1.25))
    if s.get("source"):
        out.append(text(ctx, p(944), p(624), p(272), p(20),
                        f"Source: {s['source']}", 8.5, C["muted"], font="mono",
                        align="r"))
    return "".join(out)


def lay_chart(ctx, s):
    p = ctx.px
    head, _ = _kicker_title(ctx, s)
    out = [head]
    bot = 585 if (s.get("takeaway") or s.get("source")) else 600
    out.append(chart_shapes(ctx, s["chart"], p(84), p(190), p(1112), p(bot - 190)))
    out.append(takeaway_band(ctx, s))
    out.append(footer(ctx))
    return "".join(out)


def lay_chart_text(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    y = 210
    for b in s.get("bullets", [])[:4]:
        out.append(text(ctx, p(64), p(y), p(20), p(30), "—", 15, C["accent"], bold=True))
        out.append(text(ctx, p(94), p(y), p(360), p(96), b, 14, C["ink"], spacing=1.3))
        y += 104
    out.append(chart_shapes(ctx, s["chart"], p(510), p(200), p(706), p(430)))
    if s.get("source"):
        out.append(text(ctx, p(510), p(650), p(706), p(20),
                        f"Source: {s['source']}", 9, C["muted"], font="mono"))
    out.append(footer(ctx))
    return "".join(out)


def lay_charts_duo(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    pair = s.get("charts", [])[:2]
    for i, c in enumerate(pair):
        x = 64 + i * 596
        if c.get("title"):
            out.append(text(ctx, p(x + 20), p(196), p(516), p(26), c["title"], 13,
                            C["ink"], bold=True))
        out.append(chart_shapes(ctx, c["chart"], p(x + 20), p(238), p(516), p(340)))
    if len(pair) == 2:
        out.append(rect(ctx, p(652), p(200), max(1, round(ctx.S)), p(380), C["grid"]))
    out.append(takeaway_band(ctx, s))
    out.append(footer(ctx))
    return "".join(out)


def lay_compare(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    for i, side in enumerate((s.get("left", {}), s.get("right", {}))):
        x = 64 + i * 608
        accent = C["muted"] if i == 0 else C["accent"]
        out.append(rect(ctx, p(x), p(196), p(544 * 0.42), p(34), C["paper_tint"]))
        out.append(text(ctx, p(x + 14), p(203), p(500), p(24),
                        str(side.get("label", "")).upper(), 12, accent, bold=True,
                        font="mono", wrap=False))
        y = 262
        for it in side.get("items", [])[:4]:
            out.append(text(ctx, p(x), p(y), p(544), p(72), it, 14, C["ink"],
                            spacing=1.3))
            y += 84
            out.append(hairline(ctx, p(x), p(y - 20), p(544)))
    out.append(rect(ctx, p(636), p(196), max(1, round(ctx.S)), p(420), C["grid"]))
    out.append(footer(ctx))
    return "".join(out)


def lay_timeline(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    steps = s.get("steps", [])[:6]
    n = len(steps)
    axis_y = 330
    out.append(rect(ctx, p(84), p(axis_y), p(1112), max(1, round(2 * ctx.S)), C["grid"]))
    seg = 1112 / n
    for i, st in enumerate(steps):
        cx = 84 + seg * i + 10
        d = 14
        out.append(f'<p:sp><p:nvSpPr><p:cNvPr id="{ctx.nid()}" name="node"/><p:cNvSpPr/>'
                   f'<p:nvPr/></p:nvSpPr><p:spPr><a:xfrm>'
                   f'<a:off x="{_emu(p(cx - d / 2))}" y="{_emu(p(axis_y - d / 2 + 1))}"/>'
                   f'<a:ext cx="{_emu(p(d))}" cy="{_emu(p(d))}"/></a:xfrm>'
                   f'<a:prstGeom prst="ellipse"><a:avLst/></a:prstGeom>'
                   f'<a:solidFill><a:srgbClr val="{C["accent"].lstrip("#")}"/></a:solidFill>'
                   f'<a:ln><a:noFill/></a:ln></p:spPr>'
                   f'<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>')
        out.append(text(ctx, p(cx - 6), p(axis_y - 66), p(seg - 30), p(24),
                        f"{i + 1:02d}", 12, C["accent"], bold=True, font="mono"))
        out.append(text(ctx, p(cx - 6), p(axis_y + 34), p(seg - 30), p(52),
                        st.get("label", ""), 14, C["ink"], bold=True, spacing=1.15))
        if st.get("desc"):
            out.append(text(ctx, p(cx - 6), p(axis_y + 96), p(seg - 30), p(140),
                            st["desc"], 11.5, C["muted"], spacing=1.3))
    out.append(footer(ctx))
    return "".join(out)


def lay_cards(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    cards = s.get("cards", [])[:6]
    n = len(cards)
    cols = 3 if n > 4 else (2 if n != 3 else 3)
    rows = -(-n // cols)
    gap = 20
    cw = (1152 - gap * (cols - 1)) / cols
    chh = (420 - gap * (rows - 1)) / rows
    for i, c in enumerate(cards):
        x = 64 + (i % cols) * (cw + gap)
        y = 196 + (i // cols) * (chh + gap)
        out.append(rect(ctx, p(x), p(y), p(cw), p(chh), C["paper_tint"]))
        out.append(text(ctx, p(x + 22), p(y + 24), p(cw - 44), p(30),
                        f"{i + 1:02d}", 11, C["accent"], bold=True, font="mono"))
        out.append(text(ctx, p(x + 22), p(y + 52), p(cw - 44), p(46),
                        c.get("title", ""), 15, C["ink"], bold=True, spacing=1.15))
        if c.get("desc"):
            out.append(text(ctx, p(x + 22), p(y + 52 + 46), p(cw - 44), p(chh - 130),
                            c["desc"], 12, C["muted"], spacing=1.3))
    out.append(footer(ctx))
    return "".join(out)


def lay_quote(ctx, s):
    p = ctx.px
    C = ctx.C
    out = [rect(ctx, 0, 0, ctx.W, ctx.H, C["ink"])]
    out.append(text(ctx, p(120), p(150), p(120), p(130), "“", 110,
                    C["accent"], bold=True, font="major"))
    out.append(text(ctx, p(120), p(268), p(1040), p(240), s.get("text", ""), 28,
                    C["paper"], font="major", italic=True, spacing=1.35))
    if s.get("attribution"):
        out.append(text(ctx, p(120), p(560), p(1000), p(30),
                        "— " + s["attribution"], 13,
                        theme_mod.blend(C["paper"], C["ink"], 0.4), font="mono"))
    out.append(footer(ctx, dark=True))
    return "".join(out)


def lay_image(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    y = 210
    for b in s.get("bullets", [])[:4]:
        out.append(text(ctx, p(64), p(y), p(20), p(30), "—", 15, C["accent"], bold=True))
        out.append(text(ctx, p(94), p(y), p(376), p(96), b, 14, C["ink"], spacing=1.3))
        y += 100
    src = s.get("src", "")
    base = os.path.dirname(os.path.abspath(ctx.deck.get("__path__", ".")))
    full = src if os.path.isabs(src) else os.path.join(base, src)
    if os.path.exists(full):
        out.append(image(ctx, p(524), p(190), p(692), p(430), full))
    else:
        out.append(rect(ctx, p(524), p(190), p(692), p(430), C["paper_tint"]))
        out.append(text(ctx, p(524), p(390), p(692), p(30), f"[image: {src}]", 12,
                        C["muted"], align="ctr", font="mono"))
    if s.get("caption"):
        out.append(text(ctx, p(524), p(634), p(692), p(24), s["caption"], 10.5,
                        C["muted"], font="mono"))
    out.append(footer(ctx))
    return "".join(out)


def lay_table(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    cols = s.get("columns", [])[:5]
    rows = s.get("rows", [])[:8]
    x0, w = 64, 1152
    cw = w / len(cols) if cols else w
    out.append(rect(ctx, p(x0), p(196), p(w), p(40), C["paper_tint"]))
    for j, cname in enumerate(cols):
        out.append(text(ctx, p(x0 + j * cw + 14), p(205), p(cw - 24), p(26),
                        str(cname), 12, C["ink"], bold=True, wrap=False))
    rh = min(48.0, 380 / max(len(rows), 1))
    y = 236
    for r in rows:
        for j, cell in enumerate(r[:len(cols)]):
            emph = j == 0
            out.append(text(ctx, p(x0 + j * cw + 14), p(y + (rh - 20) / 2),
                            p(cw - 24), p(24), str(cell), 12,
                            C["ink"] if emph else C["muted"], bold=emph, wrap=False))
        y += rh
        out.append(hairline(ctx, p(x0), p(y), p(w)))
    if s.get("takeaway"):
        out.append(text(ctx, p(64), p(min(y + 26, 630)), p(1152), p(44),
                        s["takeaway"], 14.5, C["ink"], bold=True))
    out.append(footer(ctx))
    return "".join(out)


def lay_bullets(ctx, s):
    p = ctx.px
    C = ctx.C
    head, _ = _kicker_title(ctx, s)
    out = [head]
    bl = s.get("bullets", [])[:5]
    y = 220
    step = min(88.0, 420 / max(len(bl), 1))
    for b in bl:
        out.append(text(ctx, p(64), p(y), p(24), p(34), "—", 16, C["accent"], bold=True))
        out.append(text(ctx, p(104), p(y), p(1050), p(step - 16), b, 16, C["ink"],
                        spacing=1.3))
        y += step
    out.append(footer(ctx))
    return "".join(out)


def lay_closing(ctx, s):
    p = ctx.px
    C = ctx.C
    out = [rect(ctx, 0, 0, ctx.W, ctx.H, C["ink"])]
    out.append(rect(ctx, p(64), p(96), p(88), p(9), C["accent"]))
    out.append(text(ctx, p(64), p(134), p(1000), p(90),
                    s.get("title", "Takeaways"), 34, C["paper"], bold=True,
                    font="major"))
    y = 268
    for i, t in enumerate(s.get("takeaways", [])[:3]):
        out.append(text(ctx, p(64), p(y), p(80), p(50), f"{i + 1:02d}", 22,
                        C["accent"], bold=True, font="mono"))
        out.append(text(ctx, p(160), p(y + 2), p(1020), p(80), t, 17, C["paper"],
                        spacing=1.3))
        y += 106
    if s.get("contact"):
        out.append(text(ctx, p(64), p(628), p(1000), p(24), s["contact"], 11,
                        theme_mod.blend(C["paper"], C["ink"], 0.45), font="mono"))
    out.append(footer(ctx, dark=True))
    return "".join(out)


LAYOUTS = {
    "cover": lay_cover, "section": lay_section, "kpis": lay_kpis,
    "chart": lay_chart, "chart-text": lay_chart_text, "charts-duo": lay_charts_duo,
    "compare": lay_compare, "timeline": lay_timeline, "cards": lay_cards,
    "quote": lay_quote, "image": lay_image, "table": lay_table,
    "bullets": lay_bullets, "closing": lay_closing,
}


# ---------------------------------------------------------------- packaging

SLIDE_TMPL = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              f'<p:sld xmlns:a="{NSA}" xmlns:r="{NSR}" xmlns:p="{NSP}">'
              '<p:cSld><p:spTree>'
              '<p:nvGrpSpPr><p:cNvPr id="1" name=""/><p:cNvGrpSpPr/><p:nvPr/></p:nvGrpSpPr>'
              '<p:grpSpPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="0" cy="0"/>'
              '<a:chOff x="0" y="0"/><a:chExt cx="0" cy="0"/></a:xfrm></p:grpSpPr>'
              '{shapes}'
              '</p:spTree></p:cSld>'
              '<p:clrMapOvr><a:masterClrMapping/></p:clrMapOvr></p:sld>')


def load_parts(path):
    z = zipfile.ZipFile(path)
    parts = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    z.close()
    return parts


def strip_slides(parts):
    """Remove all existing slides (and their notes) from a template package."""
    pres = parts["ppt/presentation.xml"].decode("utf-8")
    prels_name = "ppt/_rels/presentation.xml.rels"
    prels = parts[prels_name].decode("utf-8")
    kill_targets = []
    slide_rel_re = re.compile(
        r'<Relationship\b[^>]*Type="[^"]*relationships/slide"[^>]*/>')
    for m in slide_rel_re.finditer(prels):
        tm = re.search(r'Target="([^"]+)"', m.group(0))
        if tm:
            kill_targets.append("ppt/" + tm.group(1).lstrip("/").replace("../", ""))
    prels = slide_rel_re.sub("", prels)
    parts[prels_name] = prels.encode()
    pres = re.sub(r"<p:sldIdLst>.*?</p:sldIdLst>", "<p:sldIdLst></p:sldIdLst>",
                  pres, flags=re.S)
    if "<p:sldIdLst" not in pres:
        pres = pres.replace("</p:sldMasterIdLst>",
                            "</p:sldMasterIdLst><p:sldIdLst></p:sldIdLst>")
    parts["ppt/presentation.xml"] = pres.encode()
    doomed = set()
    for t in kill_targets:
        doomed.add(t)
        doomed.add(os.path.dirname(t) + "/_rels/" + os.path.basename(t) + ".rels")
    # notes slides hang off slides; drop them all in template mode
    for n in list(parts):
        if n.startswith("ppt/notesSlides/"):
            doomed.add(n)
    ct = parts["[Content_Types].xml"].decode("utf-8")
    for d in doomed:
        parts.pop(d, None)
        ct = re.sub(rf'<Override PartName="/{re.escape(d)}"[^>]*/>', "", ct)
    parts["[Content_Types].xml"] = ct.encode()
    return parts


def find_blank_layout(parts):
    """Pick the layout new slides will reference: blank if present, else the
    layout with the fewest placeholders."""
    best, best_n = None, 10 ** 9
    for n in sorted(k for k in parts if re.match(r"ppt/slideLayouts/slideLayout\d+\.xml", k)):
        xml = parts[n].decode("utf-8", "ignore")
        m = re.search(r"<p:sldLayout[^>]*\btype=\"(\w+)\"", xml)
        if m and m.group(1) == "blank":
            return n
        cnt = xml.count("<p:ph ") + xml.count("<p:ph/>")
        if cnt < best_n:
            best, best_n = n, cnt
    return best


def patch_theme_xml(parts, thm):
    """Scratch mode: write theme tokens into theme1.xml so PowerPoint theme
    colors/fonts match the deck (keeps the file theme-aware for later edits)."""
    name = "ppt/theme/theme1.xml"
    xml = parts[name].decode("utf-8")
    C = thm["colors"]

    def setclr(tag, hexv):
        nonlocal xml
        h = hexv.lstrip("#").upper()
        xml = re.sub(
            rf"(<a:{tag}>)<a:(?:srgbClr|sysClr)[^/>]*(?:/>|>.*?</a:(?:srgbClr|sysClr)>)(</a:{tag}>)",
            rf'\1<a:srgbClr val="{h}"/>\2', xml, flags=re.S)

    setclr("dk1", C["ink"])
    setclr("lt1", C["paper"])
    setclr("dk2", theme_mod.blend(C["ink"], C["paper"], 0.15))
    setclr("lt2", C["paper_tint"])
    setclr("accent1", C["accent"])
    setclr("accent2", C["accent2"])

    def setfont(scope, face):
        nonlocal xml
        xml = re.sub(rf'(<a:{scope}>\s*<a:latin typeface=")[^"]*(")',
                     rf"\g<1>{face}\g<2>", xml)

    setfont("majorFont", thm["fonts"]["heading"])
    setfont("minorFont", thm["fonts"]["body"])
    parts[name] = xml.encode()
    return parts


def build(deck, thm, template=None, out="deck.pptx"):
    if template:
        parts = load_parts(template)
        parts = strip_slides(parts)
        # canvas follows the template's slide size
        pres = ET.fromstring(parts["ppt/presentation.xml"])
        ssz = pres.find(f"{{{NSP}}}sldSz")
        if ssz is not None:
            thm = copy.deepcopy(thm)
            thm["canvas"] = {"w": round(int(ssz.get("cx")) / EMU),
                             "h": round(int(ssz.get("cy")) / EMU)}
    else:
        parts = load_parts(os.path.join(SKILL_ROOT, "assets", "base.pptx"))
        parts = patch_theme_xml(parts, thm)

    layout_part = find_blank_layout(parts)
    if not layout_part:
        sys.exit("template has no slide layouts — cannot inject slides")
    layout_rel = "../slideLayouts/" + os.path.basename(layout_part)

    slides = deck["slides"]
    total = len(slides)
    ct = parts["[Content_Types].xml"].decode("utf-8")
    prels = parts["ppt/_rels/presentation.xml.rels"].decode("utf-8")
    pres = parts["ppt/presentation.xml"].decode("utf-8")
    maxrid = max(int(m) for m in re.findall(r'Id="rId(\d+)"', prels))
    sld_entries = []
    exts_added = set()

    for i, s in enumerate(slides):
        lname = s.get("layout")
        if lname not in LAYOUTS:
            sys.exit(f"slide {i + 1}: unknown layout {lname!r} "
                     f"(known: {', '.join(LAYOUTS)})")
        ctx = Ctx(deck, thm, i + 1, total)
        shapes = LAYOUTS[lname](ctx, s)
        sxml = SLIDE_TMPL.format(shapes=shapes)
        sname = f"ppt/slides/slide{i + 1}.xml"
        parts[sname] = sxml.encode()
        rels = [f'<Relationship Id="rId1" Type="{REL_LAYOUT}" Target="{layout_rel}"/>']
        for rid, rtype, target in ctx.rels:
            rels.append(f'<Relationship Id="{rid}" Type="{rtype}" Target="{target}"/>')
        parts[f"ppt/slides/_rels/slide{i + 1}.xml.rels"] = (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(rels) + "</Relationships>").encode()
        for zname, ext, data in ctx.media:
            parts[zname] = data
            if ext not in exts_added and f'Extension="{ext}"' not in ct:
                ct = ct.replace("</Types>",
                                f'<Default Extension="{ext}" ContentType="image/{ext}"/></Types>')
                exts_added.add(ext)
        ct = ct.replace("</Types>",
                        f'<Override PartName="/{sname}" ContentType="{CT_SLIDE}"/></Types>')
        maxrid += 1
        prels = prels.replace("</Relationships>",
                              f'<Relationship Id="rId{maxrid}" Type="{REL_SLIDE}" '
                              f'Target="slides/slide{i + 1}.xml"/></Relationships>')
        sld_entries.append(f'<p:sldId id="{256 + i}" r:id="rId{maxrid}"/>')

    if "<p:sldIdLst" in pres:
        pres = re.sub(r"<p:sldIdLst\s*/>", "<p:sldIdLst></p:sldIdLst>", pres)
        pres = re.sub(r"(<p:sldIdLst>).*?(</p:sldIdLst>)",
                      lambda m: m.group(1) + "".join(sld_entries) + m.group(2),
                      pres, flags=re.S)
    else:
        pres = pres.replace("</p:sldMasterIdLst>",
                            "</p:sldMasterIdLst><p:sldIdLst>"
                            + "".join(sld_entries) + "</p:sldIdLst>")
    parts["[Content_Types].xml"] = ct.encode()
    parts["ppt/_rels/presentation.xml.rels"] = prels.encode()
    parts["ppt/presentation.xml"] = pres.encode()

    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for n, d in parts.items():
            z.writestr(n, d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--theme", default="boardroom",
                    help="preset name or theme.json path")
    ap.add_argument("--template", help=".pptx template to inject slides into")
    ap.add_argument("-o", "--out", default="deck.pptx")
    args = ap.parse_args()
    with open(args.deck) as f:
        deck = json.load(f)
    deck["__path__"] = os.path.abspath(args.deck)
    thm = theme_mod.load(args.theme)
    if deck.get("meta", {}).get("footer") and not thm["footer"]["text"]:
        thm["footer"]["text"] = deck["meta"]["footer"]
    out = build(deck, thm, template=args.template, out=args.out)
    n = len(deck["slides"])
    print(f"wrote {out}: {n} slides, theme={thm['name']}"
          + (f", template={args.template}" if args.template else ""))


if __name__ == "__main__":
    main()
