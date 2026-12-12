"""Wikidata, Wikipedia and Wikimedia Commons: what a Wikimedia user did in the year.

Used for panel 7: edits of very active accounts (for which XTools gives no
exact number, see xtools.py), the Wikipedias a person edits, uploads to
Commons and their licences, and Wikipedia pages (da, de, en, fr, pt) that
hold the DOI of one of the person's works. The usernames come from Wikidata
(P4174, see wikidata.py).

API: MediaWiki Action API, w/api.php: usercontribs, globaluserinfo,
logevents, imageinfo and search
"""

import re
import time
from urllib.parse import quote, urlparse

import requests

import xtools
from web import cli, get_json

WIKIPEDIAS = ["da", "de", "en", "fr", "pt"]   # searched for citations, as in Scholia
CITING_WORKS = 150                             # the most cited works searched for
MAX_CONTRIB_PAGES = 200                        # 200 x 500 = 100,000 edits at most
OPEN_MEDIA_LICENCE = re.compile(r"^(cc0|cc-zero|cc-by(-sa)?(-[0-9.]+)?(-[a-z-]+)?$|pd|public domain)", re.I)


def wiki_api(host, params):
    return get_json(f"https://{host}/w/api.php", dict(params, format="json", formatversion=2))


def wikis(user):
    """The wikis on which the user has edits: [(host, edit count of all years)]."""
    info = wiki_api("meta.wikimedia.org", {"action": "query", "meta": "globaluserinfo",
                                           "guiuser": user, "guiprop": "merged"}) or {}
    return [(urlparse(w.get("url", "")).netloc, w.get("editcount"))
            for w in ((info.get("query") or {}).get("globaluserinfo") or {}).get("merged", [])]


def edits_in_year(host, user, year, max_pages=MAX_CONTRIB_PAGES):
    """Edits of a user on a wiki in the year: XTools when it gives a number,
    else counted from the user's contributions. Returns (count, capped)."""
    try:
        n = xtools.edit_count(host, user, year)
        if n is not None:
            return n, False
    except (requests.RequestException, ValueError):
        pass
    count, params = 0, {"action": "query", "list": "usercontribs", "ucuser": user, "ucdir": "newer",
                        "ucstart": f"{year}-01-01T00:00:00Z", "ucend": f"{year}-12-31T23:59:59Z",
                        "uclimit": 500, "ucprop": "timestamp"}
    for _ in range(max_pages):
        data = wiki_api(host, params) or {}
        time.sleep(1)  # be gentle with the Wikimedia API
        count += len((data.get("query") or {}).get("usercontribs", []))
        if "continue" not in data:
            return count, False
        params = dict(params, **data["continue"])
    return count, True


def commons_uploads(user, year):
    """Files the user uploaded to Wikimedia Commons in the year, with licence and thumbnail."""
    titles, params = [], {"action": "query", "list": "logevents", "letype": "upload", "leuser": user,
                          "lestart": f"{year}-12-31T23:59:59Z", "leend": f"{year}-01-01T00:00:00Z",
                          "lelimit": 500}
    while True:
        data = wiki_api("commons.wikimedia.org", params) or {}
        for e in (data.get("query") or {}).get("logevents", []):
            if e.get("action") == "upload" and e.get("title") not in titles:
                titles.append(e["title"])
        if "continue" not in data or len(titles) > 5000:
            break
        params = dict(params, **data["continue"])
    files = []
    for i in range(0, len(titles), 50):
        data = wiki_api("commons.wikimedia.org", {
            "action": "query", "titles": "|".join(titles[i:i + 50]), "prop": "imageinfo",
            "iiprop": "url|extmetadata", "iiurlwidth": 240,
            "iiextmetadatafilter": "License|LicenseShortName"}) or {}
        for page in (data.get("query") or {}).get("pages", []):
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            lic = (meta.get("License") or {}).get("value") or ""
            files.append({"title": page["title"], "url": info.get("descriptionurl"),
                          "thumb": info.get("thumburl"),
                          "license": (meta.get("LicenseShortName") or {}).get("value") or lic or None,
                          "open": bool(OPEN_MEDIA_LICENCE.match(lic)), "missing": page.get("missing", False)})
    return [f for f in files if not f["missing"]]


def wikipedia_citations(works):
    """Wikipedia pages (in the Wikipedias Scholia searches) that hold the DOI of one
    of the most cited works (OpenAlex works), found with the search of each
    Wikipedia; several DOIs are searched at once, as phrases joined with OR (at
    most 300 characters)."""
    dois = [w["doi"].replace("https://doi.org/", "") for w in
            sorted((w for w in works if w.get("doi")), key=lambda w: -(w.get("cited_by_count") or 0))]
    dois = [d for d in dois if re.match(r"^10\.[^\s/\"]+/[^\s\"]+$", d)][:CITING_WORKS]
    batches, cur = [], []
    for d in dois:
        if cur and len(" OR ".join(f'"{x}"' for x in cur + [d])) > 300:
            batches.append(cur)
            cur = []
        cur.append(d)
    if cur:
        batches.append(cur)
    pages = []
    for lang in WIKIPEDIAS:
        seen = set()
        for b in batches:
            try:
                data = wiki_api(f"{lang}.wikipedia.org", {
                    "action": "query", "list": "search", "srsearch": " OR ".join(f'"{x}"' for x in b),
                    "srnamespace": 0, "srlimit": 500, "srprop": ""}) or {}
            except (requests.RequestException, ValueError):
                continue
            for p in (data.get("query") or {}).get("search", []):
                if p["title"] not in seen:
                    seen.add(p["title"])
                    pages.append({"wiki": lang, "title": p["title"],
                                  "url": f"https://{lang}.wikipedia.org/wiki/{quote(p['title'].replace(' ', '_'))}"})
    return {"pages": pages, "works_searched": len(dois), "wikipedias": WIKIPEDIAS}


if __name__ == "__main__":
    cli(lambda user, year: {"wikis": wikis(user), "commons": commons_uploads(user, year)}, "USER YEAR")
