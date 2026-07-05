#!/usr/bin/env python3
"""Build a single-file HTML deck from deck.json + theme.json. Stdlib only.

The HTML mirrors build_pptx.py geometry: every slide is a fixed 1280x720
design canvas, scaled to the window on screen and mapped 1:1 onto a
13.333in x 7.5in page for print/PDF (96dpi => identical pixels). Charts are
inline SVG from the same chart specs the pptx renderer uses, so all three
formats stay consistent.

No CDN, no webfonts, no external JS — safe for offline/enterprise machines.

Usage:
  python3 build_html.py deck.json --theme theme.json -o index.html
Keys in the browser: arrows/space/wheel = navigate, ESC = index, N = notes,
P = print view (then Cmd/Ctrl-P for PDF).
"""
import argparse
import html
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import charts
import theme as theme_mod

E = lambda s: html.escape(str(s), quote=True)


def svg_chart(spec, thm, w, h):
    return charts.to_svg(spec, w, h, theme_mod.chart_colors(thm),
                         thm["fonts"]["body_stack"].replace('"', "'"))


# -------------------------------------------------------------------- layouts

def head_block(s, title_tag="h2"):
    k = f'<div class="kicker">{E(s["kicker"])}</div>' if s.get("kicker") else ""
    return f'<header>{k}<{title_tag}>{E(s.get("title", ""))}</{title_tag}></header>'


def lay_cover(s, thm, ctx):
    sub = f'<p class="subtitle">{E(s["subtitle"])}</p>' if s.get("subtitle") else ""
    meta = " · ".join(x for x in (s.get("author"), s.get("date"), s.get("meta")) if x)
    metah = f'<div class="meta mono">{E(meta)}</div>' if meta else ""
    return (f'<div class="accent-bar"></div><h1>{E(s.get("title", ""))}</h1>'
            f'{sub}{metah}')


def lay_section(s, thm, ctx):
    n = s.get("n") or f"{ctx['idx']:02d}"
    blurb = f'<p class="blurb">{E(s["blurb"])}</p>' if s.get("blurb") else ""
    return (f'<div class="sec-n mono">{E(n)}</div>'
            f'<h2 class="sec-title">{E(s.get("title", ""))}</h2>{blurb}')


def lay_kpis(s, thm, ctx):
    cells = []
    for it in s.get("items", [])[:4]:
        note = f'<div class="kpi-note">{E(it["note"])}</div>' if it.get("note") else ""
        cells.append(f'<div class="kpi"><div class="kpi-value">{E(it.get("value", ""))}</div>'
                     f'<div class="kpi-label">{E(it.get("label", ""))}</div>{note}</div>')
    return (head_block(s) + f'<div class="kpi-row n{len(cells)}">'
            + "".join(cells) + "</div>" + takeaway_band(s))


def takeaway_band(s):
    """Takeaway (bold, left) and source (mono, right) share one bottom band."""
    tk, src = s.get("takeaway"), s.get("source")
    if not tk and not src:
        return ""
    left = f'<span class="tk-body">{E(tk)}</span>' if tk else "<span></span>"
    right = (f'<span class="source-inline mono">Source: {E(src)}</span>'
             if src else "")
    return f'<div class="takeaway">{left}{right}</div>'


def lay_chart(s, thm, ctx):
    h = 395 if s.get("takeaway") or s.get("source") else 410
    fig = svg_chart(s["chart"], thm, 1112, h)
    return head_block(s) + f'<figure class="chart-hero">{fig}</figure>' + takeaway_band(s)


def lay_chart_text(s, thm, ctx):
    fig = svg_chart(s["chart"], thm, 706, 430)
    bl = "".join(f'<li>{E(b)}</li>' for b in s.get("bullets", [])[:4])
    src = (f'<div class="source mono">Source: {E(s["source"])}</div>'
           if s.get("source") else "")
    return (head_block(s) + f'<div class="split"><ul class="dashes">{bl}</ul>'
            f'<figure>{fig}{src}</figure></div>')


def lay_charts_duo(s, thm, ctx):
    cols = []
    for c in s.get("charts", [])[:2]:
        t = f'<div class="mini-title">{E(c["title"])}</div>' if c.get("title") else ""
        cols.append(f'<div class="duo-cell">{t}<figure>'
                    + svg_chart(c["chart"], thm, 516, 340) + "</figure></div>")
    return head_block(s) + f'<div class="duo">{"".join(cols)}</div>' + takeaway_band(s)


def lay_compare(s, thm, ctx):
    sides = []
    for i, side in enumerate((s.get("left", {}), s.get("right", {}))):
        items = "".join(f"<li>{E(it)}</li>" for it in side.get("items", [])[:4])
        cls = "after" if i else "before"
        sides.append(f'<div class="cmp {cls}"><div class="chip mono">'
                     f'{E(str(side.get("label", "")).upper())}</div><ul>{items}</ul></div>')
    return head_block(s) + f'<div class="compare">{"".join(sides)}</div>'


def lay_timeline(s, thm, ctx):
    steps = s.get("steps", [])[:6]
    cells = []
    for i, st in enumerate(steps):
        d = f'<div class="tl-desc">{E(st["desc"])}</div>' if st.get("desc") else ""
        cells.append(f'<div class="tl-step"><div class="tl-n mono">{i + 1:02d}</div>'
                     f'<div class="tl-dot"></div>'
                     f'<div class="tl-label">{E(st.get("label", ""))}</div>{d}</div>')
    return (head_block(s)
            + f'<div class="timeline n{len(steps)}"><div class="tl-axis"></div>'
            + "".join(cells) + "</div>")


def lay_cards(s, thm, ctx):
    cards = s.get("cards", [])[:6]
    n = len(cards)
    cols = 3 if n > 4 or n == 3 else 2
    cells = []
    for i, c in enumerate(cards):
        d = f'<p>{E(c["desc"])}</p>' if c.get("desc") else ""
        cells.append(f'<div class="card"><div class="card-n mono">{i + 1:02d}</div>'
                     f'<h3>{E(c.get("title", ""))}</h3>{d}</div>')
    return (head_block(s) + f'<div class="cards" style="grid-template-columns:'
            f'repeat({cols},1fr)">' + "".join(cells) + "</div>")


def lay_quote(s, thm, ctx):
    att = (f'<div class="attribution mono">— {E(s["attribution"])}</div>'
           if s.get("attribution") else "")
    return (f'<div class="quote-mark">“</div>'
            f'<blockquote>{E(s.get("text", ""))}</blockquote>{att}')


def lay_image(s, thm, ctx):
    bl = "".join(f"<li>{E(b)}</li>" for b in s.get("bullets", [])[:4])
    src = s.get("src", "")
    cap = f'<figcaption class="mono">{E(s["caption"])}</figcaption>' if s.get("caption") else ""
    base = ctx.get("deck_dir", ".")
    full = src if os.path.isabs(src) else os.path.join(base, src)
    if os.path.exists(full):
        img = f'<img src="{E(src)}" alt="{E(s.get("caption", s.get("title", "")))}">'
    else:
        img = f'<div class="img-placeholder mono">[image: {E(src)}]</div>'
    return (head_block(s) + f'<div class="split"><ul class="dashes">{bl}</ul>'
            f'<figure class="imgfig">{img}{cap}</figure></div>')


def lay_table(s, thm, ctx):
    cols = s.get("columns", [])[:5]
    thead = "".join(f"<th>{E(c)}</th>" for c in cols)
    rows = []
    for r in s.get("rows", [])[:8]:
        cells = "".join(f'<td class="{"emph" if j == 0 else ""}">{E(c)}</td>'
                        for j, c in enumerate(r[:len(cols)]))
        rows.append(f"<tr>{cells}</tr>")
    return (head_block(s) + f'<table><thead><tr>{thead}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table>' + takeaway_band(s))


def lay_bullets(s, thm, ctx):
    bl = "".join(f"<li>{E(b)}</li>" for b in s.get("bullets", [])[:5])
    return head_block(s) + f'<ul class="dashes big">{bl}</ul>'


def lay_closing(s, thm, ctx):
    items = "".join(
        f'<div class="tk-row"><div class="tk-n mono">{i + 1:02d}</div>'
        f'<div class="tk-text">{E(t)}</div></div>'
        for i, t in enumerate(s.get("takeaways", [])[:3]))
    contact = (f'<div class="meta mono">{E(s["contact"])}</div>'
               if s.get("contact") else "")
    return (f'<div class="accent-bar"></div>'
            f'<h2 class="closing-title">{E(s.get("title", "Takeaways"))}</h2>'
            f'<div class="tk-list">{items}</div>{contact}')


LAYOUTS = {
    "cover": lay_cover, "section": lay_section, "kpis": lay_kpis,
    "chart": lay_chart, "chart-text": lay_chart_text, "charts-duo": lay_charts_duo,
    "compare": lay_compare, "timeline": lay_timeline, "cards": lay_cards,
    "quote": lay_quote, "image": lay_image, "table": lay_table,
    "bullets": lay_bullets, "closing": lay_closing,
}

DARK = {"cover", "section", "quote", "closing"}  # ink-canvas layouts

# ------------------------------------------------------------------ page shell

CSS = r"""
:root{
  --ink:%(ink)s; --paper:%(paper)s; --tint:%(paper_tint)s; --accent:%(accent)s;
  --accent2:%(accent2)s; --muted:%(muted)s; --grid:%(grid)s;
  --heading:%(heading_stack)s; --body:%(body_stack)s; --mono:%(mono_stack)s;
  --hw:%(heading_weight)s;
}
*{margin:0;padding:0;box-sizing:border-box}
html,body{height:100%%;background:#000}
body{font-family:var(--body);color:var(--ink)}
.mono{font-family:var(--mono)}
#stage{position:fixed;inset:0;display:flex;align-items:center;justify-content:center;background:#000}
.slide{width:1280px;height:720px;background:var(--paper);position:absolute;
  transform-origin:center center;display:none;overflow:hidden}
.slide.active{display:block}
.canvas{position:absolute;inset:0;padding:54px 64px 40px}
.slide.dark{background:var(--ink);color:var(--paper)}
.slide.dark .footerbar{color:color-mix(in srgb, var(--paper) 55%%, var(--ink))}
.footerbar{position:absolute;left:64px;right:64px;bottom:18px;display:flex;
  justify-content:space-between;font-family:var(--mono);font-size:12.5px;color:var(--muted)}
header .kicker{font-family:var(--mono);font-size:14.5px;font-weight:700;
  letter-spacing:.14em;color:var(--accent);text-transform:uppercase;margin-bottom:10px}
header h2{font-family:var(--heading);font-weight:calc(var(--hw) + 100);
  font-size:36px;line-height:1.14;max-width:1100px;letter-spacing:-.01em}
/* cover / closing */
.accent-bar{width:88px;height:9px;background:var(--accent);margin:152px 0 40px}
.slide[data-layout=closing] .accent-bar{margin:40px 0 34px}
h1{font-family:var(--heading);font-weight:calc(var(--hw) + 100);font-size:61px;
  line-height:1.12;max-width:1000px;letter-spacing:-.015em}
.subtitle{font-size:24px;line-height:1.4;color:color-mix(in srgb,var(--paper) 65%%,var(--ink));
  max-width:860px;margin-top:26px}
.slide .meta{position:absolute;left:64px;bottom:76px;font-size:14.5px;
  color:color-mix(in srgb,var(--paper) 55%%,var(--ink))}
/* section */
.sec-n{font-size:128px;font-weight:700;color:var(--accent);margin-top:70px;line-height:1}
.sec-title{font-family:var(--heading);font-weight:calc(var(--hw) + 100);
  font-size:48px;margin-top:66px;max-width:1000px;line-height:1.15}
.blurb{font-size:21px;line-height:1.45;margin-top:22px;max-width:840px;
  color:color-mix(in srgb,var(--paper) 65%%,var(--ink))}
/* kpis */
.kpi-row{display:grid;gap:24px;margin-top:38px}
.kpi-row.n2{grid-template-columns:1fr 1fr}.kpi-row.n3{grid-template-columns:1fr 1fr 1fr}
.kpi-row.n4{grid-template-columns:1fr 1fr 1fr 1fr}
.kpi{background:var(--tint);height:300px;padding:44px 24px 24px}
.kpi-value{font-family:var(--heading);font-size:59px;font-weight:calc(var(--hw) + 100);
  color:var(--accent);letter-spacing:-.01em;line-height:1}
.kpi-label{font-size:18.5px;font-weight:700;line-height:1.25;margin-top:26px}
.kpi-note{font-size:14.5px;color:var(--muted);line-height:1.3;margin-top:12px}
.takeaway{position:absolute;left:64px;right:64px;bottom:58px;border-top:1px solid var(--grid);
  padding-top:16px;display:flex;justify-content:space-between;align-items:baseline;gap:32px}
.takeaway .tk-body{font-size:18.5px;font-weight:700;line-height:1.3}
.takeaway .source-inline{font-size:11.5px;color:var(--muted);white-space:nowrap;flex-shrink:0}
/* chart layouts */
.chart-hero{position:absolute;left:84px;right:84px;top:190px;height:410px}
.chart-hero svg{width:100%%;height:100%%}
.source{position:absolute;left:64px;bottom:56px;font-size:12px;color:var(--muted)}
.split{display:grid;grid-template-columns:426px 1fr;gap:30px;margin-top:40px;align-items:start}
.split figure{position:relative}
.split .source{position:static;margin-top:8px}
ul.dashes{list-style:none}
ul.dashes li{position:relative;padding-left:30px;font-size:18.5px;line-height:1.42;
  margin-bottom:34px;max-width:420px}
ul.dashes li::before{content:"—";position:absolute;left:0;color:var(--accent);font-weight:700}
ul.dashes.big li{font-size:21px;max-width:1050px;margin-bottom:40px;padding-left:40px}
.duo{display:grid;grid-template-columns:1fr 1fr;gap:40px;margin-top:36px;position:relative}
.duo::after{content:"";position:absolute;left:50%%;top:10px;bottom:10px;width:1px;background:var(--grid)}
.mini-title{font-size:17px;font-weight:700;margin:0 0 14px 20px}
.duo-cell figure{margin-left:20px}
/* compare */
.compare{display:grid;grid-template-columns:1fr 1fr;gap:64px;margin-top:36px;position:relative}
.compare::after{content:"";position:absolute;left:50%%;top:4px;bottom:24px;width:1px;background:var(--grid)}
.chip{display:inline-block;background:var(--tint);padding:8px 16px;font-size:15.5px;
  font-weight:700;letter-spacing:.08em;color:var(--muted)}
.cmp.after .chip{color:var(--accent)}
.compare ul{list-style:none;margin-top:30px}
.compare li{font-size:18.5px;line-height:1.4;padding:20px 0;border-bottom:1px solid var(--grid)}
/* timeline */
.timeline{display:grid;margin-top:120px;position:relative;padding:0 20px}
.timeline.n3{grid-template-columns:repeat(3,1fr)}.timeline.n4{grid-template-columns:repeat(4,1fr)}
.timeline.n5{grid-template-columns:repeat(5,1fr)}.timeline.n6{grid-template-columns:repeat(6,1fr)}
.tl-axis{position:absolute;left:20px;right:20px;top:64px;height:2px;background:var(--grid)}
.tl-step{position:relative;padding-right:30px}
.tl-n{color:var(--accent);font-weight:700;font-size:15.5px}
.tl-dot{width:14px;height:14px;border-radius:50%%;background:var(--accent);margin:24px 0 26px;
  position:relative;z-index:1;outline:4px solid var(--paper)}
.tl-label{font-size:18.5px;font-weight:700;line-height:1.2}
.tl-desc{font-size:15px;color:var(--muted);line-height:1.35;margin-top:12px}
/* cards */
.cards{display:grid;gap:20px;margin-top:36px}
.card{background:var(--tint);padding:24px 22px;min-height:180px}
.card-n{color:var(--accent);font-weight:700;font-size:14.5px}
.card h3{font-size:19.5px;line-height:1.2;margin-top:12px}
.card p{font-size:15.5px;color:var(--muted);line-height:1.4;margin-top:12px}
/* quote */
.quote-mark{font-family:var(--heading);font-size:150px;line-height:1;color:var(--accent);
  margin:96px 0 0 56px}
blockquote{font-family:var(--heading);font-size:37px;line-height:1.4;font-style:italic;
  margin:10px 0 0 56px;max-width:1040px}
.attribution{margin:52px 0 0 56px;font-size:17px;color:color-mix(in srgb,var(--paper) 60%%,var(--ink))}
/* image */
.imgfig img{max-width:100%%;max-height:430px;object-fit:contain}
.img-placeholder{background:var(--tint);height:430px;display:flex;align-items:center;
  justify-content:center;color:var(--muted);font-size:15px}
.imgfig figcaption{font-size:14px;color:var(--muted);margin-top:10px}
/* table */
table{width:100%%;border-collapse:collapse;margin-top:36px}
th{background:var(--tint);text-align:left;font-size:15.5px;padding:12px 14px}
td{font-size:15.5px;padding:15px 14px;border-bottom:1px solid var(--grid);color:var(--muted)}
td.emph{color:var(--ink);font-weight:700}
/* closing */
.closing-title{font-family:var(--heading);font-size:45px;font-weight:calc(var(--hw) + 100)}
.tk-list{margin-top:44px}
.tk-row{display:grid;grid-template-columns:96px 1fr;margin-bottom:40px;max-width:1060px}
.tk-n{font-size:29px;font-weight:700;color:var(--accent)}
.tk-text{font-size:22.5px;line-height:1.4}
/* notes + index + help */
#notes{position:fixed;left:0;right:0;bottom:0;background:rgba(0,0,0,.88);color:#fff;
  font-size:15px;line-height:1.5;padding:14px 24px;display:none;z-index:50;font-family:var(--body)}
#index{position:fixed;inset:0;background:rgba(0,0,0,.92);z-index:60;display:none;
  grid-template-columns:repeat(5,1fr);gap:10px;padding:24px;overflow:auto;align-content:start}
#index .thumb{color:#ddd;background:#1a1a1a;border:1px solid #333;padding:10px;cursor:pointer;
  font-size:12px;font-family:var(--mono)}
#index .thumb:hover{border-color:#888}
#hint{position:fixed;right:14px;top:10px;color:#666;font-size:11px;z-index:40;
  font-family:var(--mono);transition:opacity 1s}
/* print: 1 slide = 1 page, geometry identical to screen design space */
@media print{
  html,body{background:#fff;height:auto}
  #stage{position:static;display:block}
  .slide{display:block;position:relative;transform:none !important;page-break-after:always;
    margin:0}
  #notes,#index,#hint{display:none !important}
}
@page{size:13.333in 7.5in;margin:0}
"""

JS = r"""
(function(){
  var slides=[].slice.call(document.querySelectorAll('.slide'));
  var i=0, N=slides.length;
  var q=new URLSearchParams(location.search);
  if(q.get('slide')) i=Math.max(0,Math.min(N-1,(+q.get('slide')||1)-1));
  function fit(){
    var s=Math.min(innerWidth/1280,innerHeight/720);
    slides.forEach(function(el){el.style.transform='scale('+s+')';});
  }
  function show(n){
    i=Math.max(0,Math.min(N-1,n));
    slides.forEach(function(el,j){el.classList.toggle('active',j===i);});
    var notes=document.getElementById('notes');
    notes.textContent=slides[i].getAttribute('data-notes')||'';
    history.replaceState(null,'','?slide='+(i+1));
  }
  addEventListener('resize',fit);fit();show(i);
  var idx=document.getElementById('index');
  slides.forEach(function(el,j){
    var t=document.createElement('div');t.className='thumb';
    t.textContent=(j+1)+' · '+(el.getAttribute('data-title')||el.getAttribute('data-layout'));
    t.onclick=function(){idx.style.display='none';show(j);};
    idx.appendChild(t);
  });
  addEventListener('keydown',function(e){
    if(e.key==='ArrowRight'||e.key==='ArrowDown'||e.key===' '||e.key==='PageDown')show(i+1);
    else if(e.key==='ArrowLeft'||e.key==='ArrowUp'||e.key==='PageUp')show(i-1);
    else if(e.key==='Home')show(0); else if(e.key==='End')show(N-1);
    else if(e.key==='Escape')idx.style.display=idx.style.display==='grid'?'none':'grid';
    else if(e.key==='n'||e.key==='N'){var el=document.getElementById('notes');
      el.style.display=el.style.display==='block'?'none':'block';}
  });
  var wheelLock=0;
  addEventListener('wheel',function(e){
    var now=Date.now(); if(now-wheelLock<450)return; wheelLock=now;
    if(e.deltaY>12)show(i+1); else if(e.deltaY<-12)show(i-1);
  },{passive:true});
  var x0=null;
  addEventListener('touchstart',function(e){x0=e.touches[0].clientX;},{passive:true});
  addEventListener('touchend',function(e){
    if(x0===null)return; var dx=e.changedTouches[0].clientX-x0;
    if(dx<-40)show(i+1); if(dx>40)show(i-1); x0=null;
  },{passive:true});
  setTimeout(function(){var h=document.getElementById('hint');
    if(h){h.style.opacity='0';setTimeout(function(){h.remove();},1200);}},5000);
})();
"""


def build(deck, thm, out):
    meta = deck.get("meta", {})
    footer_text = thm["footer"].get("text") or meta.get("footer", "")
    slides_html = []
    total = len(deck["slides"])
    ctx = {"deck_dir": os.path.dirname(os.path.abspath(deck.get("__path__", "."))) }
    for i, s in enumerate(deck["slides"]):
        lname = s.get("layout")
        if lname not in LAYOUTS:
            sys.exit(f"slide {i + 1}: unknown layout {lname!r}")
        ctx["idx"] = i + 1
        inner = LAYOUTS[lname](s, thm, ctx)
        dark = " dark" if lname in DARK else ""
        num = ""
        if thm["footer"].get("show_number", True):
            num = f'<span>{i + 1:02d} / {total:02d}</span>'
        ftr = (f'<div class="footerbar"><span>{E(footer_text)}</span>{num}</div>')
        notes = E(s.get("notes", ""))
        title = E(s.get("title", s.get("text", "")))
        slides_html.append(
            f'<section class="slide{dark}" data-layout="{lname}" '
            f'data-notes="{notes}" data-title="{title}">'
            f'<div class="canvas">{inner}</div>{ftr}</section>')

    css = CSS % {
        "ink": thm["colors"]["ink"], "paper": thm["colors"]["paper"],
        "paper_tint": thm["colors"]["paper_tint"], "accent": thm["colors"]["accent"],
        "accent2": thm["colors"]["accent2"], "muted": thm["colors"]["muted"],
        "grid": thm["colors"]["grid"], "heading_stack": thm["fonts"]["heading_stack"],
        "body_stack": thm["fonts"]["body_stack"], "mono_stack": thm["fonts"]["mono_stack"],
        "heading_weight": thm["fonts"].get("heading_weight", 600),
    }
    doc = (
        "<!doctype html>\n<html><head><meta charset='utf-8'>"
        f"<title>{E(meta.get('title', 'Deck'))}</title>"
        "<meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<style>{css}</style></head><body>"
        f"<div id='stage'>{''.join(slides_html)}</div>"
        "<div id='notes'></div><div id='index'></div>"
        "<div id='hint'>&larr;&rarr; nav · ESC index · N notes</div>"
        f"<script>{JS}</script></body></html>")
    with open(out, "w") as f:
        f.write(doc)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("deck")
    ap.add_argument("--theme", default="boardroom")
    ap.add_argument("-o", "--out", default="index.html")
    args = ap.parse_args()
    with open(args.deck) as f:
        deck = json.load(f)
    deck["__path__"] = os.path.abspath(args.deck)
    thm = theme_mod.load(args.theme)
    if deck.get("meta", {}).get("footer") and not thm["footer"]["text"]:
        thm["footer"]["text"] = deck["meta"]["footer"]
    out = build(deck, thm, args.out)
    print(f"wrote {out}: {len(deck['slides'])} slides, theme={thm['name']}")


if __name__ == "__main__":
    main()
