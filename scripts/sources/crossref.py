"""Crossref (open metadata): open peer reviews with a DOI.

Used for panel 1: open peer reviews written by the ORCID and registered at
Crossref (Peer Community In, F1000, eLife, PeerJ, Copernicus, ...), and the
person's works of the year that received open reviews (relation has-review).
BioHackrXiv (biohackrxiv.py) also asks Crossref for the dates of its preprints.

API: https://api.crossref.org/works, filters type:peer-review,orcid:{orcid}
and orcid:{orcid},relation.type:has-review

Environment: CONTACT_EMAIL (for the polite pool), optional.
"""

import os

from web import cli, get_json

CROSSREF = "https://api.crossref.org/works"


def works(params):
    """The items of a Crossref works query (one page)."""
    params = dict(params)
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    data = get_json(CROSSREF, params) or {}
    return (data.get("message") or {}).get("items", [])


def peer_reviews(orcid, year):
    """Open peer reviews registered at Crossref with the reviewer's ORCID: how
    many in all years, and those of the year."""
    items = works({"filter": f"type:peer-review,orcid:{orcid}", "rows": 1000,
                   "select": "DOI,title,publisher,created,relation"})
    out = []
    for it in items:
        created = (it.get("created") or {}).get("date-parts", [[None]])[0][0]
        if created != year:
            continue
        reviewed = [r.get("id") for r in (it.get("relation") or {}).get("is-review-of", [])]
        out.append({"doi": it["DOI"], "title": (it.get("title") or [""])[0],
                    "publisher": it.get("publisher"), "review_of": reviewed})
    return {"total_all_years": len(items), "in_year": out}


def reviewed_works(orcid, year):
    """The person's works published in the year that have open reviews linked at
    Crossref (has-review: F1000Research, Open Research Europe, eLife, ...)."""
    items = works({"filter": f"orcid:{orcid},relation.type:has-review,"
                             f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31",
                   "rows": 1000, "select": "DOI,title,relation,container-title"})
    return [{"doi": it["DOI"].lower(), "title": (it.get("title") or [""])[0],
             "venue": (it.get("container-title") or [None])[0],
             "reviews": [r.get("id") for r in (it.get("relation") or {}).get("has-review", [])],
             "sources": ["Crossref"]} for it in items]


if __name__ == "__main__":
    cli(lambda orcid, year: {"written": peer_reviews(orcid, year),
                             "received": reviewed_works(orcid, year)}, "ORCID YEAR")
