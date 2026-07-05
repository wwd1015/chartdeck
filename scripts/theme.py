#!/usr/bin/env python3
"""Theme tokens: presets + loading + color math. Stdlib only.

A theme is the single bridge between all three output formats. Both builders
(build_html.py, build_pptx.py) consume the same theme dict, so fonts, colors,
and the footer line stay identical across pptx / html / pdf.
"""
import json
import os

# Font stacks use only fonts preinstalled on Windows + macOS (enterprise-safe, no CDN).
PRESETS = {
    # Confident consulting deck. Default when the user has no template and no opinion.
    "boardroom": {
        "fonts": {"heading": "Helvetica Neue", "body": "Helvetica Neue", "mono": "Consolas",
                  "heading_stack": "'Helvetica Neue', 'Segoe UI', Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "body_stack": "'Helvetica Neue', 'Segoe UI', Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "mono_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "heading_weight": 700},
        "colors": {"ink": "#1A2733", "paper": "#FFFFFF", "paper_tint": "#F2F4F6",
                   "accent": "#1F6FEB", "accent2": "#D97706", "muted": "#7A8794",
                   "grid": "#DFE4E9"},
    },
    # Warm magazine: serif display, warm paper. Human topics, stories, culture.
    "editorial": {
        "fonts": {"heading": "Georgia", "body": "Helvetica Neue", "mono": "Consolas",
                  "heading_stack": "Georgia, 'Times New Roman', 'Songti SC', SimSun, serif",
                  "body_stack": "'Helvetica Neue', 'Segoe UI', Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "mono_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "heading_weight": 400},
        "colors": {"ink": "#1C1917", "paper": "#FAF8F5", "paper_tint": "#F1EDE6",
                   "accent": "#B45309", "accent2": "#1E5F8A", "muted": "#8A8177",
                   "grid": "#E2DCD2"},
    },
    # Swiss International: one accent, extreme size contrast, pure geometry.
    "swiss": {
        "fonts": {"heading": "Helvetica Neue", "body": "Helvetica Neue", "mono": "Consolas",
                  "heading_stack": "'Helvetica Neue', Helvetica, Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "body_stack": "'Helvetica Neue', Helvetica, Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "mono_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "heading_weight": 300},
        "colors": {"ink": "#111111", "paper": "#FFFFFF", "paper_tint": "#F4F4F4",
                   "accent": "#002FA7", "accent2": "#111111", "muted": "#8C8C8C",
                   "grid": "#E3E3E3"},
    },
    # Dark engineering deck: dark canvas, mono headings. Tech/infra/data topics.
    "terminal": {
        "fonts": {"heading": "Consolas", "body": "Helvetica Neue", "mono": "Consolas",
                  "heading_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "body_stack": "'Helvetica Neue', 'Segoe UI', Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "mono_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "heading_weight": 700},
        "colors": {"ink": "#E6EDF3", "paper": "#0D1117", "paper_tint": "#161B22",
                   "accent": "#58A6FF", "accent2": "#3FB950", "muted": "#7D8590",
                   "grid": "#30363D"},
    },
    # Warm minimal: gallery / design / creative topics.
    "dune": {
        "fonts": {"heading": "Georgia", "body": "Helvetica Neue", "mono": "Consolas",
                  "heading_stack": "Georgia, 'Times New Roman', 'Songti SC', serif",
                  "body_stack": "'Helvetica Neue', 'Segoe UI', Arial, 'PingFang SC', 'Microsoft YaHei UI', sans-serif",
                  "mono_stack": "Consolas, Menlo, 'Courier New', monospace",
                  "heading_weight": 400},
        "colors": {"ink": "#3A3226", "paper": "#F5EFE6", "paper_tint": "#ECE3D4",
                   "accent": "#C2410C", "accent2": "#4A6C6F", "muted": "#948A78",
                   "grid": "#DDD3C2"},
    },
}

DEFAULTS = {
    "name": "boardroom",
    "canvas": {"w": 1280, "h": 720},
    "footer": {"text": "", "show_number": True, "geometry": None},
    "source_template": None,
}


def blend(hex1, hex2, t):
    """Blend two #RRGGBB colors; t=0 -> hex1, t=1 -> hex2."""
    a = [int(hex1.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(hex2.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(x + (y - x) * t):02X}" for x, y in zip(a, b))


def luminance(hexc):
    r, g, b = (int(hexc.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def load(path_or_name):
    """Load a theme from a preset name or a theme.json path; fill defaults."""
    if path_or_name in PRESETS:
        t = json.loads(json.dumps(DEFAULTS))
        t.update(json.loads(json.dumps(PRESETS[path_or_name])))
        t["name"] = path_or_name
        return t
    if not os.path.exists(path_or_name):
        raise SystemExit(f"theme not found: {path_or_name!r} "
                         f"(presets: {', '.join(PRESETS)})")
    with open(path_or_name) as f:
        user = json.load(f)
    base = json.loads(json.dumps(DEFAULTS))
    preset = PRESETS.get(user.get("name", ""), PRESETS["boardroom"])
    base.update(json.loads(json.dumps(preset)))
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            base[k].update(v)
        else:
            base[k] = v
    return base


def chart_colors(theme):
    """The color dict charts.py expects."""
    c = theme["colors"]
    return {"accent": c["accent"], "accent2": c["accent2"], "ink": c["ink"],
            "paper": c["paper"], "muted": c["muted"], "grid": c["grid"]}
