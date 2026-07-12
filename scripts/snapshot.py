#!/usr/bin/env python3
"""Screenshot every slide of an HTML deck for visual QA. Requires a Chromium
browser (same detection as export_pdf.py). Writes qa/slide-NN.png next to the
deck, plus qa/contact-sheet.png if Pillow is available.

Usage:
  python3 snapshot.py index.html [--slides 1,4,7] [--outdir qa]
"""
import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export_pdf import chromium_flags, find_browser


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("--slides", help="comma list, default: all")
    ap.add_argument("--outdir", default="qa")
    args = ap.parse_args()

    browser = find_browser()
    if not browser:
        sys.exit("no Chromium-family browser found; open the HTML manually to QA")

    with open(args.html) as f:
        n = f.read().count('class="slide')
    idxs = ([int(x) for x in args.slides.split(",")] if args.slides
            else list(range(1, n + 1)))
    os.makedirs(args.outdir, exist_ok=True)
    url = "file://" + os.path.abspath(args.html)
    shots = []
    last_err = ""
    for i in idxs:
        out = os.path.join(args.outdir, f"slide-{i:02d}.png")
        if os.path.exists(out):
            os.remove(out)  # a stale shot must not mask a failed capture
        r = subprocess.run([browser, *chromium_flags(), "--hide-scrollbars",
                            f"--screenshot={out}", "--window-size=1280,720",
                            f"{url}?slide={i}"],
                           capture_output=True, text=True, timeout=60)
        if os.path.exists(out):
            shots.append(out)
            print(out)
        else:
            last_err = (r.stderr or "").strip()[-400:]
    if not shots:
        sys.exit(f"no screenshots produced by {browser}; last browser stderr:\n"
                 f"{last_err}")
    if len(shots) < len(idxs):
        print(f"warning: captured {len(shots)}/{len(idxs)} slides; "
              f"last browser stderr:\n{last_err}", file=sys.stderr)
    try:
        from PIL import Image
        cols = 4
        rows = -(-len(shots) // cols)
        tw, th = 480, 270
        sheet = Image.new("RGB", (cols * tw, rows * th), "#222")
        for j, s in enumerate(shots):
            im = Image.open(s).resize((tw, th))
            sheet.paste(im, ((j % cols) * tw, (j // cols) * th))
        cs = os.path.join(args.outdir, "contact-sheet.png")
        sheet.save(cs)
        print(cs)
    except ImportError:
        pass


if __name__ == "__main__":
    main()
