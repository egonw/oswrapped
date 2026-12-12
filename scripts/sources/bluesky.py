"""Bluesky: the posts of an account in the year.

Used for panel 8: posts, replies, reposts and likes in the year, and
followers. The accounts come from Wikidata, the ORCID record and accounts.txt
(see scripts/sections.py).

API: AT Protocol public API, https://public.api.bsky.app/xrpc:
app.bsky.actor.getProfile and app.bsky.feed.getAuthorFeed
"""

import requests

from common import iso_year
from web import cli, get_json


def stats(handle, year, max_pages=40):
    """Posts in the year of a Bluesky account. The text of the top post is not
    quoted when the account asks not to be shown to logged-out visitors (the
    label "!no-unauthenticated")."""
    api = "https://public.api.bsky.app/xrpc"
    try:
        prof = get_json(f"{api}/app.bsky.actor.getProfile", {"actor": handle})
    except (requests.RequestException, ValueError):
        return None
    if not prof or "did" not in prof:
        return None
    posts = reposts = likes = 0
    best = None
    params = {"actor": prof["did"], "limit": 100, "filter": "posts_with_replies"}
    for _ in range(max_pages):
        try:
            page = get_json(f"{api}/app.bsky.feed.getAuthorFeed", params) or {}
        except (requests.RequestException, ValueError):
            break
        feed = page.get("feed", [])
        done = False
        for item in feed:
            post = item.get("post", {})
            reason = item.get("reason")
            if reason:  # a repost by this account, dated by when it was reposted
                if iso_year(reason.get("indexedAt")) == year:
                    reposts += 1
                continue
            y = iso_year((post.get("record") or {}).get("createdAt") or post.get("indexedAt"))
            if y and y > year:
                continue
            if y and y < year:
                done = True
                continue
            posts += 1
            likes += post.get("likeCount", 0)
            score = post.get("likeCount", 0) + post.get("repostCount", 0)
            if best is None or score > best["score"]:
                rkey = post.get("uri", "").rsplit("/", 1)[-1]
                best = {"url": f"https://bsky.app/profile/{handle}/post/{rkey}", "score": score,
                        "favourites": post.get("likeCount", 0),
                        "boosts": post.get("repostCount", 0),
                        "date": ((post.get("record") or {}).get("createdAt") or "")[:10],
                        "text": ((post.get("record") or {}).get("text") or "")[:280]}
        if done or not page.get("cursor"):
            break
        params = dict(params, cursor=page["cursor"])
    if best and any(l.get("val") == "!no-unauthenticated" for l in prof.get("labels") or []):
        best.update(text=None, not_quoted="logged-out")
    return {"handle": handle, "platform": "Bluesky", "url": f"https://bsky.app/profile/{handle}",
            "followers": prof.get("followersCount"), "posts": posts,
            "favourites_received": likes, "boosts_made": reposts, "top_post": best,
            "bridged": handle.endswith(".brid.gy")}


if __name__ == "__main__":
    cli(stats, "HANDLE YEAR")
