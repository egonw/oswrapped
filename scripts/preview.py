#!/usr/bin/env python3
"""Make the preview cards (Open Graph images) of the wraps.

For each wrap in data/wraps/<year>/<orcid>.json this writes a 1200x630 card
in the night-sky style: the person's two highlights (their strongest figures,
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from wrap import is_open_data_licence  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "static" / "previews"
W, H = 1200, 630
SITE = tomllib.loads((ROOT / "hugo.toml").read_text())["baseURL"].split("://", 1)[-1].rstrip("/")
FONT = "'Noto Sans', 'DejaVu Sans', 'Liberation Sans', Arial, sans-serif"

# The night colours of the site (assets/css/main.css).
C = {"sky_top": "#02061a", "sky_mid": "#0b1638", "sky_low": "#1f3364",
     "hill1": "#22365e", "hill2": "#2f4775", "hill3": "#4a6391", "tree": "#0d1a2e",
     "ink": "#e6ecf8", "muted": "#9eabc6", "tile": "#111c3a",
     "c1": "#ff8a66", "c2": "#7ea6ff", "c3": "#b997ff", "c4": "#47d39c", "c5": "#4fd3e6", "c6": "#f6c453", "c7": "#ff8fbf", "c8": "#b5e655"}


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


def frame(body, label):
    """The sky, stars and snowy hills around the content of a card."""
    trees = "".join(tree(x, y, h) for x, y, h in [(520, 584, 44), (548, 580, 58), (574, 586, 34)])
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{escape(label, {'"': '&quot;'})}">
  <defs>
    <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" stop-color="{C['sky_top']}"/><stop offset=".55" stop-color="{C['sky_mid']}"/><stop offset="1" stop-color="{C['sky_low']}"/>
    </linearGradient>
  </defs>
  <rect width="{W}" height="{H}" fill="url(#sky)"/>
  <g fill="#fff">{stars()}</g>
  <path fill="{C['hill1']}" d="M0 520 C 160 470 300 495 430 505 C 590 518 700 455 880 468 C 1020 478 1120 520 1200 500 L1200 630 L0 630 Z"/>
  <path fill="{C['hill2']}" d="M0 575 C 150 548 300 560 450 572 C 620 586 780 552 940 552 C 1060 552 1140 570 1200 566 L1200 630 L0 630 Z"/>
  <g fill="{C['tree']}">{trees}</g>
  <path fill="{C['hill3']}" d="M0 610 C 220 592 440 616 660 620 C 860 624 1020 598 1200 604 L1200 630 L0 630 Z"/>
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
    return (f'  <rect x="{x}" y="{y}" width="{tw}" height="{th}" rx="14" fill="{C["tile"]}" fill-opacity=".9"/>\n'
            f'  <rect x="{x}" y="{y}" width="{tw}" height="6" rx="3" fill="{colour}"/>\n')


def wrap_card(w):
    year, name = w["year"], w["name"]
    size = 64 if len(name) <= 22 else 52 if len(name) <= 30 else 42
    body = text(60, 82, f"OPEN SCIENCE WRAPPED {year}", 24, C["c1"], 700, spacing="4")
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
    for f in files:
        w = json.loads(f.read_text())
        force = args.force and (not args.orcids or w["orcid"] in args.orcids)
        write(OUT / str(w["year"]) / f"{w['orcid']}.svg", wrap_card(w), force)
    years = sorted({int(f.parent.name) for f in files}) or [2026]
    write(OUT / "site.svg", site_card(years[-1], len(files)), args.force and not args.orcids)


if __name__ == "__main__":
    main()
