#!/usr/bin/env python3
"""Export the HTML deck to PDF using whatever renderer this machine has.

Preference order (all common on locked-down enterprise machines):
  1. Chrome / Edge / Chromium / Brave headless  --print-to-pdf  (pixel-identical
     to the HTML deck: 1 slide = 1 page at 13.333in x 7.5in)
  2. LibreOffice (soffice) converting the .pptx (pass --pptx)
If neither exists, prints manual instructions and exits 2.

Usage:
  python3 export_pdf.py index.html -o deck.pdf [--pptx deck.pptx]
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys

CHROMIUMS_MAC = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "/Applications/Brave Browser.app/Contents/MacOS/Brave Browser",
]
CHROMIUMS_WIN = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
]
CHROMIUMS_PATH = ["google-chrome", "chromium", "chromium-browser", "msedge", "brave-browser"]


def find_browser():
    env = os.environ.get("CHARTDECK_BROWSER")
    if env and os.path.exists(env):
        return env
    cands = CHROMIUMS_MAC if platform.system() == "Darwin" else (
        CHROMIUMS_WIN if platform.system() == "Windows" else [])
    for c in cands:
        if os.path.exists(c):
            return c
    for c in CHROMIUMS_PATH:
        p = shutil.which(c)
        if p:
            return p
    return None


def find_soffice():
    for c in ("soffice", "libreoffice"):
        p = shutil.which(c)
        if p:
            return p
    mac = "/Applications/LibreOffice.app/Contents/MacOS/soffice"
    if os.path.exists(mac):
        return mac
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("-o", "--out", default="deck.pdf")
    ap.add_argument("--pptx", help="fallback source for soffice conversion")
    args = ap.parse_args()

    browser = find_browser()
    if browser:
        url = "file://" + os.path.abspath(args.html)
        out = os.path.abspath(args.out)
        cmd = [browser, "--headless", "--disable-gpu", "--no-pdf-header-footer",
               f"--print-to-pdf={out}", "--virtual-time-budget=8000", url]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if os.path.exists(out) and os.path.getsize(out) > 1000:
            print(f"wrote {args.out} via {os.path.basename(browser)}")
            return
        print(r.stderr[-800:], file=sys.stderr)
        sys.exit(f"browser export failed (rc={r.returncode})")

    soffice = find_soffice()
    if soffice and args.pptx:
        outdir = os.path.dirname(os.path.abspath(args.out)) or "."
        subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                        "--outdir", outdir, args.pptx], check=True, timeout=180)
        produced = os.path.join(outdir, os.path.splitext(os.path.basename(args.pptx))[0] + ".pdf")
        if produced != os.path.abspath(args.out) and os.path.exists(produced):
            os.replace(produced, args.out)
        print(f"wrote {args.out} via LibreOffice (from pptx)")
        return

    print("No Chrome/Edge/Chromium and no LibreOffice found.\n"
          "Manual options:\n"
          f"  1. Open {args.html} in any browser and press P, then print to PDF\n"
          "     (page size is preset to 13.333x7.5in, margins 0)\n"
          "  2. Open the .pptx in PowerPoint and File > Export > PDF",
          file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
