#!/usr/bin/env python3
"""Screenshot every slide of an HTML deck for visual QA. Requires a Chromium
browser (same detection as export_pdf.py). Writes qa/slide-NN.png next to the
deck, plus qa/contact-sheet.png if Pillow is available.

Exits nonzero if ANY requested slide fails to capture — this script is the
visual-QA gate, so a partial run must not read as a pass. Stale PNGs (slides
and contact sheet) from previous runs are removed first so they cannot mask a
failed capture.

Usage:
  python3 snapshot.py index.html [--slides 1,4,7] [--outdir qa]
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from export_pdf import find_browser, run_browser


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
    sheet_path = os.path.join(args.outdir, "contact-sheet.png")
    if os.path.exists(sheet_path):
        os.remove(sheet_path)  # a stale sheet must not outlive a failed run
    url = "file://" + os.path.abspath(args.html)
    shots, failed = [], []
    last_err = ""
    for i in idxs:
        out = os.path.join(args.outdir, f"slide-{i:02d}.png")
        if os.path.exists(out):
            os.remove(out)  # a stale shot must not mask a failed capture
        ok, err = run_browser(browser,
                              ["--hide-scrollbars", f"--screenshot={out}",
                               "--window-size=1280,720", f"{url}?slide={i}"],
                              out, timeout=60)
        if ok:
            shots.append(out)
            print(out)
        else:
            failed.append(i)
            last_err = err
    try:
        from PIL import Image
        cols = 4
        rows = -(-len(shots) // cols)
        tw, th = 480, 270
        if shots:
            sheet = Image.new("RGB", (cols * tw, rows * th), "#222")
            for j, s in enumerate(shots):
                im = Image.open(s).resize((tw, th))
                sheet.paste(im, ((j % cols) * tw, (j // cols) * th))
            sheet.save(sheet_path)
            print(sheet_path)
    except ImportError:
        pass
    if failed:
        sys.exit(f"failed to capture slide(s) {', '.join(map(str, failed))} "
                 f"({len(shots)}/{len(idxs)} captured) via {browser}; "
                 f"last browser stderr:\n{last_err}")


if __name__ == "__main__":
    main()
