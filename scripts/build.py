#!/usr/bin/env python3
"""Draw the profile panels in the harisaran.dev style.

  pip install fonttools brotli uharfbuzz
  python3 scripts/build.py path/to/portfolio/index.html

Fonts are lifted from the portfolio page and every string is outlined, so the
SVGs need no fonts and make no requests. Each panel is drawn twice: 846 wide
for desktop, 380 wide for phones. Writes assets/*.svg and README.md.
"""
import base64, html, io, re, sys
from pathlib import Path
import uharfbuzz as hb
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

ROOT = Path(__file__).resolve().parent.parent
INK, INK2, BONE, DIM, MUTED = "#0b0a09", "#121110", "#f2f0eb", "#b6b2aa", "#8a867f"
LINE, STRONG = "rgba(242,240,235,.13)", "rgba(242,240,235,.28)"

# ── content ────────────────────────────────────────────────────
GH = "https://github.com/2mcontra/"
PROJECTS = [
    ("claude-usage-tracker-linux", "Claude Usage Tracker",
     "The 5-hour limit as one number in the Ubuntu top bar. Everything else sits in the tray menu.",
     ["Python", "GNOME"]),
    ("paper-duel", "Paper Duel",
     "Pen-and-paper stick-figure gunfights in the browser, for 2 to 6 players.",
     ["TypeScript", "WebSocket"]),
    ("downloader", "BroJustPaste",
     "Paste a link, pick a format, get the video. Nothing is kept on the server.",
     ["Next.js", "yt-dlp"]),
]
SPEC = [("School", "EPITA, Paris"), ("Field", "MSc Cyber Security"),
        ("Based", "Paris, France"), ("Site", "harisaran.dev")]
ABOUT = [
    "I'm a master's student in cyber security at EPITA in Paris, originally from India. "
    "Lectures cover the theory; the part that sticks happens on *my own machines* — "
    "a terminal open, something half-broken, and a long evening ahead of it.",
    "Most of what I build is small and useful: tools that scratch my own itch, services "
    "I'd rather host myself than rent. Off the screen I run, play basketball, and lift."]
STATEMENT = "I study how systems break — then I go home and run *a small rack of servers* that proves it."
RACK = ("A homelab in the corner of the room. One small desktop running all of it in Docker — "
        "media, files and backups — and it goes down often enough to stay interesting.")
HOST = ["OptiPlex 3050  ·  Ubuntu Server  ·  Docker", "Reached over Tailscale"]
SERVICES = [("Tailscale", "mesh"), ("Glance", "dashboard"), ("Jellyfin", "media"),
    ("Radarr", "movies"), ("Prowlarr", "indexers"), ("Seerr", "requests"),
    ("qBittorrent", "downloads"), ("Samba", "shares"), ("Filestash", "files"),
    ("rclone", "storage"), ("Kopia", "backups"), ("Uptime Kuma", "monitoring"),
    ("Dozzle", "logs"), ("code-server", "editor"), ("OpenSpeedTest", "network")]
HOBBIES = [("Running", "Mornings, before class"), ("Basketball", "Pickup games"),
    ("Gym", "Push · pull · legs"), ("Gaming", "Co-op, mostly"),
    ("Homelabbing", "Services at 2am"), ("Vibe coding", "Ship, then refactor")]
LINKS = [("site", "Website", "harisaran.dev", "https://harisaran.dev"),
    ("linkedin", "LinkedIn", "/in/realharisaran", "https://www.linkedin.com/in/realharisaran/"),
    ("email", "Email", "hello@harisaran.dev", "mailto:hello@harisaran.dev")]

# ── type ───────────────────────────────────────────────────────
page = Path(sys.argv[1]).read_text(encoding="utf-8")

class Face:
    def __init__(self, tt):
        buf = io.BytesIO(); tt.flavor = None; tt.save(buf)
        self.tt = TTFont(io.BytesIO(buf.getvalue()))
        self.upm = self.tt["head"].unitsPerEm
        self.gs, self.order = self.tt.getGlyphSet(), self.tt.getGlyphOrder()
        self.hb = hb.Font(hb.Face(buf.getvalue()))
        self.cache = {}
    def shape(self, s, size, ls):
        """[(glyph, x)], advance — ls is letter-spacing in em."""
        if s not in self.cache:
            b = hb.Buffer(); b.add_str(s); b.guess_segment_properties()
            hb.shape(self.hb, b, {"kern": True, "liga": False})
            self.cache[s] = [(self.order[i.codepoint], p.x_advance, p.x_offset)
                             for i, p in zip(b.glyph_infos, b.glyph_positions)]
            assert all(g != ".notdef" for g, *_ in self.cache[s]), s
        out, x, k = [], 0, size / self.upm
        for g, adv, off in self.cache[s]:
            out.append((g, x + off * k)); x += adv * k + ls * size
        return out, x

def load(name, style="normal"):
    m = re.search(r"@font-face\{font-family:'%s';font-style:%s.*?base64,([A-Za-z0-9+/=]+)" % (name, style), page, re.S)
    return TTFont(io.BytesIO(base64.b64decode(m[1])))
def sans(w):
    f = load("Instrument Sans")
    axes = {a.axisTag: a.defaultValue for a in f["fvar"].axes}
    return Face(instancer.instantiateVariableFont(f, {**axes, "wght": w}))
F = {"serif": Face(load("Instrument Serif")), "italic": Face(load("Instrument Serif", "italic")),
     "sans": sans(400), "med": sans(500), "mono": Face(load("IBM Plex Mono"))}

class Panel:
    def __init__(self, w, line=True):
        self.w, self.b, self.line, self.css = w, [], line, ""
        self.m = w < 600
        self.x0 = 20 if self.m else 32                     # gutter
        self.xc = self.x0 if self.m else 180               # content column
        self.x1 = w - self.x0
    def add(self, s): self.b.append(s)
    def text(self, x, y, s, face="sans", size=16, color=DIM, ls=0, end=False):
        f = F[face]; glyphs, adv = f.shape(s, size, ls)
        if end: x -= adv - ls * size
        k, d = size / f.upm, []
        for g, gx in glyphs:
            pen = SVGPathPen(f.gs, ntos=lambda v: f"{v:.2f}".rstrip("0").rstrip("."))
            f.gs[g].draw(TransformPen(pen, (k, 0, 0, -k, x + gx, y)))
            d.append(pen.getCommands())
        self.add(f'<path fill="{color}" d="{"".join(d)}"/>')
        return x + adv
    def mono(self, x, y, s, size=11, ls=.16, color=MUTED, end=False):
        return self.text(x, y, s.upper(), "mono", size, color, ls, end)
    def head(self, x, y, parts, size):
        """'plain *italic* plain' on one line."""
        for i, p in enumerate(parts.split("*")):
            if p: x = self.text(x, y, p, "italic" if i % 2 else "serif", size, BONE, -.01)
        return x
    def prose(self, x, y, s, width, size=16, lh=1.62, color=DIM):
        words, on = [], False
        for i, seg in enumerate(s.split("*")):
            words += [(w, i % 2) for w in seg.split()]
        space = F["sans"].shape(" ", size, 0)[1]
        cx = x
        for w, b in words:
            face = "med" if b else "sans"; adv = F[face].shape(w, size, 0)[1]
            if cx > x and cx + adv > x + width: cx, y = x, y + size * lh
            self.text(cx, y, w, face, size, BONE if b else color); cx += adv + space
        return y
    def hline(self, y, x0=None, x1=None, c=LINE):
        x0 = self.x0 if x0 is None else x0; x1 = self.x1 if x1 is None else x1
        self.add(f'<path stroke="{c}" d="M{x0} {y}H{x1}"/>')
    def vline(self, x, y0, y1): self.add(f'<path stroke="{LINE}" d="M{x} {y0}V{y1}"/>')
    def icon(self, x, y, size, inner, c=BONE, sw=1.25):
        self.add(f'<g transform="translate({x} {y}) scale({size/24})" fill="none" stroke="{c}" '
                 f'stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round">{inner}</g>')
    def arrow(self, y): self.icon(self.x1 - 20, y, 20, '<path d="M7 17 17 7M8 7h9v9"/>', MUTED, 1.4)
    def section(self, label, heading, y=0):
        """label in the margin, heading beside it. returns the heading baseline."""
        size = 34 if self.m else 42
        if self.m: self.mono(self.x0, 50, label); base = 102
        else: base = 92; self.mono(self.x0, base - 4, label)
        lines = heading.split("|") if self.m else [heading.replace("|", " ")]
        for i, l in enumerate(lines): self.head(self.xc, base + i * size * 1.08, l, size)
        return base + (len(lines) - 1) * size * 1.08
    def save(self, name, h, title):
        h = round(h); top = f'<path stroke="{LINE}" d="M0 .5H{self.w}"/>' if self.line else ""
        css = f"<style>{self.css}</style>" if self.css else ""
        (ROOT / "assets" / f'{name}{"-m" if self.m else ""}.svg').write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {h}" width="{self.w}" height="{h}" '
            f'role="img"><title>{html.escape(title)}</title>{css}<rect width="{self.w}" height="{h}" fill="{INK}"/>'
            f'{top}{"".join(self.b)}</svg>\n', encoding="utf-8")

# ── panels ─────────────────────────────────────────────────────
def hero(p):
    p.text(p.x0, 35, "Harisaran Vasu", "italic", 19, BONE, .01)
    p.mono(p.x1, 34, "Paris", end=True); p.hline(56.5, 0, p.w)
    y = 118 if p.m else 144
    p.mono(p.x0, y, "MSc Cyber Security · EPITA Paris", ls=.1 if p.m else .16)
    if p.m:
        p.text(p.x0, 206, "Harisaran", "serif", 84, BONE, -.015)
        p.text(p.x0, 280, "Vasu", "italic", 84, BONE, -.015); y = 334
    else:
        x = p.text(p.x0, 270, "Harisaran ", "serif", 136, BONE, -.015)
        p.text(x, 270, "Vasu", "italic", 136, BONE, -.015); y = 334
    y = p.prose(p.x0, y, STATEMENT, 330 if p.m else 420, 18 if p.m else 21, 1.45)
    return y + (48 if p.m else 68)

def spec(p):
    n = 2 if p.m else 4; cw = (p.x1 - p.x0) / n
    for i, (k, v) in enumerate(SPEC):
        c, r = i % n, i // n; x = p.x0 + c * cw; y = r * 82
        if c: p.vline(round(x) + .5, y, y + 82)
        if r and not c: p.hline(y + .5)
        x += 18 if c else 0
        p.mono(x, y + 33, k); p.text(x, y + 58, v, "sans", 15, BONE, -.01)
    return 82 * (4 // n)

def about(p):
    y = p.section("About", "Learning the *hard way*,|mostly on purpose.") + 48
    for t in ABOUT: y = p.prose(p.xc, y, t, p.x1 - p.xc, 16 if p.m else 17) + 44
    return y - 44 + (60 if p.m else 80)

def work(p): return p.section("Selected work", "Things I've *built*.") + 34

def project(i):
    def draw(p):
        _, name, desc, tags = PROJECTS[i]
        p.hline(.5, p.xc)
        p.text(p.xc, 46, name, "med", 22, BONE, -.02); p.arrow(28)
        y = p.prose(p.xc, 76, desc, min(500, p.x1 - p.xc), 15, 1.6, MUTED) + 20
        x = p.xc
        for t in tags:
            w = F["mono"].shape(t.upper(), 11, .1)[1] + 19
            p.add(f'<rect x="{x+.5}" y="{y+.5}" width="{w:.1f}" height="25" rx="12.5" fill="none" stroke="{LINE}"/>')
            p.mono(x + 10.5, y + 17, t, ls=.1); x += w + 8
        return y + 26 + (56 if i == len(PROJECTS) - 1 else 28)
    return draw

def rack(p):
    y = p.section("The rack", "What's *running* at home.") + 48
    y = p.prose(p.xc, y, RACK, p.x1 - p.xc, 16 if p.m else 17) + 40
    p.hline(y + .5, 0, p.w); p.hline(y + 86.5, 0, p.w)
    outer, p.b, x = p.b, [], 0
    for n, k in SERVICES:
        wn = F["sans"].shape(n, 14, -.01)[1]; wk = F["mono"].shape(k.upper(), 11, .12)[1]
        w = 16 + wn + 9 + wk + 15
        p.add(f'<rect x="{x+.5:.1f}" y=".5" width="{w:.1f}" height="41" rx="2" fill="{INK2}" stroke="{LINE}"/>')
        p.text(x + 16, 26, n, "sans", 14, BONE, -.01); p.mono(x + 25 + wn, 25.5, k, ls=.12)
        x += w + 10
    track, p.b = "".join(p.b), outer
    # same 57px/s as the site; two copies make the loop seamless
    p.css = (f".t{{animation:s {x/57:.1f}s linear infinite}}@keyframes s{{to{{transform:translateX(-{x:.1f}px)}}}}")
    p.add('<defs><linearGradient id="f"><stop stop-color="#000"/><stop offset=".06" stop-color="#fff"/>'
          '<stop offset=".94" stop-color="#fff"/><stop offset="1" stop-color="#000"/></linearGradient>'
          f'<mask id="m" maskUnits="userSpaceOnUse" x="0" y="0" width="{p.w}" height="42"><rect width="{p.w}" height="42" fill="url(#f)"/></mask>'
          f'<g id="r">{track}</g></defs><g transform="translate(0 {y+22.5:.1f})"><g mask="url(#m)"><g class="t">'
          f'<use href="#r"/><use href="#r" x="{x:.1f}"/></g></g></g>')
    y += 118
    if p.m:
        p.mono(p.xc, y, HOST[0], ls=.04); p.mono(p.xc, y + 22, HOST[1], ls=.04); y += 22
    else:
        p.mono(p.xc, y, HOST[0], ls=.08); p.mono(p.x1, y, HOST[1], ls=.08, end=True)
    return y + 56

def off(p):
    y = round(p.section("Off the clock", "The rest of the *week*.") + 34)
    icons = re.findall(r'<div class="hobby">\s*<svg[^>]*>(.*?)</svg>', page, re.S)
    n = 2 if p.m else 3; w = (p.x1 - p.xc) / n; hh = 132; rows = len(HOBBIES) // n
    for i, (t, d) in enumerate(HOBBIES):
        x = p.xc + (i % n) * w + (14 if p.m else 18); ty = y + (i // n) * hh
        p.icon(x, ty + 22, 26, icons[i])
        p.text(x, ty + 82, t, "med", 16.5, BONE, -.01)
        p.mono(x, ty + 105, d, ls=0 if p.m else .02)
    for r in range(rows + 1): p.hline(y + r * hh + .5, p.xc, p.x1)
    for c in range(n + 1): p.vline(int(p.xc + c * w - (c == n)) + .5, y, y + rows * hh)
    return y + rows * hh + (56 if p.m else 80)

def contact(p): return p.section("Elsewhere", "Say *hello*.") + 34

def link(i):
    def draw(p):
        _, label, handle, _ = LINKS[i]
        p.hline(.5, p.xc)
        x = p.text(p.xc, 43, label, "med", 22, BONE, -.02)
        p.text(x + 16, 42, handle, "mono", 11.5, MUTED, .08 if not p.m else .02)
        p.arrow(26)
        return 70 + (50 if i == len(LINKS) - 1 else 0)
    return draw

def foot(p):
    p.mono(p.x0, 40, "Harisaran Vasu", ls=.1 if p.m else .16)
    p.mono(p.x1, 40, "Built in Paris", ls=.1 if p.m else .16, end=True)
    return 66

flat = lambda s: s.replace("*", "")
panels = [
    ("hero", hero, "Harisaran Vasu. MSc Cyber Security, EPITA Paris. " + flat(STATEMENT), None),
    ("spec", spec, ". ".join(f"{k}: {v}" for k, v in SPEC), None),
    ("about", about, "About. Learning the hard way, mostly on purpose. " + " ".join(map(flat, ABOUT)), None),
    ("work", work, "Selected work. Things I've built.", None)]
panels += [(f"work-{r}", project(i), f"{n}. {d} {', '.join(t)}", GH + r) for i, (r, n, d, t) in enumerate(PROJECTS)]
panels += [
    ("rack", rack, f"The rack. What's running at home. {RACK} Services: {', '.join(n for n, _ in SERVICES)}.", None),
    ("off", off, "Off the clock. " + ". ".join(f"{a}: {b.lower()}" for a, b in HOBBIES), None),
    ("contact", contact, "Elsewhere. Say hello.", None)]
panels += [(f"link-{k}", link(i), f"{l}: {h}", u) for i, (k, l, h, u) in enumerate(LINKS)]
panels += [("foot", foot, "Harisaran Vasu. Built in Paris.", None)]

(ROOT / "assets").mkdir(exist_ok=True)
out = []
for name, fn, alt, url in panels:
    for w in (846, 380):
        p = Panel(w, line=name != "hero" and not name.startswith(("work-", "link-")))
        h = fn(p); p.save(name, h, alt)
        if name == "rack": p.css = ""; p.save("rack-still", h, alt)
    # the reduced-motion setting does not reach inside an <img>, so swap the file
    still = ('<source media="(prefers-reduced-motion: reduce) and (max-width: 600px)" srcset="assets/rack-still-m.svg">'
             '<source media="(prefers-reduced-motion: reduce)" srcset="assets/rack-still.svg">') if name == "rack" else ""
    pic = (f'<picture>{still}<source media="(max-width: 600px)" srcset="assets/{name}-m.svg">'
           f'<img src="assets/{name}.svg" width="100%" align="top" alt="{html.escape(alt)}"></picture>')
    out.append(f'<a href="{url}">{pic}</a>' if url else pic)
# no whitespace between panels, or GitHub renders a gap
(ROOT / "README.md").write_text("<!-- generated by scripts/build.py; edit the text there -->\n<p>" + "".join(out) + "</p>\n", encoding="utf-8")
