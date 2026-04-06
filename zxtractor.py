#!/usr/bin/env python3
"""
zxtractor v3 — read-only style guide extractor
Left:  Colors tab + Properties tab (click any element to populate)
Right: live kitchen sink with extracted styles applied
Export: CSS + HTML download
Usage: python zxtractor.py <url> [--out <filename>]
"""

import argparse
import re
import sys
import os
from urllib.parse import urljoin, urlparse
from datetime import datetime

try:
    import requests
    from bs4 import BeautifulSoup
except ImportError:
    print("Missing dependencies. Run: pip install requests beautifulsoup4")
    sys.exit(1)


# ── Fetch ─────────────────────────────────────────────────────────────────────

def fetch_page(url):
    headers = {"User-Agent": "Mozilla/5.0 (compatible; zxtractor/1.0)"}
    try:
        r = requests.get(url, headers=headers, timeout=15)
        r.raise_for_status()
        return r.text
    except requests.RequestException as e:
        print(f"Error fetching {url}: {e}"); sys.exit(1)

def sanitize_css(css):
    css = re.sub(r'(?i)</style',  r'<\/style',  css)
    css = re.sub(r'(?i)</script', r'<\/script', css)
    return css

def fetch_css(soup, base_url):
    inline = "\n".join(t.string.strip() for t in soup.find_all("style") if t.string)
    linked = []
    for link in soup.find_all("link", rel=lambda r: r and "stylesheet" in r):
        href = link.get("href", "")
        if not href or href.startswith("data:"): continue
        try:
            r = requests.get(urljoin(base_url, href),
                             headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
            if r.ok: linked.append(r.text)
        except: pass
    return sanitize_css(inline + "\n" + "\n".join(linked))


# ── Token extraction ──────────────────────────────────────────────────────────

def uniq(seq):
    seen, out = set(), []
    for x in seq:
        v = x.strip()
        if v and v not in seen:
            seen.add(v); out.append(v)
    return out

def hex3to6(h):
    h = h.lstrip('#')
    return '#' + (''.join(c*2 for c in h) if len(h) == 3 else h)

def extract_colors(css):
    colors = set()
    for m in re.finditer(r'#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b', css):
        colors.add(hex3to6(m.group(0)).lower())
    for pat in (r'rgba?\(\s*[\d.,\s%]+\)', r'hsla?\(\s*[\d.,\s%]+\)'):
        for m in re.finditer(pat, css):
            colors.add(m.group(0).lower())
    noise = {"#ffffff", "#fff", "#000000", "#000"}
    return sorted(colors - noise)

def extract_fonts(css):
    raw = re.findall(r"font-family\s*:\s*([^;}{]+)", css, re.I)
    return uniq(f.split(",")[0].strip().strip("'\"") for f in raw)

def rx(pattern, css):
    return uniq(re.findall(pattern, css, re.I))

def extract_tokens(css):
    return {
        "colors":       extract_colors(css),
        "fonts":        extract_fonts(css),
        "font_sizes":   rx(r"font-size\s*:\s*([^;}{]+)", css),
        "font_weights": rx(r"font-weight\s*:\s*([^;}{]+)", css),
        "line_heights": rx(r"line-height\s*:\s*([^;}{]+)", css),
        "border_radii": rx(r"border-radius\s*:\s*([^;}{]+)", css),
        "shadows":      rx(r"box-shadow\s*:\s*([^;}{]+)", css),
        "transitions":  rx(r"transition\s*:\s*([^;}{]+)", css),
        "spacing":      [v for v in rx(r"(?:margin|padding)\s*:\s*([^;}{]+)", css)
                         if v.strip() not in ("0", "0px", "auto")][:10],
    }

def extract_meta(soup, url):
    title = soup.title.string.strip() if soup.title and soup.title.string else urlparse(url).netloc
    desc  = ""
    d = soup.find("meta", attrs={"name": "description"})
    if d and d.get("content"): desc = d["content"].strip()
    fav = ""
    icon = soup.find("link", rel=lambda r: r and "icon" in " ".join(r).lower())
    if icon and icon.get("href"): fav = urljoin(url, icon["href"])
    return {"title": title, "description": desc, "favicon": fav, "url": url}

def extract_nav(soup):
    nav = soup.find("nav") or soup.find(attrs={"role": "navigation"})
    if not nav: return []
    return [a.get_text(strip=True) for a in nav.find_all("a", href=True)[:8]
            if a.get_text(strip=True)]

def extract_buttons(soup):
    btns = []
    for el in soup.find_all(["button", "a"], limit=80):
        cls = " ".join(el.get("class", []))
        if any(k in cls.lower() for k in ["btn", "button", "cta"]) or el.name == "button":
            t = el.get_text(strip=True)
            if t: btns.append({"text": t[:30], "class": cls})
    return btns[:6]


# ── Shell CSS ─────────────────────────────────────────────────────────────────

SHELL_CSS = """\
*, *::before, *::after { box-sizing: border-box; }
html, body { margin: 0; padding: 0; height: 100%; overflow: hidden;
             font-family: 'Segoe UI', system-ui, sans-serif; background: #0f0f0f; }

#zx-app { display: grid; grid-template-rows: 48px 1fr; grid-template-columns: 400px 1fr; height: 100vh; }

/* Top bar */
#zx-bar {
  grid-column: 1 / -1;
  background: #111; border-bottom: 1px solid #222;
  display: flex; align-items: center; padding: 0 1rem; gap: .75rem;
}
#zx-bar .logo { font-weight: 800; font-size: .95rem; letter-spacing: -.03em; color: #fff; }
#zx-bar .logo em { color: #38bdf8; font-style: normal; }
#zx-bar .meta { flex: 1; font-size: .72rem; color: #444; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#zx-bar .meta a { color: #38bdf8; text-decoration: none; }
#zx-bar .actions { display: flex; gap: .4rem; }
.zx-btn { padding: .3rem .85rem; border-radius: 5px; font-size: .72rem; font-weight: 700;
           cursor: pointer; border: 1px solid transparent; transition: all .15s; }
.zx-blue  { background: #2563eb; color: #fff; border-color: #2563eb; }
.zx-blue:hover  { background: #1d4ed8; }
.zx-green { background: #059669; color: #fff; border-color: #059669; }
.zx-green:hover { background: #047857; }

/* Left panel */
#zx-panel { background: #111; border-right: 1px solid #1e1e1e; display: flex; flex-direction: column; overflow: hidden; }
#zx-tabs { display: flex; border-bottom: 1px solid #1e1e1e; flex-shrink: 0; }
.zt { flex: 1; padding: .6rem .25rem; font-size: .68rem; text-align: center; color: #444;
      cursor: pointer; border: none; background: transparent; text-transform: uppercase;
      letter-spacing: .08em; font-weight: 700; border-bottom: 2px solid transparent; margin-bottom: -1px; }
.zt:hover { color: #888; }
.zt.on { color: #38bdf8; border-bottom-color: #38bdf8; }
#zx-panel-body { overflow-y: auto; flex: 1; }
.zp { padding: 1rem; }

/* Colors tab */
.color-grid { display: flex; flex-wrap: wrap; gap: 8px; }
.color-chip { display: flex; flex-direction: column; align-items: center; gap: 4px; }
.color-chip-swatch { width: 52px; height: 52px; border-radius: 8px; border: 1px solid rgba(255,255,255,.08); }
.color-chip-val { font-size: .6rem; color: #555; font-family: monospace; }

/* Properties tab */
#prop-header {
  padding: .6rem 1rem .4rem;
  border-bottom: 1px solid #1a1a1a;
  flex-shrink: 0;
}
#prop-tag {
  font-family: monospace; font-size: .75rem;
  color: #38bdf8; background: #1a1a1a;
  padding: .15rem .5rem; border-radius: 4px; display: inline-block;
}
#prop-empty { color: #333; font-size: .75rem; padding: .5rem 0; font-style: italic; }
#prop-list { }
.pr {
  display: flex; align-items: baseline; gap: .5rem;
  padding: .3rem 1rem; border-bottom: 1px solid #161616;
}
.pr:hover { background: #161616; }
.pr-name { font-size: .67rem; color: #555; font-family: monospace; min-width: 120px; flex-shrink: 0; }
.pr-val  { font-size: .72rem; color: #bbb; font-family: monospace; word-break: break-all; }

/* Section labels (token groups) */
.zg { margin-bottom: 1rem; }
.zg-title { font-size: .58rem; text-transform: uppercase; letter-spacing: .1em; color: #2a2a2a;
            padding: .3rem 0; border-bottom: 1px solid #1a1a1a; margin-bottom: .5rem; }
.token-row { display: flex; justify-content: space-between; align-items: center;
             padding: .2rem 0; border-bottom: 1px solid #161616; }
.token-name  { font-size: .67rem; color: #555; font-family: monospace; }
.token-value { font-size: .67rem; color: #888; font-family: monospace; text-align: right; }

/* Right preview */
#zx-preview { overflow-y: auto; background: #fff; }
#zx-preview-inner { padding: 2.5rem; max-width: 820px; }
.zx-sec { margin-bottom: 2.5rem; }
.zx-lbl { font-size: .58rem; text-transform: uppercase; letter-spacing: .12em;
           color: #ccc; margin-bottom: .75rem; padding-bottom: .35rem;
           border-bottom: 1px solid #eee; font-family: 'Segoe UI', sans-serif; }

/* Click-to-inspect highlights */
#zx-preview-inner [data-zx]:hover { outline: 2px dashed #38bdf8; outline-offset: 3px; cursor: crosshair; }
#zx-preview-inner [data-zx].zx-sel { outline: 2px solid #2563eb; outline-offset: 3px; }

/* Toast */
#zx-toast { position: fixed; bottom: 1rem; left: 50%; transform: translateX(-50%) translateY(8px);
             background: #059669; color: #fff; padding: .4rem 1rem; border-radius: 6px;
             font-size: .75rem; font-weight: 700; opacity: 0; transition: all .2s;
             pointer-events: none; z-index: 200; white-space: nowrap; }
#zx-toast.show { opacity: 1; transform: translateX(-50%) translateY(0); }
"""


# ── HTML builders ─────────────────────────────────────────────────────────────

LOREM    = "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Morbi et dui fermentum, faucibus tellus in, finibus sem."
LOREM_SM = "Lorem ipsum dolor sit amet, consectetur adipiscing elit."

def ha(s):
    return str(s).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;")

def color_swatches(colors):
    if not colors:
        return '<p style="color:#333;font-size:.75rem;font-style:italic">No colors extracted.</p>'
    chips = ""
    for c in colors:
        chips += (
            f'<div class="color-chip">'
            f'<div class="color-chip-swatch" style="background:{c}" title="{c}"></div>'
            f'<span class="color-chip-val">{c}</span>'
            f'</div>'
        )
    return f'<div class="color-grid">{chips}</div>'

def token_group(title, items):
    if not items:
        return ""
    rows = "".join(
        f'<div class="token-row">'
        f'<span class="token-name">{ha(v.strip())}</span>'
        f'</div>'
        for v in items
    )
    return f'<div class="zg"><div class="zg-title">{title}</div>{rows}</div>'


# ── Shell JS (raw string — Python ignores all JS syntax inside) ─────────────────

SHELL_JS = r"""
(function () {
  'use strict';

  var $ = function(id) { return document.getElementById(id); };
  var preview = $('zx-preview-inner');
  var zxStyle = $('zx-extracted');
  var toast   = $('zx-toast');

  // ── Tabs ──────────────────────────────────────────────────────────────────
  document.querySelectorAll('.zt').forEach(function(tab) {
    tab.addEventListener('click', function() {
      document.querySelectorAll('.zt').forEach(function(t) { t.classList.remove('on'); });
      document.querySelectorAll('.zp').forEach(function(p) { p.style.display = 'none'; });
      tab.classList.add('on');
      var pane = $(tab.dataset.tab);
      if (pane) pane.style.display = 'block';
    });
  });

  // ── Click to inspect ──────────────────────────────────────────────────────
  var PROPS = [
    'color', 'background-color', 'font-family', 'font-size', 'font-weight',
    'line-height', 'letter-spacing', 'text-transform', 'text-decoration',
    'margin', 'padding', 'border', 'border-radius', 'box-shadow',
    'display', 'width', 'max-width', 'opacity', 'transition'
  ];

  var propList = $('prop-list');
  var propTag  = $('prop-tag');
  var propEmpty = $('prop-empty');

  preview.addEventListener('click', function(e) {
    var el = e.target.closest('[data-zx]');
    if (!el) return;
    e.preventDefault();

    preview.querySelectorAll('.zx-sel').forEach(function(x) { x.classList.remove('zx-sel'); });
    el.classList.add('zx-sel');

    var tag = el.tagName.toLowerCase();
    var cls = el.className.replace('zx-sel','').trim();
    propTag.textContent = cls ? tag + '.' + cls.split(' ')[0] : tag;
    propEmpty.style.display = 'none';
    propList.innerHTML = '';

    var cs = getComputedStyle(el);
    PROPS.forEach(function(prop) {
      var val = cs.getPropertyValue(prop).trim();
      if (!val || val === 'none' || val === 'normal' || val === '0px' || val === 'auto') return;
      var row  = document.createElement('div');
      row.className = 'pr';
      var name = document.createElement('span');
      name.className   = 'pr-name';
      name.textContent = prop;
      var value = document.createElement('span');
      value.className   = 'pr-val';
      value.textContent = val;
      row.appendChild(name);
      row.appendChild(value);
      propList.appendChild(row);
    });

    if (!propList.children.length) {
      propEmpty.textContent = 'No notable properties found.';
      propEmpty.style.display = 'block';
    }

    // Switch to Properties tab automatically
    document.querySelectorAll('.zt').forEach(function(t) { t.classList.remove('on'); });
    document.querySelectorAll('.zp').forEach(function(p) { p.style.display = 'none'; });
    var propsTab = document.querySelector('.zt[data-tab="pane-props"]');
    if (propsTab) propsTab.classList.add('on');
    var propsPane = $('pane-props');
    if (propsPane) propsPane.style.display = 'block';
  });

  // ── Export CSS ────────────────────────────────────────────────────────────
  $('btn-export-css').addEventListener('click', function() {
    download('zxtracted-theme.css', zxStyle.textContent, 'text/css');
    showToast('CSS downloaded');
  });

  // ── Export HTML ───────────────────────────────────────────────────────────
  $('btn-export-html').addEventListener('click', function() {
    var title = $('zx-app').dataset.title || 'Style Guide';
    var css   = zxStyle.textContent;
    var body  = preview.innerHTML;
    var ht = '<!DOCTYPE html>\n'
           + '<html lang="en"><head>\n'
           + '<meta charset="UTF-8">\n'
           + '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
           + '<title>' + title + '<' + '/title>\n'
           + '<style>' + css + '<' + '/style>\n'
           + '<' + '/head>\n'
           + '<body style="padding:2rem;max-width:820px">\n'
           + body
           + '\n<' + '/body><' + '/html>';
    download('styleguide.html', ht, 'text/html');
    showToast('HTML downloaded');
  });

  // ── Helpers ───────────────────────────────────────────────────────────────
  function download(filename, content, type) {
    var blob = new Blob([content], { type: type });
    var a    = document.createElement('a');
    a.href   = URL.createObjectURL(blob);
    a.download = filename;
    a.click();
  }

  function showToast(msg) {
    toast.textContent = msg;
    toast.classList.add('show');
    setTimeout(function() { toast.classList.remove('show'); }, 2200);
  }

})();
"""


# ── Render ────────────────────────────────────────────────────────────────────

def render(meta, tokens, raw_css, nav_links, buttons):
    url    = meta["url"]
    title  = meta["title"]
    desc   = meta["description"]
    fav    = meta["favicon"]
    domain = urlparse(url).netloc
    now    = datetime.now().strftime("%Y-%m-%d %H:%M")

    fav_tag = (
        f'<img src="{ha(fav)}" style="width:20px;height:20px;border-radius:3px;'
        f'object-fit:contain;background:#fff;padding:2px" onerror="this.style.display=\'none\'">'
        if fav else ""
    )
    desc_short = (desc[:72] + "...") if len(desc) > 72 else desc

    # Colors pane
    colors_pane = color_swatches(tokens["colors"])

    # Properties pane — starts empty, populated on click
    props_pane = (
        '<div id="prop-header">'
        '<span id="prop-tag">—</span>'
        '</div>'
        '<div id="prop-list"></div>'
        '<div id="prop-empty" style="padding:.75rem 1rem;color:#333;font-size:.75rem;font-style:italic">'
        'Click any element in the preview to inspect its properties.'
        '</div>'
    )

    # Buttons preview
    btn_html = ""
    for b in (buttons or [{"text": "Primary", "class": "btn"}, {"text": "Secondary", "class": ""}]):
        btn_html += f'<button class="{ha(b["class"])}" data-zx style="margin:0 8px 8px 0">{ha(b["text"])}</button>'

    # Nav
    if nav_links:
        items = "".join(f'<li><a href="#" data-zx>{ha(t)}</a></li>' for t in nav_links)
    else:
        items = (
            '<li><a href="#" data-zx>Home</a></li>'
            '<li class="active"><a href="#" class="active" data-zx>About</a></li>'
            '<li><a href="#" data-zx>Services</a></li>'
            '<li><a href="#" data-zx>Contact</a></li>'
        )

    shell_js = SHELL_JS

    parts = []
    parts.append("<!DOCTYPE html>")
    parts.append('<html lang="en">')
    parts.append("<head>")
    parts.append('<meta charset="UTF-8">')
    parts.append('<meta name="viewport" content="width=device-width, initial-scale=1.0">')
    parts.append(f"<title>zxtractor \u2014 {ha(title)}</title>")
    parts.append(f"<style>\n{SHELL_CSS}\n</style>")
    parts.append(f'<style id="zx-extracted">\n{raw_css}\n</style>')
    parts.append("</head>")
    parts.append(f'<body><div id="zx-app" data-title="{ha(title)}">')

    # Topbar
    parts.append('<div id="zx-bar">')
    parts.append(f'  {fav_tag}')
    parts.append('  <span class="logo">zx<em>tractor</em></span>')
    parts.append(f'  <span class="meta"><a href="{ha(url)}" target="_blank">{ha(domain)}</a>'
                 f'{(" &mdash; " + ha(desc_short)) if desc_short else ""} &middot; {now}</span>')
    parts.append('  <div class="actions">')
    parts.append('    <button class="zx-btn zx-blue"  id="btn-export-css">\u2193 CSS</button>')
    parts.append('    <button class="zx-btn zx-green" id="btn-export-html">\u2193 HTML</button>')
    parts.append('  </div>')
    parts.append('</div>')

    # Left panel
    parts.append('<div id="zx-panel">')
    parts.append('  <div id="zx-tabs">')
    parts.append('    <button class="zt on" data-tab="pane-colors">Colors</button>')
    parts.append('    <button class="zt"    data-tab="pane-props">Properties</button>')
    parts.append('  </div>')
    parts.append('  <div id="zx-panel-body">')
    parts.append(f'    <div class="zp" id="pane-colors">{colors_pane}</div>')
    parts.append(f'    <div class="zp" id="pane-props" style="display:none;padding:0">{props_pane}</div>')
    parts.append('  </div>')
    parts.append('</div>')

    # Right: preview
    parts.append('<div id="zx-preview"><div id="zx-preview-inner">')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Hero &mdash; click any element to inspect</div>')
    parts.append(f'  <div class="hero" data-zx>')
    parts.append(f'    <h1 data-zx>{ha(title)}</h1>')
    parts.append(f'    <p data-zx>{ha(desc[:100]) if desc else LOREM_SM}</p>')
    parts.append(f'    {btn_html}')
    parts.append('  </div>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Headings</div>')
    for i in range(1, 7):
        parts.append(f'  <h{i} data-zx>H{i} \u2014 {LOREM_SM}</h{i}>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Body Text</div>')
    parts.append(f'  <p data-zx>{LOREM}</p>')
    parts.append('  <blockquote data-zx>&ldquo;Lorem ipsum dolor sit amet, consectetur adipiscing elit.&rdquo;</blockquote>')
    parts.append('  <p data-zx>Inline <a href="#" data-zx>link</a> and <code data-zx>inline code</code> in a paragraph.</p>')
    parts.append('  <hr data-zx>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Navigation</div>')
    parts.append(f'  <ul class="primary-menu" data-zx>{items}</ul>')
    parts.append('  <ul class="secondary-menu" data-zx>')
    parts.append('    <li><a href="#" data-zx>Blog</a></li>')
    parts.append('    <li class="active"><a href="#" class="active" data-zx>Portfolio</a></li>')
    parts.append('    <li><a href="#" data-zx>FAQ</a></li>')
    parts.append('  </ul>')
    parts.append('  <ul class="footer-menu" data-zx>')
    parts.append('    <li><a href="#" data-zx>Privacy</a></li>')
    parts.append('    <li><a href="#" data-zx>Terms</a></li>')
    parts.append('    <li class="active"><a href="#" class="active" data-zx>Sitemap</a></li>')
    parts.append('  </ul>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Lists</div>')
    parts.append('  <ul data-zx><li>Lorem ipsum dolor sit amet</li><li>Consectetur adipiscing elit</li><li>Integer nec odio</li></ul>')
    parts.append('  <ol data-zx><li>Praesent libero</li><li>Sed cursus ante dapibus</li><li>Nulla quis sem at nibh elementum</li></ol>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Table</div>')
    parts.append('  <table data-zx><thead><tr><th>Column A</th><th>Column B</th><th>Column C</th></tr></thead>')
    parts.append('  <tbody><tr><td>Lorem</td><td>Ipsum</td><td>Dolor</td></tr>')
    parts.append('  <tr><td>Sit</td><td>Amet</td><td>Consectetur</td></tr></tbody></table>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Code</div>')
    parts.append('  <p data-zx>Inline <code data-zx>code snippet</code> in text.</p>')
    parts.append('  <pre data-zx><code>function greet(name) {\n  return "Hello, " + name + "!";\n}</code></pre>')
    parts.append('</div>')

    parts.append('<div class="zx-sec">')
    parts.append('  <div class="zx-lbl">Images</div>')
    parts.append('  <img src="https://placehold.co/600x200" alt="Placeholder" data-zx style="max-width:100%;height:auto;display:block;margin:0 0 1rem">')
    parts.append('  <a href="#" data-zx><img src="https://placehold.co/600x80" alt="Linked" style="max-width:100%;height:auto;display:block"></a>')
    parts.append('</div>')

    parts.append('</div></div>')  # /preview-inner /preview
    parts.append('</div>')        # /zx-app

    parts.append('<div id="zx-toast"></div>')
    parts.append('<script>')
    parts.append(shell_js)
    parts.append('</script>')
    parts.append('</body></html>')

    return "\n".join(parts)


# ── CLI ───────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(prog="zxtractor",
                                     description="Extract a read-only style guide from any URL.")
    parser.add_argument("url")
    parser.add_argument("--out", "-o", default=None)
    args = parser.parse_args()

    url = args.url
    if not url.startswith("http"):
        url = "https://" + url

    print(f"zxtractor \u203a fetching {url} ...")
    soup    = BeautifulSoup(fetch_page(url), "html.parser")
    raw_css = fetch_css(soup, url)
    tokens  = extract_tokens(raw_css)
    meta    = extract_meta(soup, url)
    nav     = extract_nav(soup)
    buttons = extract_buttons(soup)

    for k, v in tokens.items():
        print(f"  {k:<14} {len(v)}")

    html = render(meta, tokens, raw_css, nav, buttons)



    out = args.out or (urlparse(url).netloc.replace("www.", "").replace(".", "-") + "-styleguide.html")
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"\nzxtractor \u203a done \u2192 {out}")


if __name__ == "__main__":
    main()
