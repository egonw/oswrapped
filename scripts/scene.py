#!/usr/bin/env python3
"""Write layouts/partials/scene.html: the solstice scene behind every page,
in winter or summer ([data-season] on <html>), by day or night ([data-theme]).

  day:          a sun, with today's sunspots (data/sunspots.json, see
                sunspots.py): low in winter, high in summer
  night:        stars, and the Milky Way or (in winter only, at random)
                northern lights, both moving slowly; fireflies in summer
  both:         hills with fir trees: snowy in winter, green in summer, when
                leafy trees stand between the firs

Colours come from CSS variables (assets/css/main.css), so the four looks use
the same shapes; parts of one season only are shown and hidden by the CSS. Random parts use fixed seeds, so the scene is the same on
every run of this script. Run it after changing it: python3 scripts/scene.py
"""

import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "layouts" / "partials" / "scene.html"

SUN_R = 30          # radius of the sun's disk in the sun's viewBox (-100..100)
SPOT_SCALE = 3      # sunspots are drawn this much larger than they are, to be seen


def stars():
    """The night stars: the same sequence as the first version of the scene."""
    rnd = random.Random(21)
    out = []
    for _ in range(170):
        x = rnd.uniform(0, 1600)
        rnd.uniform(0, 560)
        y = 560 * (rnd.random() ** 1.6)
        r = rnd.choice([0.6, 0.7, 0.8, 0.9, 1.1, 1.3, 1.6])
        o = round(rnd.uniform(0.45, 1.0), 2)
        cls = ' class="tw tw%d"' % rnd.randint(1, 3) if rnd.random() < 0.18 else ''
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{o}"{cls}/>')
    return "".join(out)


def tree(x, y, h):
    w = h * 0.42
    return (f'<path d="M{x} {y-h} L{x-w*0.55:.1f} {y-h*0.45:.1f} L{x-w*0.3:.1f} {y-h*0.45:.1f} '
            f'L{x-w*0.7:.1f} {y-h*0.05:.1f} L{x-w*0.12:.1f} {y-h*0.05:.1f} L{x-w*0.12:.1f} {y} '
            f'L{x+w*0.12:.1f} {y} L{x+w*0.12:.1f} {y-h*0.05:.1f} L{x+w*0.7:.1f} {y-h*0.05:.1f} '
            f'L{x+w*0.3:.1f} {y-h*0.45:.1f} L{x+w*0.55:.1f} {y-h*0.45:.1f} Z"/>')


def leafy(x, y, h):
    """A broad-leaved tree: a trunk and a round crown of three circles (summer only)."""
    r = h * 0.3
    return (f'<rect x="{x - h * 0.05:.1f}" y="{y - h * 0.45:.1f}" width="{h * 0.1:.1f}" height="{h * 0.45:.1f}"/>'
            f'<circle cx="{x}" cy="{y - h * 0.68:.1f}" r="{r:.1f}"/>'
            f'<circle cx="{x - r * 0.7:.1f}" cy="{y - h * 0.5:.1f}" r="{r * 0.8:.1f}"/>'
            f'<circle cx="{x + r * 0.7:.1f}" cy="{y - h * 0.52:.1f}" r="{r * 0.8:.1f}"/>')


def fireflies():
    """Fireflies over the hills on a summer night, each blinking at its own time."""
    rnd = random.Random(1906)
    out = []
    for _ in range(46):
        x, y = rnd.uniform(0, 1600), rnd.uniform(610, 850)
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.uniform(1.6, 2.6):.1f}" '
                   f'class="ff{rnd.randint(1, 4)}" style="animation-delay:-{rnd.uniform(0, 6):.1f}s"/>')
    return "".join(out)


def wave(rnd, x0, x1, y, amp, n):
    """A smooth wavy line from x0 to x1 around height y, as path commands."""
    pts = [(x0 + (x1 - x0) * i / n, y + rnd.uniform(-amp, amp)) for i in range(n + 1)]
    d = f"M{pts[0][0]:.0f} {pts[0][1]:.0f}"
    for (xa, ya), (xb, yb) in zip(pts, pts[1:]):
        mx = (xa + xb) / 2
        d += f" C {mx:.0f} {ya:.0f} {mx:.0f} {yb:.0f} {xb:.0f} {yb:.0f}"
    return d, pts


def aurora():
    """Three curtains of green light with vertical rays, in a 1600x520 box."""
    rnd = random.Random(7)
    rays = []
    for i in range(260):
        x = rnd.uniform(0, 1600)
        w = rnd.uniform(2, 9)
        rays.append(f'<rect x="{x:.0f}" y="0" width="{w:.1f}" height="520" opacity="{rnd.uniform(.25, 1):.2f}"/>')
    curtains = []
    for k, (base, height, amp, grad) in enumerate([(380, 230, 55, "ag1"), (330, 200, 45, "ag2"),
                                                   (420, 170, 35, "ag1")], start=1):
        top_d, _ = wave(rnd, -100, 1700, base - height, amp, 7)
        bottom, pts = wave(rnd, 1700, -100, base, amp * 0.6, 7)
        d = top_d + " L" + bottom[1:] + " Z"
        curtains.append(f'<g class="curtain c{k}"><path d="{d}" fill="url(#{grad})" mask="url(#rays)" filter="url(#ablur)"/></g>')
    return f'''<div class="aurora">
    <svg viewBox="0 0 1600 520" preserveAspectRatio="none">
      <defs>
        <linearGradient id="ag1" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0" stop-color="#5dffb0" stop-opacity="0"/>
          <stop offset=".12" stop-color="#5dffb0" stop-opacity=".75"/>
          <stop offset=".45" stop-color="#3ee89a" stop-opacity=".35"/>
          <stop offset=".8" stop-color="#9b7cff" stop-opacity=".12"/>
          <stop offset="1" stop-color="#9b7cff" stop-opacity="0"/>
        </linearGradient>
        <linearGradient id="ag2" x1="0" y1="1" x2="0" y2="0">
          <stop offset="0" stop-color="#7dffd0" stop-opacity="0"/>
          <stop offset=".15" stop-color="#7dffd0" stop-opacity=".5"/>
          <stop offset=".6" stop-color="#3ee89a" stop-opacity=".18"/>
          <stop offset="1" stop-color="#3ee89a" stop-opacity="0"/>
        </linearGradient>
        <mask id="rays" maskUnits="userSpaceOnUse" x="0" y="0" width="1600" height="520"><g fill="#fff">{"".join(rays)}</g></mask>
        <filter id="ablur" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="5"/></filter>
      </defs>
      {"".join(curtains)}
    </svg>
  </div>'''


def milkyway():
    """A band of faint light, dust and many small stars, in a 1000x210 box."""
    rnd = random.Random(42)
    small = []
    for _ in range(650):
        x = rnd.uniform(0, 1000)
        y = 105 + rnd.gauss(0, 26) + 14 * math.sin(x / 160)
        r = rnd.choice([0.35, 0.4, 0.5, 0.6, 0.7, 0.9])
        small.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{r}" opacity="{rnd.uniform(.3, .95):.2f}"/>')
    clouds = []
    for _ in range(14):
        x = rnd.uniform(60, 940)
        clouds.append(f'<ellipse cx="{x:.0f}" cy="{105 + 14 * math.sin(x / 160) + rnd.gauss(0, 8):.0f}" '
                      f'rx="{rnd.uniform(40, 110):.0f}" ry="{rnd.uniform(14, 30):.0f}" opacity="{rnd.uniform(.18, .45):.2f}"/>')
    dust_top, _ = wave(rnd, 0, 1000, 100, 6, 6)
    dust_bottom, _ = wave(rnd, 1000, 0, 112, 5, 6)
    return f'''<div class="milkyway">
    <svg viewBox="0 0 1000 210">
      <defs>
        <filter id="mwblur" x="-20%" y="-60%" width="140%" height="220%"><feGaussianBlur stdDeviation="14"/></filter>
        <filter id="mwdust" x="-10%" y="-60%" width="120%" height="220%"><feGaussianBlur stdDeviation="5"/></filter>
      </defs>
      <g filter="url(#mwblur)">
        <ellipse cx="500" cy="105" rx="520" ry="46" fill="#a9bbff" opacity=".16"/>
        <g fill="#dfe6ff">{"".join(clouds)}</g>
        <ellipse cx="610" cy="102" rx="120" ry="34" fill="#ffe3c4" opacity=".2"/>
      </g>
      <path d="{dust_top} L{dust_bottom[1:]} Z" fill="#050b1f" opacity=".55" filter="url(#mwdust)"/>
      <g fill="#fff">{"".join(small)}</g>
    </svg>
  </div>'''


def sun():
    """The sun, with the sunspots of data/sunspots.json drawn by Hugo."""
    return f'''<svg class="sun" viewBox="-100 -100 200 200">
    <defs>
      <radialGradient id="sunglow">
        <stop offset="0" stop-color="var(--sun)" stop-opacity=".95"/>
        <stop offset=".3" stop-color="var(--sun)" stop-opacity=".45"/>
        <stop offset="1" stop-color="var(--sun)" stop-opacity="0"/>
      </radialGradient>
      <radialGradient id="sundisk">
        <stop offset="0" stop-color="var(--sun-core)"/>
        <stop offset=".75" stop-color="var(--sun-core)"/>
        <stop offset="1" stop-color="var(--sun-limb)"/>
      </radialGradient>
      <clipPath id="sunclip"><circle r="{SUN_R}"/></clipPath>
    </defs>
    <circle r="100" fill="url(#sunglow)"/>
    <circle r="{SUN_R}" fill="url(#sundisk)"/>
    {{{{- with hugo.Data.sunspots }}}}
    <g class="spots" clip-path="url(#sunclip)">
      {{{{- range .spots }}}}
      <circle cx="{{{{ mul .x {SUN_R} }}}}" cy="{{{{ mul .y {SUN_R} }}}}" r="{{{{ math.Max 0.45 (mul .r {SUN_R * SPOT_SCALE}) }}}}" class="penumbra"/>
      {{{{- if gt .umbra 0 }}}}<circle cx="{{{{ mul .x {SUN_R} }}}}" cy="{{{{ mul .y {SUN_R} }}}}" r="{{{{ math.Max 0.3 (mul .umbra {SUN_R * SPOT_SCALE}) }}}}" class="umbra"/>{{{{ end }}}}
      {{{{- end }}}}
    </g>
    {{{{- end }}}}
  </svg>'''


def main():
    trees = "".join(tree(x, y, h) for x, y, h in [
        (1040, 734, 46), (1072, 730, 60), (1100, 736, 38), (1268, 708, 52), (1296, 712, 36),
        (182, 770, 44), (214, 766, 58), (240, 772, 34)])
    leafies = "".join(leafy(x, y, h) for x, y, h in [
        (1180, 730, 54), (1336, 714, 44), (296, 778, 48), (130, 776, 38), (980, 742, 40)])
    html = f'''{{{{- /* The solstice scene behind every page. Written by scripts/scene.py:
     change that script and run it, rather than editing this file. */ -}}}}
<div class="scene" aria-hidden="true">
  {aurora()}
  {milkyway()}
  {sun()}
  <svg class="sky" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMax slice">
    <g class="stars" fill="#fff">{stars()}</g>
    <path class="hill h1" d="M0 640 C 180 560 330 590 480 610 C 660 634 760 540 960 560 C 1140 578 1260 640 1420 600 C 1500 580 1560 590 1600 600 L1600 900 L0 900 Z"/>
    <path class="hill h2" d="M0 720 C 160 680 300 700 440 720 C 600 744 760 690 920 690 C 1080 690 1200 730 1320 712 C 1440 694 1540 690 1600 700 L1600 900 L0 900 Z"/>
    <g class="trees">{trees}</g>
    <g class="leafy">{leafies}</g>
    <path class="hill h3" d="M0 790 C 220 760 420 800 640 810 C 860 820 1000 770 1200 768 C 1380 766 1500 800 1600 790 L1600 900 L0 900 Z"/>
    <g class="fireflies">{fireflies()}</g>
  </svg>
</div>
'''
    OUT.write_text(html)
    print(f"written {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
