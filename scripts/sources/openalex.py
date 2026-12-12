"""OpenAlex (CC0): the works of an ORCID, with their citations per year.

Used for panel 1 (works, journal articles, preprints, licences, open access
status, citations in the year, open peer reviews of type peer-review), panel 5
(protocols on protocols.io), panel 7 (the most cited works, whose DOIs are
looked up in Wikipedia) and panels 2 and 3 (datasets and software of any year,
and their citations in the year).

API: https://api.openalex.org/works?filter=author.orcid:{orcid}

Works that OpenAlex wrongly gives to a person are left out by hand, in
exclude.txt.

Environment: OPENALEX_KEY (an API key, for a larger daily budget) and
CONTACT_EMAIL (for the polite pool), both optional.
"""

import os
import re

from common import bare_doi, norm_title
from web import ROOT, cli, get_json, log

OPENALEX = "https://api.openalex.org/works"
OA_FIELDS = ("id,doi,title,type,publication_year,cited_by_count,counts_by_year,"
             "primary_location,open_access")


def params_with_key(params):
    """The parameters with the API key and contact address, when given."""
    if os.environ.get("OPENALEX_KEY"):
        params["api_key"] = os.environ["OPENALEX_KEY"]
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    return params


def author(orcid):
    """The OpenAlex author id (A...) of an ORCID, or None."""
    data = get_json(f"https://api.openalex.org/authors/orcid:{orcid}", params_with_key({"select": "id"})) or {}
    return (data.get("id") or "").rsplit("/", 1)[-1] or None


def works(orcid):
    """All works of an ORCID in OpenAlex (page paging: cursor paging needs a key)."""
    params = params_with_key({"filter": f"author.orcid:{orcid}", "per_page": 200,
                              "select": OA_FIELDS, "page": 1})
    found = []
    while True:
        data = get_json(OPENALEX, params)
        if not data:
            break
        found.extend(data["results"])
        if not data["results"] or len(found) >= min(data["meta"].get("count", 0), 10000):
            break
        params = dict(params, page=params["page"] + 1)
    excluded = excluded_works(orcid)
    if excluded:
        kept = [w for w in found if not work_ids(w) & excluded]
        if len(kept) < len(found):
            log(f"[{orcid}] left out {len(found) - len(kept)} work(s) listed in exclude.txt")
        found = kept
    return found


def work_ids(w):
    """The OpenAlex id (W...) and the DOI of a work, in lower case."""
    ids = {w["id"].rsplit("/", 1)[-1].lower()}
    if w.get("doi"):
        ids.add(bare_doi(w["doi"]))
    return ids


def excluded_works(orcid):
    """Works that OpenAlex wrongly gives to an ORCID, from exclude.txt: the
    ORCID, then the DOI or the OpenAlex id (W...) of the work."""
    path = ROOT / "exclude.txt"
    if not path.exists():
        return set()
    out = set()
    for line in path.read_text().splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and parts[0].replace("https://orcid.org/", "") == orcid:
            for p in parts[1:]:
                p = re.sub(r"^(doi:|openalex:|https?://(dx\.)?doi\.org/|https?://openalex\.org/)", "",
                           p, flags=re.I)
                out.add(p.lower())
    return out


def work_summary(w, cites=None):
    """What a wrap keeps of an OpenAlex work."""
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    out = {
        "title": w.get("title") or "(untitled)",
        "doi": (w.get("doi") or "").replace("https://doi.org/", "") or None,
        "openalex": w["id"],
        "venue": src.get("display_name"),
        "year": w.get("publication_year"),
        "license": loc.get("license"),
    }
    if cites is not None:
        out["citations"] = cites
    return out


def cites_in(w, year):
    """The citations a work received in the year (counts_by_year)."""
    for c in w.get("counts_by_year") or []:
        if c.get("year") == year:
            return c.get("cited_by_count", 0)
    return 0


def dedupe(found):
    """OpenAlex sometimes has a work twice (for example two DOIs of one
    preprint): keep one work per normalised title."""
    seen, out = set(), []
    for w in found:
        key = norm_title(w.get("title") or w["id"])
        if key not in seen:
            seen.add(key)
            out.append(w)
    return out


# Protocols on protocols.io: in OpenAlex they are "preprints", mostly without a
# source, so they are recognised by the DOI prefix of protocols.io.
PROTOCOL_PREFIXES = ("10.17504/",)


def is_protocol(w):
    return (w.get("doi") or "").replace("https://doi.org/", "").lower().startswith(PROTOCOL_PREFIXES)


if __name__ == "__main__":
    cli(lambda orcid, year: [work_summary(w, cites_in(w, year)) for w in works(orcid)
                             if w.get("publication_year") == year], "ORCID YEAR")
