"""Mastodon and other fediverse servers: the posts of an account in the year.

Used for panel 8: posts, replies, boosts and favourites in the year,
followers, and the top post. The accounts come from Wikidata, the ORCID
record and accounts.txt (see scripts/sections.py).

API: the Mastodon API of the account's server, api/v1/accounts/lookup and
api/v1/accounts/{id}/statuses
"""

import re

import requests

from common import iso_year
from web import cli, get_json


def stats(handle, year, max_pages=60):
    """Posts in the year of a Mastodon-compatible account (Mastodon, Pixelfed, ...),
    by its handle (user@server).

    All posts are counted, but only a public post can be the top post, and its
    text is not quoted when the account asks to be hidden from search engines
    ("noindex"): the wrap page can be found by them."""
    user, host = handle.rsplit("@", 1)
    base = f"https://{host}/api/v1"
    try:
        acct = get_json(f"{base}/accounts/lookup", {"acct": user})
    except (requests.RequestException, ValueError):
        return None
    if not acct or "id" not in acct:
        return None
    posts = boosts = replies = favs = reblogged = 0
    best = None
    params = {"limit": 40}
    for _ in range(max_pages):
        try:
            page = get_json(f"{base}/accounts/{acct['id']}/statuses", params)
        except (requests.RequestException, ValueError):
            break
        if not page:
            break
        done = False
        for s in page:
            y = iso_year(s.get("created_at"))
            if y and y > year:
                continue
            if y and y < year:
                if not s.get("pinned"):
                    done = True
                continue
            if s.get("reblog"):
                boosts += 1
                continue
            posts += 1
            if s.get("in_reply_to_id"):
                replies += 1
            favs += s.get("favourites_count", 0)
            reblogged += s.get("reblogs_count", 0)
            score = s.get("favourites_count", 0) + s.get("reblogs_count", 0)
            # Unlisted posts are kept out of public timelines by their author: never quoted.
            if s.get("visibility", "public") == "public" and (best is None or score > best["score"]):
                best = {"url": s.get("url"), "score": score,
                        "favourites": s.get("favourites_count", 0),
                        "boosts": s.get("reblogs_count", 0),
                        "date": s.get("created_at", "")[:10],
                        "text": re.sub(r"<[^>]+>", " ", s.get("content") or "").strip()[:280]}
        if done:
            break
        params = {"limit": 40, "max_id": page[-1]["id"]}
    if best and acct.get("noindex"):
        best.update(text=None, not_quoted="noindex")
    return {"handle": handle, "url": acct.get("url"), "platform": "fediverse",
            "followers": acct.get("followers_count"), "posts": posts, "replies": replies,
            "boosts_made": boosts, "favourites_received": favs,
            "boosts_received": reblogged, "top_post": best}


if __name__ == "__main__":
    cli(stats, "USER@SERVER YEAR")
