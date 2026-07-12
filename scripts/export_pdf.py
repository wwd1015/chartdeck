#!/usr/bin/env python3
"""Export the HTML deck to PDF using whatever renderer this machine has.

Preference order (all common on locked-down enterprise machines):
  1. Chrome / Edge / Chromium / Brave headless  --print-to-pdf  (pixel-identical
     to the HTML deck: 1 slide = 1 page at 13.333in x 7.5in)
  2. LibreOffice (soffice) converting the .pptx (pass --pptx)
Renderers that are found but fail fall through to the next option. If every
option fails or none exists, prints what was tried plus manual instructions
and exits 2. A failed run never touches an existing output PDF — success is
written to a temp file and moved into place.

Usage:
  python3 export_pdf.py index.html -o deck.pdf [--pptx deck.pptx]
"""
import argparse
import os
import platform
import shutil
import subprocess
import sys
import tempfile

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


def _tail(r, n=500):
    return ((r.stderr or "") or (r.stdout or "")).strip()[-n:]


# Once a run only succeeds with --no-sandbox, keep it for the rest of the
# process (snapshot.py loops over many slides — don't re-probe every time).
_STICKY_FLAGS = []


def chromium_flags():
    flags = ["--headless", "--disable-gpu"] + _STICKY_FLAGS
    # Chromium refuses to sandbox as root (containers, CI, cloud agents)
    if hasattr(os, "geteuid") and os.geteuid() == 0 and "--no-sandbox" not in flags:
        flags.append("--no-sandbox")
    return flags


def run_browser(browser, extra_args, outfile, timeout, min_size=1):
    """Run headless Chromium so that success means THIS invocation produced
    outfile (caller guarantees outfile does not pre-exist). The sandbox is
    unavailable in many containers even for non-root users (blocked user
    namespaces), which only shows up as a failed run — so retry once with
    --no-sandbox. Returns (ok, error_text)."""
    first = chromium_flags()
    plans = [first]
    if "--no-sandbox" not in first:
        plans.append(first + ["--no-sandbox"])
    err = ""
    for flags in plans:
        try:
            r = subprocess.run([browser, *flags, *extra_args],
                               capture_output=True, text=True, timeout=timeout)
            err = _tail(r) or f"rc={r.returncode}, no output"
        except subprocess.TimeoutExpired:
            err = f"timed out after {timeout}s"
        if os.path.exists(outfile) and os.path.getsize(outfile) >= min_size:
            if "--no-sandbox" in flags and "--no-sandbox" not in _STICKY_FLAGS:
                _STICKY_FLAGS.append("--no-sandbox")
            return True, ""
    return False, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("html")
    ap.add_argument("-o", "--out", default="deck.pdf")
    ap.add_argument("--pptx", help="fallback source for soffice conversion")
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    attempts = []  # (renderer, error) — for the final report

    browser = find_browser()
    if browser:
        name = os.path.basename(browser)
        tmp = out + ".tmp.pdf"
        if os.path.exists(tmp):
            os.remove(tmp)
        ok, err = run_browser(
            browser,
            ["--no-pdf-header-footer", f"--print-to-pdf={tmp}",
             "--virtual-time-budget=8000",
             "file://" + os.path.abspath(args.html)],
            tmp, timeout=120, min_size=1000)
        if ok:
            os.replace(tmp, out)
            print(f"wrote {args.out} via {name}")
            return
        if os.path.exists(tmp):
            os.remove(tmp)
        attempts.append((name, err))
        print(f"{name} export failed: {err}\n— trying fallbacks", file=sys.stderr)

    soffice = find_soffice()
    if soffice and args.pptx:
        # fresh temp outdir: file existence can only mean "produced now"
        with tempfile.TemporaryDirectory(dir=os.path.dirname(out) or ".") as td:
            try:
                r = subprocess.run([soffice, "--headless", "--convert-to", "pdf",
                                    "--outdir", td, args.pptx],
                                   capture_output=True, text=True, timeout=180)
                err = _tail(r) or f"rc={r.returncode}, no output"
            except subprocess.TimeoutExpired:
                err = "timed out after 180s"
            produced = os.path.join(
                td, os.path.splitext(os.path.basename(args.pptx))[0] + ".pdf")
            if os.path.exists(produced) and os.path.getsize(produced) > 1000:
                os.replace(produced, out)
                print(f"wrote {args.out} via LibreOffice (from pptx)")
                return
        attempts.append(("LibreOffice", err))
        print(f"LibreOffice export failed: {err}", file=sys.stderr)
    elif soffice:
        attempts.append(("LibreOffice", "installed but not tried — pass "
                         "--pptx deck.pptx to enable this fallback"))

    lines = (["PDF export failed. Tried:"]
             + [f"  - {name}: {err}" for name, err in attempts]
             if attempts else
             ["No Chrome/Edge/Chromium and no LibreOffice found."])
    lines += ["Manual options:",
              f"  1. Open {args.html} in any browser and press P, then print to PDF",
              "     (page size is preset to 13.333x7.5in, margins 0)",
              "  2. Open the .pptx in PowerPoint and File > Export > PDF"]
    print("\n".join(lines), file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
