"""PeerTube servers: the videos of an account or channel in the year.

Used for panel 8: videos in the year and their views. The accounts come from
Wikidata, the ORCID record and accounts.txt (see scripts/sections.py).

API: the PeerTube REST API of the server, api/v1/accounts/{name}/videos and
api/v1/video-channels/{name}/videos
"""

import requests

from common import iso_year
from web import cli, get_json


def stats(handle, year):
    """The videos published in the year by an account or channel (name@server), and their views."""
    name, host = handle.rsplit("@", 1)
    out = {"handle": handle, "platform": "PeerTube", "videos": 0, "views": 0,
           "url": f"https://{host}/a/{name}"}
    for kind in ("accounts", "video-channels"):
        try:
            data = get_json(f"https://{host}/api/v1/{kind}/{name}/videos",
                            {"count": 100, "sort": "-publishedAt"})
        except (requests.RequestException, ValueError):
            continue
        if data and "data" in data:
            vids = [v for v in data["data"] if iso_year(v.get("publishedAt")) == year]
            out["videos"] = len(vids)
            out["views"] = sum(v.get("views", 0) for v in vids)
            if kind == "video-channels":
                out["url"] = f"https://{host}/c/{name}"
            return out
    return None


if __name__ == "__main__":
    cli(stats, "NAME@SERVER YEAR")
