#!/usr/bin/env python3
"""Find the sunspots in NASA's latest image of the sun, for the day sky.

Takes the latest "HMI Intensitygram, flattened" image of the Solar Dynamics
Observatory (SDO), finds the solar disk and the dark spots on it, and writes
their positions to data/sunspots.json. It also finds the same image in SDO's
archive, which has a lasting address (the "latest" image changes every 15
minutes), so the sun on the site can link to the image its spots come from. The sun on the site draws them, in
the style of the site. Positions and sizes are relative to the disk:
x and y from -1 to 1 (x to the right, y down, north up), r in solar radii.

Runs by itself (make sunspots), and once a day in the GitHub Action
.github/workflows/sunspots.yml.
Needs Pillow and numpy (Debian: python3-pil, python3-numpy).

Image courtesy of NASA/SDO and the AIA, EVE, and HMI science teams.
"""

import datetime
import email.utils
import io
import json
import re
import sys
from collections import deque
from pathlib import Path

import numpy as np
import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent / "sources"))
from web import USER_AGENT  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "sunspots.json"
IMAGE = "https://sdo.gsfc.nasa.gov/assets/img/latest/latest_1024_HMIIF.jpg"
# The archive: one image every 15 minutes, named by the time of observation,
# e.g. browse/2026/12/06/20261206_110000_1024_HMIIF.jpg
ARCHIVE = "https://sdo.gsfc.nasa.gov/assets/img/browse/"
ARCHIVE_NAME = re.compile(r"(\d{8}_\d{6})_1024_HMIIF\.jpg")
CREDIT = "NASA/SDO and the AIA, EVE, and HMI science teams"

PENUMBRA = 0.80   # darker than this fraction of the disk median: part of a spot
UMBRA = 0.50      # darker than this: the dark core of a spot
LIMB = 0.96       # ignore the outermost ring of the disk, where the edge is ragged


def components(mask):
    """Connected areas of a boolean mask (8-neighbours), as lists of (y, x)."""
    seen = np.zeros_like(mask, dtype=bool)
    h, w = mask.shape
    out = []
    for y0, x0 in zip(*np.nonzero(mask)):
        if seen[y0, x0]:
            continue
        pixels, queue = [], deque([(y0, x0)])
        seen[y0, x0] = True
        while queue:
            y, x = queue.popleft()
            pixels.append((y, x))
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        queue.append((ny, nx))
        out.append(pixels)
    return out


def find_spots(img):
    grey = np.asarray(img.convert("L"), dtype=float)
    h, w = grey.shape
    grey[int(h * 0.965):, : int(w * 0.4)] = 0  # the caption in the lower left corner
    disk = grey > 40
    ys, xs = np.nonzero(disk)
    cy, cx = ys.mean(), xs.mean()
    radius = np.sqrt(disk.sum() / np.pi)
    yy, xx = np.mgrid[0:h, 0:w]
    dist = np.hypot(yy - cy, xx - cx) / radius
    inside = dist < LIMB
    median = np.median(grey[inside])
    spot_mask = inside & (grey < PENUMBRA * median)
    spots = []
    for pixels in components(spot_mask):
        if len(pixels) < 3:
            continue  # noise
        py = np.array([p[0] for p in pixels])
        px = np.array([p[1] for p in pixels])
        umbra = int((grey[py, px] < UMBRA * median).sum())
        spots.append({
            "x": round((px.mean() - cx) / radius, 4),
            "y": round((py.mean() - cy) / radius, 4),
            "r": round(np.sqrt(len(pixels) / np.pi) / radius, 4),
            "umbra": round(np.sqrt(umbra / np.pi) / radius, 4),
        })
    spots.sort(key=lambda s: -s["r"])
    return spots, radius


def find_in_archive(content, modified, tries=6):
    """The archive copy of the latest image: the newest archive images from
    before it was put online are compared with it, byte for byte. Returns
    (url, time of observation) or (None, None)."""
    names = []
    for day in (modified.date(), modified.date() - datetime.timedelta(days=1)):
        url = f"{ARCHIVE}{day:%Y/%m/%d}/"
        try:
            resp = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
        except requests.RequestException as e:
            print(f"archive {url} not read: {e}", file=sys.stderr)
            continue
        names += [(datetime.datetime.strptime(m, "%Y%m%d_%H%M%S").replace(tzinfo=datetime.timezone.utc), url + f)
                  for f, m in {(m.group(0), m.group(1)) for m in ARCHIVE_NAME.finditer(resp.text)}]
    for when, url in sorted((n for n in names if n[0] <= modified), reverse=True)[:tries]:
        try:
            resp = requests.get(url, timeout=60, headers={"User-Agent": USER_AGENT})
            resp.raise_for_status()
        except requests.RequestException:
            continue
        if resp.content == content:
            return url, when
    return None, None


def update():
    """Fetch the latest image and write data/sunspots.json. Returns the data."""
    resp = requests.get(IMAGE, timeout=60, headers={"User-Agent": USER_AGENT})
    resp.raise_for_status()
    observed, archive = None, None
    if resp.headers.get("Last-Modified"):
        # The time the image was put online, some 30 minutes after it was taken
        modified = email.utils.parsedate_to_datetime(resp.headers["Last-Modified"]) \
            .astimezone(datetime.timezone.utc)
        archive, when = find_in_archive(resp.content, modified)
        observed = (when or modified).strftime("%Y-%m-%d %H:%M UTC")
    if not archive:
        print("the image was not found in the archive: no link to it", file=sys.stderr)
    spots, radius = find_spots(Image.open(io.BytesIO(resp.content)))
    data = {"observed": observed, "image": IMAGE, "archive": archive, "credit": CREDIT,
            "instrument": "SDO/HMI Intensitygram (flattened)",
            "disk_radius_px": round(float(radius), 1), "spots": spots}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=2) + "\n")
    print(f"written {OUT.relative_to(ROOT)}: {len(spots)} sunspots, observed {observed}", file=sys.stderr)
    return data


if __name__ == "__main__":
    update()
