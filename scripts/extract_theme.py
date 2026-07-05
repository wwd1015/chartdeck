#!/usr/bin/env python3
"""Extract a chartdeck theme.json from an existing .pptx template. Stdlib only.

Reads:
  ppt/theme/theme1.xml          -> color scheme (dk1/lt1/accent1-6) + font scheme
  ppt/presentation.xml          -> slide size (canvas aspect)
  ppt/slideMasters/*.xml        -> footer / slide-number / date placeholder
                                   geometry + literal footer text if present
  docProps/app.xml + slides     -> footer text found on actual slides (fallback)

Usage:
  python3 extract_theme.py template.pptx [-o theme.json]

The emitted theme.json feeds BOTH build_html.py and build_pptx.py, which is how
one template's fonts/colors/footer are mimicked across pptx, html and pdf.
"""
import argparse
import json
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"

# HTML fallback stacks for common Office fonts, keyed lowercase.
STACKS = {
    "calibri": "Calibri, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
    "calibri light": "'Calibri Light', Calibri, 'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
    "arial": "Arial, 'Helvetica Neue', Helvetica, sans-serif",
    "helvetica": "Helvetica, 'Helvetica Neue', Arial, sans-serif",
    "helvetica neue": "'Helvetica Neue', Helvetica, Arial, sans-serif",
    "segoe ui": "'Segoe UI', 'Helvetica Neue', Arial, sans-serif",
    "georgia": "Georgia, 'Times New Roman', serif",
    "times new roman": "'Times New Roman', Times, Georgia, serif",
    "garamond": "Garamond, Georgia, 'Times New Roman', serif",
    "cambria": "Cambria, Georgia, 'Times New Roman', serif",
    "verdana": "Verdana, Geneva, Arial, sans-serif",
    "tahoma": "Tahoma, Verdana, Arial, sans-serif",
    "trebuchet ms": "'Trebuchet MS', 'Segoe UI', Arial, sans-serif",
    "consolas": "Consolas, Menlo, 'Courier New', monospace",
    "courier new": "'Courier New', Courier, monospace",
    "aptos": "Aptos, 'Segoe UI', Calibri, 'Helvetica Neue', Arial, sans-serif",
    "aptos display": "'Aptos Display', Aptos, 'Segoe UI', Calibri, Arial, sans-serif",
    "microsoft yahei": "'Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC', sans-serif",
    "microsoft yahei ui": "'Microsoft YaHei UI', 'Microsoft YaHei', 'PingFang SC', sans-serif",
    "pingfang sc": "'PingFang SC', 'Microsoft YaHei UI', 'Noto Sans SC', sans-serif",
}


def stack_for(font, ea=""):
    base = STACKS.get(font.lower(), f"'{font}', 'Segoe UI', 'Helvetica Neue', Arial, sans-serif")
    if ea and ea.lower() not in base.lower():
        # insert EA face before the generic family
        parts = base.rsplit(",", 1)
        base = f"{parts[0]}, '{ea}',{parts[1]}"
    return base


def blend(hex1, hex2, t):
    a = [int(hex1.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex2.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def srgb(el):
    """Resolve an <a:dk1>-style scheme color element to #RRGGBB."""
    child = el[0]
    v = child.get("lastClr") or child.get("val") or "000000"
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", v):
        v = {"window": "FFFFFF", "windowText": "000000"}.get(v, "000000")
    return "#" + v.upper()


def extract(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()

    theme_part = next((n for n in sorted(names) if re.match(r"ppt/theme/theme\d+\.xml", n)), None)
    if not theme_part:
        sys.exit("no theme part found — is this a .pptx?")
    t = ET.fromstring(z.read(theme_part))

    scheme = {c.tag.split("}")[1]: srgb(c) for c in t.find(f".//{A}clrScheme")}
    fs = t.find(f".//{A}fontScheme")
    fonts = {}
    for grp, key in ((f"{A}majorFont", "heading"), (f"{A}minorFont", "body")):
        g = fs.find(grp)
        latin = g.find(f"{A}latin").get("typeface") or "Calibri"
        ea_el = g.find(f"{A}ea")
        ea = ea_el.get("typeface") if ea_el is not None else ""
        fonts[key] = latin
        fonts[key + "_ea"] = ea

    ink = scheme.get("dk1", "#000000")
    paper = scheme.get("lt1", "#FFFFFF")
    accent = scheme.get("accent1", "#1F6FEB")
    accent2 = scheme.get("accent2", "#D97706")

    # slide size
    pres = ET.fromstring(z.read("ppt/presentation.xml"))
    ssz = pres.find(f"{P}sldSz")
    w_emu = int(ssz.get("cx")) if ssz is not None else 12192000
    h_emu = int(ssz.get("cy")) if ssz is not None else 6858000

    # footer placeholders: prefer master, fall back to any slide's ftr text
    footer_text, footer_geo, show_number = "", None, False
    for mp in sorted(n for n in names if re.match(r"ppt/slideMasters/slideMaster\d+\.xml", n)):
        m = ET.fromstring(z.read(mp))
        for sp in m.iter(f"{P}sp"):
            ph = sp.find(f"./{P}nvSpPr/{P}nvPr/{P}ph")
            if ph is None:
                continue
            kind = ph.get("type")
            if kind == "ftr":
                off = sp.find(f".//{A}off")
                ext = sp.find(f".//{A}ext")
                if off is not None and ext is not None:
                    footer_geo = {"x": int(off.get("x")), "y": int(off.get("y")),
                                  "cx": int(ext.get("cx")), "cy": int(ext.get("cy"))}
                txt = "".join(e.text or "" for e in sp.iter(f"{A}t")).strip()
                if txt:
                    footer_text = txt
            elif kind == "sldNum":
                show_number = True
    if not footer_text:
        for sp_name in sorted(n for n in names if re.match(r"ppt/slides/slide\d+\.xml", n))[:8]:
            s = ET.fromstring(z.read(sp_name))
            for sp in s.iter(f"{P}sp"):
                ph = sp.find(f"./{P}nvSpPr/{P}nvPr/{P}ph")
                if ph is not None and ph.get("type") == "ftr":
                    txt = "".join(e.text or "" for e in sp.iter(f"{A}t")).strip()
                    if txt:
                        footer_text = txt
                        break
            if footer_text:
                break

    heading_ea = fonts.get("heading_ea", "")
    body_ea = fonts.get("body_ea", "")
    theme = {
        "name": "extracted",
        "canvas": {"w": round(w_emu / 9525), "h": round(h_emu / 9525)},
        "fonts": {
            "heading": fonts["heading"], "body": fonts["body"], "mono": "Consolas",
            "heading_ea": heading_ea, "body_ea": body_ea,
            "heading_stack": stack_for(fonts["heading"], heading_ea),
            "body_stack": stack_for(fonts["body"], body_ea),
            "mono_stack": STACKS["consolas"],
            "heading_weight": 600,
        },
        "colors": {
            "ink": ink, "paper": paper,
            "paper_tint": blend(paper, ink, 0.05),
            "accent": accent, "accent2": accent2,
            "muted": blend(ink, paper, 0.45),
            "grid": blend(ink, paper, 0.85),
        },
        "footer": {"text": footer_text, "show_number": True,
                   "geometry": footer_geo},
        "source_template": path,
    }
    return theme, scheme


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pptx")
    ap.add_argument("-o", "--out", default="theme.json")
    args = ap.parse_args()
    theme, scheme = extract(args.pptx)
    with open(args.out, "w") as f:
        json.dump(theme, f, indent=2, ensure_ascii=False)
    print(f"theme.json written to {args.out}")
    print(f"  heading font : {theme['fonts']['heading']}"
          + (f" (EA: {theme['fonts']['heading_ea']})" if theme['fonts']['heading_ea'] else ""))
    print(f"  body font    : {theme['fonts']['body']}"
          + (f" (EA: {theme['fonts']['body_ea']})" if theme['fonts']['body_ea'] else ""))
    print(f"  ink/paper    : {theme['colors']['ink']} on {theme['colors']['paper']}")
    print(f"  accent       : {theme['colors']['accent']}  accent2: {theme['colors']['accent2']}")
    print(f"  full scheme  : {scheme}")
    print(f"  canvas       : {theme['canvas']['w']}x{theme['canvas']['h']}px")
    print(f"  footer       : {theme['footer']['text']!r} geometry={'yes' if theme['footer']['geometry'] else 'default'}")
    print("Review accent/ink — if the template uses accent3-6 as its real brand color, "
          "edit theme.json accordingly.")


if __name__ == "__main__":
    main()
