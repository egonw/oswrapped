#!/usr/bin/env python3
"""Make the preview cards (Open Graph images) of the wraps.

For each wrap in data/wraps/<year>/<orcid>.json this writes a 1200x630 card
in the style of the site, a winter night unless cards.txt asks for a day
and/or summer look for that ORCID: the person's two highlights (their strongest figures,
as in the boxes on the front page) in large, and the key numbers of the other
panels below them:

  static/previews/<year>/<orcid>.svg   the card
  static/previews/<year>/<orcid>.png   the same, for social media (which do not show SVG)

and one card for the site itself, static/previews/site.svg and .png.

Like the wraps, a card that exists is kept unless --force is given (for all
wraps, or only for the ORCIDs given). PNGs are made with rsvg-convert
(Debian package librsvg2-bin).

Usage:
  scripts/preview.py [--force] [ORCID ...]
"""

import argparse
import json
import math
import random
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parent / "sources"))
from common import is_open_data_licence  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "previews"
W, H = 1200, 630
SITE = tomllib.loads((ROOT / "hugo.toml").read_text())["baseURL"].split("://", 1)[-1].rstrip("/")
FONT = "'Noto Sans', 'DejaVu Sans', 'Liberation Sans', Arial, sans-serif"

# The colours of the site (assets/css/main.css), for the four looks of a card:
# the text and tiles by night or day, and the scene by season and time.
INK = {
    "night": {"ink": "#e6ecf8", "muted": "#9eabc6", "tile": "#111c3a", "tile_opacity": ".9", "kicker": "#ff8a66",
              "c1": "#ff8a66", "c2": "#7ea6ff", "c3": "#b997ff", "c4": "#47d39c", "c5": "#4fd3e6", "c6": "#f6c453",
              "c7": "#ff8fbf", "c8": "#b5e655"},
    "day": {"ink": "#16233b", "muted": "#55627a", "tile": "#ffffff", "tile_opacity": ".88", "kicker": "#ffffff",
            "c1": "#e2532f", "c2": "#2a6df4", "c3": "#7c3aed", "c4": "#138a5e", "c5": "#0a7f94", "c6": "#a8650a",
            "c7": "#b0306a", "c8": "#5f7f0e"},
}
SCENE = {
    ("winter", "night"): {"sky_top": "#02061a", "sky_mid": "#0b1638", "sky_low": "#1f3364",
                          "hill1": "#22365e", "hill2": "#2f4775", "hill3": "#4a6391", "tree": "#0d1a2e"},
    ("winter", "day"): {"sky_top": "#3f86cf", "sky_mid": "#8cc2ea", "sky_low": "#dcecf7",
                        "hill1": "#c4d8ec", "hill2": "#e1edf8", "hill3": "#f9fcff", "tree": "#3d6b5d"},
    ("summer", "night"): {"sky_top": "#081232", "sky_mid": "#1a2a5e", "sky_low": "#423f78",
                          "hill1": "#20404a", "hill2": "#1e4a3a", "hill3": "#2a5e42", "tree": "#0b1d16",
                          "leafy": "#0f2a1d", "firefly": "#eaff7a"},
    ("summer", "day"): {"sky_top": "#1c6dd0", "sky_mid": "#5babea", "sky_low": "#d2ebf7",
                        "hill1": "#a3c9a6", "hill2": "#84bf68", "hill3": "#a8d884", "tree": "#2f5d36",
                        "leafy": "#3d7a38"},
}
DEFAULT = ("winter", "night")
# The colours of the card being drawn: set_look() changes them.
C = {}


def set_look(look):
    """Use the colours of a look, (season, time)."""
    C.clear()
    C.update(INK[look[1]], **SCENE[look], season=look[0], time=look[1])


set_look(DEFAULT)


def looks():
    """{ORCID: (season, time)} from cards.txt, for cards that are not a winter night."""
    path = ROOT / "cards.txt"
    out = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        words = line.split("#", 1)[0].split()
        if words:
            out[words[0].upper()] = ("summer" if "summer" in words else "winter",
                                     "day" if "day" in words else "night")
    return out


def stars():
    rnd = random.Random(21)
    out = []
    for _ in range(140):
        x = rnd.uniform(0, W)
        y = 430 * (rnd.random() ** 1.6)
        r = rnd.choice([0.6, 0.8, 1.0, 1.2, 1.5, 1.9])
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{rnd.uniform(.4, 1):.2f}"/>')
    return "".join(out)


def tree(x, y, h):
    w = h * 0.42
    return (f'<path d="M{x} {y-h} L{x-w*.55:.1f} {y-h*.45:.1f} L{x-w*.3:.1f} {y-h*.45:.1f} '
            f'L{x-w*.7:.1f} {y-h*.05:.1f} L{x-w*.12:.1f} {y-h*.05:.1f} L{x-w*.12:.1f} {y} '
            f'L{x+w*.12:.1f} {y} L{x+w*.12:.1f} {y-h*.05:.1f} L{x+w*.7:.1f} {y-h*.05:.1f} '
            f'L{x+w*.3:.1f} {y-h*.45:.1f} L{x+w*.55:.1f} {y-h*.45:.1f} Z"/>')


def leafy(x, y, h):
    r = h * 0.3
    return (f'<rect x="{x - h * .05:.1f}" y="{y - h * .45:.1f}" width="{h * .1:.1f}" height="{h * .45:.1f}"/>'
            f'<circle cx="{x}" cy="{y - h * .68:.1f}" r="{r:.1f}"/>'
            f'<circle cx="{x - r * .7:.1f}" cy="{y - h * .5:.1f}" r="{r * .8:.1f}"/>'
            f'<circle cx="{x + r * .7:.1f}" cy="{y - h * .52:.1f}" r="{r * .8:.1f}"/>')


SUN_R = 34          # radius of the sun's disk on a card
SPOT_SCALE = 3      # as in scripts/scene.py: sunspots drawn this much larger than they are


def sunspots():
    """The sunspots of data/sunspots.json (scripts/sunspots.py) on the sun's disk,
    as on the page (scripts/scene.py, assets/css/main.css)."""
    path = ROOT / "data" / "sunspots.json"
    if not path.exists():
        return ""
    k = SUN_R / 30      # the page's sun has a disk of radius 30: its minimum sizes scaled
    out = []
    for s in json.loads(path.read_text()).get("spots", []):
        x, y = s["x"] * SUN_R, s["y"] * SUN_R
        out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{max(.45 * k, s["r"] * SUN_R * SPOT_SCALE):.2f}" '
                   f'fill="#b8742f" opacity=".75"/>')
        if s.get("umbra", 0) > 0:
            out.append(f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{max(.3 * k, s["umbra"] * SUN_R * SPOT_SCALE):.2f}" '
                       f'fill="#4a2508"/>')
    return f'<g clip-path="url(#sunclip)">{"".join(out)}</g>' if out else ""


def sky():
    """By night the stars, by day the sun with today's sunspots: higher in summer."""
    if C["time"] == "night":
        return f'<g fill="#fff">{stars()}</g>'
    cy = 78 if C["season"] == "summer" else 112
    return (f'<g transform="translate(1088 {cy})"><circle r="96" fill="url(#sunglow)"/>'
            f'<circle r="{SUN_R}" fill="url(#sundisk)"/>{sunspots()}</g>')


def fireflies():
    """Fireflies over the hills on a summer night, between the texts at the bottom."""
    if C["season"] != "summer" or C["time"] != "night":
        return ""
    rnd = random.Random(1906)
    flies = "".join(f'<circle cx="{rnd.uniform(350, 840):.0f}" cy="{rnd.uniform(545, 615):.0f}" '
                    f'r="{rnd.uniform(1.8, 2.8):.1f}" opacity="{rnd.uniform(.6, 1):.2f}"/>' for _ in range(14))
    return f'<g fill="{C["firefly"]}" filter="url(#glow)">{flies}</g>'


def frame(body, label):
    """The sky, with stars or the sun, and the hills around the content of a card."""
    trees = "".join(tree(x, y, h) for x, y, h in [(520, 584, 44), (548, 580, 58), (574, 586, 34)])
    leafies = ("".join(leafy(x, y, h) for x, y, h in [(610, 586, 42), (484, 590, 34)])
               if C["season"] == "summer" else "")
    sun = "#fff6cf" if C["season"] == "summer" else "#ffe9a8"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(label, {'"': '&quot;'})}">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{C['sky_top']}"/><stop offset=".55" stop-color="{C['sky_mid']}"/><stop offset="1" stop-color="{C['sky_low']}"/>
    </linearGradient>
    <radialGradient id="sunglow"><stop offset="0" stop-color="{sun}" stop-opacity=".95"/>
      <stop offset=".3" stop-color="{sun}" stop-opacity=".45"/><stop offset="1" stop-color="{sun}" stop-opacity="0"/></radialGradient>
    <radialGradient id="sundisk"><stop offset="0" stop-color="#fffbea"/><stop offset=".75" stop-color="#fff6d6"/>
      <stop offset="1" stop-color="#ffd98a"/></radialGradient>
    <clipPath id="sunclip"><circle r="{SUN_R}"/></clipPath>
    <filter id="glow" x="-200%" y="-200%" width="500%" height="500%"><feGaussianBlur stdDeviation="2.5" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#sky)"/>
  {sky()}
  <path fill="{C['hill1']}" d="M0 520 C 160 470 300 495 430 505 C 590 518 700 455 880 468 C 1020 478 1120 520 1200 500 L1200 630 L0 630 Z"/>
  <path fill="{C['hill2']}" d="M0 575 C 150 548 300 560 450 572 C 620 586 780 552 940 552 C 1060 552 1140 570 1200 566 L1200 630 L0 630 Z"/>
  <g fill="{C['tree']}">{trees}</g>
  <g fill="{C.get('leafy', C['tree'])}">{leafies}</g>
  <path fill="{C['hill3']}" d="M0 610 C 220 592 440 616 660 620 C 860 624 1020 598 1200 604 L1200 630 L0 630 Z"/>
  {fireflies()}
{body}
</svg>
'''


def text(x, y, s, size, fill, weight=400, anchor="start", spacing=None):
    sp = f' letter-spacing="{spacing}"' if spacing else ""
    return (f'  <text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'fill="{fill}" text-anchor="{anchor}"{sp}>{escape(str(s))}</text>\n')


def fmt(n):
    return "–" if n is None else f"{n:,}"


def plural(n, one, many):
    return one if n == 1 else many


# Open education is last: it is newer, and a card without highlights shows the first six.
PANELS = ["articles", "data", "outreach", "methods", "knowledge", "social", "education"]


def key_numbers(w):
    """One number per panel, in the order and colours of the panels (PANELS):
    (number as text, label, note, colour). Also in layouts/partials/keynumbers.html."""
    a, d, s = w.get("articles") or {}, w.get("data") or {}, w.get("social") or {}
    o, m, k = w.get("outreach") or {}, w.get("methods"), w.get("knowledge")
    out = []

    preprints = a.get("preprints")
    out.append((fmt(a.get("cc_by_journal_articles")), plural(a.get("cc_by_journal_articles"), "CC-BY journal article", "CC-BY journal articles"),
                f"and {fmt(preprints)} {plural(preprints, 'preprint', 'preprints')}", C["c1"]))

    open_data = sum(1 for i in d.get("list", [])
                    if i.get("type") == "Dataset" and is_open_data_licence(i.get("license")))
    software = d.get("software_releases", d.get("software"))
    out.append((fmt(open_data), plural(open_data, "openly licensed dataset", "openly licensed datasets"),
                f"and {fmt(software)} software {plural(software, 'release', 'releases')}", C["c4"]))

    slides, posters = o.get("presentations") or 0, o.get("posters") or 0
    talks = f"{slides} slide {plural(slides, 'deck', 'decks')} and {posters} {plural(posters, 'poster', 'posters')}"
    nanopubs = (o.get("nanopubs") or {}).get("total") if o.get("nanopubs") else None
    if nanopubs is not None:
        out.append((fmt(nanopubs), plural(nanopubs, "nanopublication", "nanopublications"), talks, C["c5"]))
    else:
        out.append((fmt(slides + posters), "slide decks and posters", "on Zenodo", C["c5"]))

    if m is not None:
        kinds = [("registrations", "preregistration", "preregistrations"), ("protocols", "protocol", "protocols"),
                 ("workflows", "workflow", "workflows"), ("plans", "data management plan", "data management plans")]
        counts = [(len(m.get(key) or []), one, many) for key, one, many in kinds]
        total = sum(n for n, _, _ in counts)
        note = ", ".join(f"{n} {plural(n, one, many)}" for n, one, many in counts if n) \
            or "protocols, workflows, registrations"
        out.append((fmt(total), plural(total, "open method", "open methods"), note, C["c6"]))
    else:
        out.append(("–", "open methods", "protocols, workflows, registrations", C["c6"]))

    if k is not None:
        wd = k.get("wikidata_edits")
        wd_text = f"{wd // 1000}k+" if k.get("wikidata_capped") and wd else fmt(wd)
        cites = len((k.get("citations") or {}).get("pages") or [])
        wp = k.get("wikipedia_edits")
        out.append((wd_text, "Wikidata edits",
                    f"{fmt(wp)} Wikipedia {plural(wp, 'edit', 'edits')}, cited on {cites} {plural(cites, 'page', 'pages')}",
                    C["c7"]))
    else:
        out.append(("–", "Wikidata edits", "and Wikipedia", C["c7"]))

    accounts = [x for x in s.get("accounts", []) if not x.get("bridged")]
    posts = sum(x.get("posts", 0) for x in accounts)
    out.append((fmt(posts), "posts on open social media",
                f"on {len(accounts)} {plural(len(accounts), 'account', 'accounts')}", C["c3"]))

    e = w.get("education")
    if e is not None:
        n, total = e.get("open") or 0, e.get("resources") or 0
        out.append((fmt(n), plural(n, "openly licensed learning resource", "openly licensed learning resources"),
                    f"of {total} learning {plural(total, 'resource', 'resources')}", C["c2"]))
    else:
        out.append(("–", "openly licensed learning resources", "open education", C["c2"]))
    return out


def highlights(w, want=2):
    """The person's strongest figures, at most one per panel: each figure is
    compared with a typical value for its kind on a log scale,
    log(1+value)/log(1+typical). Returns [(panel, number as text, label, colour)].
    Keep in step with layouts/partials/highlights.html (the front page)."""
    year = w["year"]
    a, d, o = w.get("articles"), w.get("data"), w.get("outreach")
    m, k, s = w.get("methods"), w.get("knowledge"), w.get("social")
    c = []  # (panel, value, typical, one, many, colour, plus)
    if a:
        c += [("articles", a.get("citations_in_year"), 500, f"citation in {year}", f"citations in {year}", "c1", False),
              ("articles", a.get("cc_by_journal_articles"), 5, "CC-BY journal article", "CC-BY journal articles", "c1", False),
              ("articles", a.get("preprints"), 3, "preprint", "preprints", "c1", False)]
    written = (w.get("reviews") or {}).get("written")
    if written:
        c.append(("articles", len(written), 3, "open review written", "open reviews written", "c1", False))
    if d:
        open_data = sum(1 for i in d.get("list", [])
                        if i.get("type") == "Dataset" and is_open_data_licence(i.get("license")))
        c += [("data", open_data, 3, "openly licensed dataset", "openly licensed datasets", "c4", False),
              ("software", d.get("software_releases") or d.get("software"), 5, "software release", "software releases", "c8", False)]
    if w.get("repositories"):
        c.append(("software", w["repositories"].get("with_citation_cff"), 3, "repository with a CITATION.cff",
                  "repositories with a CITATION.cff", "c8", False))
    cit = w.get("citations") or {}
    if cit.get("data"):
        c.append(("data", cit["data"].get("citations"), 5, f"citation of their data in {year}", f"citations of their data in {year}", "c4", False))
    if cit.get("software"):
        c.append(("software", cit["software"].get("citations"), 5, f"citation of their software in {year}", f"citations of their software in {year}", "c8", False))
    if o:
        if o.get("nanopubs"):
            c.append(("outreach", o["nanopubs"].get("total"), 20, "nanopublication", "nanopublications", "c5", False))
        c.append(("outreach", (o.get("presentations") or 0) + (o.get("posters") or 0), 3,
                  "slide deck or poster", "slide decks and posters", "c5", False))
    if m:
        n = sum(len(m.get(key) or []) for key in ("registrations", "protocols", "workflows", "plans"))
        c.append(("methods", n, 2, "open method", "open methods", "c6", False))
    e = w.get("education")
    if e:
        c.append(("education", e.get("open"), 2, "openly licensed learning resource",
                  "openly licensed learning resources", "c2", False))
    if k:
        c += [("knowledge", k.get("wikidata_edits"), 1000, "Wikidata edit", "Wikidata edits", "c7", k.get("wikidata_capped")),
              ("knowledge", k.get("wikipedia_edits"), 100, "Wikipedia edit", "Wikipedia edits", "c7", False),
              ("knowledge", k.get("commons_open"), 10, "open file on Commons", "open files on Commons", "c7", False)]
        if k.get("citations"):
            c.append(("knowledge", len(k["citations"].get("pages") or []), 5,
                      "Wikipedia page cites their work", "Wikipedia pages cite their work", "c7", False))
    if s:
        c.append(("social", s.get("posts_total"), 200, "post on open social media", "posts on open social media", "c3", False))

    scored = [(math.log1p(v) / math.log1p(ref), panel, v, one, many, colour, plus)
              for panel, v, ref, one, many, colour, plus in c if v and v > 0]
    # sorted() is stable and the scores are compared first, as in Hugo's sort
    out, panels = [], set()
    for _, panel, v, one, many, colour, plus in sorted(scored, key=lambda x: -x[0]):
        if len(out) < want and panel not in panels:
            panels.add(panel)
            out.append((panel, f"{v:,}" + ("+" if plus else ""), plural(v, one, many), C[colour]))
    return out


def fit(s, size, width, factor=0.56):
    """A font size at most size, small enough for s to fit in width (roughly)."""
    return max(12, min(size, int(width / (factor * max(len(str(s)), 1)))))


def tile(x, y, tw, th, colour):
    return (f'  <rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="14" fill="{C["tile"]}" fill-opacity="{C["tile_opacity"]}"/>\n'
            f'  <rect x="{x}" y="{y}" width="{tw}" height="6" rx="3" fill="{colour}"/>\n')


def wrap_card(w, look=DEFAULT):
    set_look(look)
    year, name = w["year"], w["name"]
    size = 64 if len(name) <= 22 else 52 if len(name) <= 30 else 42
    body = text(60, 82, f"OPEN SCIENCE WRAPPED {year}", 24, C["kicker"], 700, spacing="4")
    body += text(60, 82 + size + 12, name, size, C["ink"], 800)
    numbers = dict(zip(PANELS, key_numbers(w)))
    best = highlights(w)
    # The key number of "data" also gives the software releases: a highlight of
    # either takes its place. At most four small tiles.
    covered = {"data" if h[0] == "software" else h[0] for h in best}
    rest = [p for p in PANELS if p not in covered][:4]
    top, gap = 186, 16

    # The highlights, large; with none (an empty wrap), the six key numbers as before.
    if best:
        bw, bh = (1080 - gap * (len(best) - 1)) // len(best), 196
        for i, (_, n, label, colour) in enumerate(best):
            x = 60 + i * (bw + gap)
            body += tile(x, top, bw, bh, colour)
            body += text(x + 28, top + 104, n, fit(n, 92, bw - 56, 0.62), colour, 800)
            body += text(x + 28, top + 152, label, fit(label, 30, bw - 56, 0.55), C["ink"], 600)
        top += bh + gap
    shown = rest if best else PANELS[:6]
    cols = len(shown) if best else 3   # without highlights: two rows of three
    sw, sh = (1080 - gap * (cols - 1)) // cols, 136 if best else 168
    for i, p in enumerate(shown):
        n, label, note, colour = numbers[p]
        x = 60 + (i % cols) * (sw + gap)
        y = top + (i // cols) * (sh + gap)
        body += tile(x, y, sw, sh, colour)
        body += text(x + 20, y + 62, n, fit(n, 48, sw - 40, 0.62), colour, 800)
        body += text(x + 20, y + 94, label, fit(label, 20, sw - 40), C["ink"], 600)
        body += text(x + 20, y + 120, note, fit(note, 16, sw - 40), C["muted"])

    body += text(60, 590, f"ORCID {w['orcid']}", 20, C["muted"])
    body += text(1140, 590, SITE, 20, C["ink"], 600, "end")
    label = f"Open Science Wrapped {year} of {name}: " + "; ".join(
        [f"{n} {lbl}" for _, n, lbl, _ in best] +
        [f"{numbers[p][0]} {numbers[p][1]} ({numbers[p][2]})" for p in shown])
    return frame(body, label)


def site_card(year, count):
    set_look(DEFAULT)
    body = text(600, 200, str(year), 30, C["c1"], 700, "middle", "6")
    body += text(600, 300, "Open Science Wrapped", 92, C["ink"], 800, "middle")
    body += text(600, 370, "A year of open science, one researcher at a time:", 30, C["muted"], 400, "middle")
    body += text(600, 412, "open access, data, software, methods, education, knowledge and social media",
                 26, C["muted"], 400, "middle")
    body += text(600, 590, SITE, 22, C["ink"], 600, "middle")
    return frame(body, f"Open Science Wrapped {year}: {count} wraps")


def to_png(svg):
    png = svg.with_suffix(".png")
    if not shutil.which("rsvg-convert"):
        print(f"rsvg-convert not found (Debian package librsvg2-bin): {png.name} not made", file=sys.stderr)
        return
    subprocess.run(["rsvg-convert", "-w", str(W), "-h", str(H), "-o", str(png), str(svg)], check=True)


def write(path, svg, force):
    if path.exists() and path.with_suffix(".png").exists() and not force:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg)
    to_png(path)
    print(f"written {path.relative_to(ROOT)} and .png", file=sys.stderr)
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orcids", nargs="*", help="only remake the cards of these ORCIDs (with --force)")
    ap.add_argument("--force", action="store_true", help="replace cards that already exist")
    args = ap.parse_args()

    files = sorted((ROOT / "data" / "wraps").glob("*/*.json"))
    chosen = looks()
    for f in files:
        w = json.loads(f.read_text())
        force = args.force and (not args.orcids or w["orcid"] in args.orcids)
        look = chosen.get(w["orcid"], DEFAULT)
        write(OUT / str(w["year"]) / f"{w['orcid']}.svg", wrap_card(w, look), force)
    years = sorted({int(f.parent.name) for f in files}) or [2026]
    write(OUT / "site.svg", site_card(years[-1], len(files)), args.force and not args.orcids)


if __name__ == "__main__":
    main()
