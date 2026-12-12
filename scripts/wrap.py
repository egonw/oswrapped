#!/usr/bin/env python3
"""Collect the "Open Science Wrapped" figures of one or more ORCIDs for a year.

For each ORCID this writes two files:

  data/wraps/<year>/<orcid>.json    the figures, read by Hugo
  content/wraps/<year>/<orcid>.md   a stub page that Hugo renders with them

A wrap that already exists is left alone, unless --force is given.

Answers of web services are cached for a day (see WRAP_CACHE_DIR). With
--fresh, cached answers from before the run are not used: everything is asked
again, once per run (--fresh-since gives the start of the run, as seconds
since 1970, so that several runs share it, as "make wrap FRESH=1" does).

With --only, only the named parts of the wrap are collected (again), each
from its own source, and the rest of the wrap is kept as it is; the wrap is
started if it does not exist yet. A part whose source fails is listed under
"missing" in the wrap. The codes are person, openalex, biohackrxiv, orcid, reviews,
datacite-zenodo, oer, opencitations, repositories, nanopubs, wikimedia, gbif, social and rogue-scholar (several with commas); the
README says which parts and sources each covers. "make wrap" runs them one by
one, so that one failing source does not lose the others.

Usage:
  scripts/wrap.py [--year 2026] [--force] ORCID [ORCID ...]
  scripts/wrap.py [--year 2026] [--force] --file ORCID.txt
  scripts/wrap.py [--year 2026] --only nanopubs ORCID [ORCID ...]
  scripts/wrap.py [--year 2026] --force --fresh ORCID [ORCID ...]

Environment variables (all optional):
  OPENALEX_KEY     OpenAlex API key, for a larger daily budget
  OPENCITATIONS_TOKEN  OpenCitations access token (https://opencitations.net/accesstoken)
  GITHUB_TOKEN     GitHub token, needed for the repositories on GitHub (the
                   GitHub Actions have one)
  CONTACT_EMAIL    contact address for the OpenAlex and Crossref polite pools
  WRAP_CACHE_DIR   where web service answers are cached (default: .cache)
  WRAP_REPORT      a file to which the sources that failed are added, one per
                   line: ORCID, code, service and what went wrong, separated
                   by tabs (scripts/report.py turns it into a message)
"""

import argparse
import datetime
import hashlib
import json
import os
import re
import sys
import time
import tomllib
from collections import Counter
from pathlib import Path
from urllib.parse import quote, urlparse

import requests

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = Path(os.environ.get("WRAP_CACHE_DIR", ROOT / ".cache"))
CACHE_HOURS = 24
# Cached answers written before this time (seconds since 1970) are not used:
# set by --fresh and --fresh-since.
FRESH_SINCE = 0
ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")
# Web services (Wikimedia in particular) ask scripts to say who runs them: the
# User-Agent names the project's repository, the "repo" setting in hugo.toml.
REPO = tomllib.loads((ROOT / "hugo.toml").read_text()).get("params", {}).get("repo", "")
USER_AGENT = f"OpenScienceWrapped/0.1 (+{REPO})" if REPO else "OpenScienceWrapped/0.1"
if os.environ.get("CONTACT_EMAIL"):
    USER_AGENT += f" mailto:{os.environ['CONTACT_EMAIL']}"

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT


def log(*args):
    print(*args, file=sys.stderr)


# ---------------------------------------------------------------- web access


def cached(path):
    """Whether the cached answer in path can be used: less than CACHE_HOURS
    old, and not from before FRESH_SINCE."""
    if not path.exists():
        return False
    mtime = path.stat().st_mtime
    return time.time() - mtime < CACHE_HOURS * 3600 and mtime >= FRESH_SINCE


def get_json(url, params=None, headers=None, cache=True):
    """GET a JSON document, with a disk cache. Returns None on 404."""
    key_src = url + json.dumps(params or {}, sort_keys=True)
    path = CACHE_DIR / (hashlib.sha256(key_src.encode()).hexdigest() + ".json")
    if cache and cached(path):
        return json.loads(path.read_text())
    for attempt in range(5):
        resp = session.get(url, params=params, headers=headers or {}, timeout=60)
        if resp.status_code == 429 or resp.status_code >= 500:
            # wait as long as the server asks (Retry-After), else back off
            wait = resp.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 120) if wait.isdigit() else 2 ** attempt * 3)
            continue
        break
    if resp.status_code == 404:
        data = None
    else:
        resp.raise_for_status()
        data = resp.json()
    if cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return data


def post_json(url, payload, headers=None, cache=True):
    """POST a JSON document (GraphQL) and return the JSON answer, with the disk cache of get_json."""
    key_src = "POST " + url + json.dumps(payload, sort_keys=True)
    path = CACHE_DIR / (hashlib.sha256(key_src.encode()).hexdigest() + ".json")
    if cache and cached(path):
        return json.loads(path.read_text())
    for attempt in range(5):
        resp = session.post(url, json=payload, headers=headers or {}, timeout=60)
        if resp.status_code == 429 or resp.status_code >= 500:
            wait = resp.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 120) if wait.isdigit() else 2 ** attempt * 3)
            continue
        break
    resp.raise_for_status()
    data = resp.json()
    # GraphQL reports errors (a refused token, for example) in a 200 answer:
    # those are not cached, so that the next run asks again.
    if cache and not data.get("errors"):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return data


# ---------------------------------------------------------------- OpenAlex

OPENALEX = "https://api.openalex.org/works"
OA_FIELDS = ("id,doi,title,type,publication_year,cited_by_count,counts_by_year,"
             "primary_location,open_access")


def openalex_author(orcid):
    """The OpenAlex author id (A...) of an ORCID, or None."""
    params = {"select": "id"}
    if os.environ.get("OPENALEX_KEY"):
        params["api_key"] = os.environ["OPENALEX_KEY"]
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    data = get_json(f"https://api.openalex.org/authors/orcid:{orcid}", params) or {}
    return (data.get("id") or "").rsplit("/", 1)[-1] or None


def openalex_works(orcid):
    """All works of an ORCID in OpenAlex (page paging: cursor paging needs a key)."""
    params = {"filter": f"author.orcid:{orcid}", "per_page": 200,
              "select": OA_FIELDS, "page": 1}
    if os.environ.get("OPENALEX_KEY"):
        params["api_key"] = os.environ["OPENALEX_KEY"]
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    works = []
    while True:
        data = get_json(OPENALEX, params)
        if not data:
            break
        works.extend(data["results"])
        if not data["results"] or len(works) >= min(data["meta"].get("count", 0), 10000):
            break
        params = dict(params, page=params["page"] + 1)
    excluded = excluded_works(orcid)
    if excluded:
        kept = [w for w in works if not work_ids(w) & excluded]
        if len(kept) < len(works):
            log(f"[{orcid}] left out {len(works) - len(kept)} work(s) listed in exclude.txt")
        works = kept
    return works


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
    for c in w.get("counts_by_year") or []:
        if c.get("year") == year:
            return c.get("cited_by_count", 0)
    return 0


def dedupe(works):
    """OpenAlex sometimes has a work twice (for example two DOIs of one
    preprint): keep one work per normalised title."""
    seen, out = set(), []
    for w in works:
        key = re.sub(r"\W+", " ", (w.get("title") or w["id"]).lower()).strip()
        if key not in seen:
            seen.add(key)
            out.append(w)
    return out


# Protocols on protocols.io: in OpenAlex they are "preprints", mostly without a
# source, so they are recognised by the DOI prefix of protocols.io.
PROTOCOL_PREFIXES = ("10.17504/",)


def is_protocol(w):
    return (w.get("doi") or "").replace("https://doi.org/", "").lower().startswith(PROTOCOL_PREFIXES)


def bare_doi(doi):
    return (doi or "").replace("https://doi.org/", "").lower()


def articles_section(works, year, blog_dois=()):
    """Section A: journal articles, preprints, citations in the year. Works
    with a DOI of a blog post on Rogue Scholar (blog_dois) are left out: they
    are counted with open social media."""
    blog_dois = set(blog_dois)
    blog_works = [w for w in works if bare_doi(w.get("doi")) in blog_dois]
    works = [w for w in works if bare_doi(w.get("doi")) not in blog_dois]
    in_year = dedupe([w for w in works if w.get("publication_year") == year])

    def source_type(w):
        return ((w.get("primary_location") or {}).get("source") or {}).get("type")

    journal = [w for w in in_year
               if w.get("type") in ("article", "review") and source_type(w) == "journal"]
    cc_by = [w for w in journal
             if ((w.get("primary_location") or {}).get("license") or "") == "cc-by"]
    preprints = [w for w in in_year if w.get("type") == "preprint" and not is_protocol(w)]
    oa_status = Counter((w.get("open_access") or {}).get("oa_status") or "unknown"
                        for w in journal)

    ranked = sorted(works, key=lambda w: cites_in(w, year), reverse=True)
    top = [work_summary(w, cites_in(w, year)) for w in ranked[:5] if cites_in(w, year) > 0]

    return {
        "works_total": len(in_year),
        "journal_articles": len(journal),
        "cc_by_journal_articles": len(cc_by),
        "cc_by_list": [work_summary(w) for w in cc_by],
        "oa_status": dict(oa_status.most_common()),
        "preprints": len(preprints),
        "preprint_list": [work_summary(w) for w in preprints],
        "citations_in_year": sum(cites_in(w, year) for w in works),
        "most_cited_in_year": top,
        "blog_posts_left_out": len([w for w in blog_works if w.get("publication_year") == year]),
    }


# ---------------------------------------------------------------- BioHackrXiv

# OpenAlex (through OSF) misses some BioHackrXiv preprints, but BioHackrXiv
# keeps its own index of the preprints of each author ORCID. It has no dates:
# those come from Crossref, where the DOIs are registered.
BIOHACKRXIV_INDEX = "https://index.biohackrxiv.org/api/v1/listAuthors.json"


def osf_id(doi):
    """The OSF id of a BioHackrXiv DOI, without its version: 10.37044/osf.io/u3fnh_v2 -> u3fnh."""
    return re.sub(r"_v\d+$", "", (doi or "").lower().rstrip("/").split("/")[-1])


def biohackrxiv_preprints(orcid, year):
    """The BioHackrXiv preprints of the ORCID posted in the year."""
    index = get_json(BIOHACKRXIV_INDEX) or {}
    dois = [p["doi"] for a in index.get("authors", []) if a.get("orcid") == orcid
            for p in a.get("preprints", []) if p.get("doi")]
    out = []
    for i in range(0, len(dois), 40):
        params = {"filter": ",".join("doi:" + d for d in dois[i:i + 40]), "rows": 100,
                  "select": "DOI,title,posted,issued,license"}
        if os.environ.get("CONTACT_EMAIL"):
            params["mailto"] = os.environ["CONTACT_EMAIL"]
        data = get_json("https://api.crossref.org/works", params) or {}
        for it in (data.get("message") or {}).get("items", []):
            when = (it.get("posted") or it.get("issued") or {}).get("date-parts", [[None]])[0][0]
            if when != year:
                continue
            urls = [l.get("URL") or "" for l in it.get("license") or []]
            lic = next((m.group(0).replace("licenses/", "cc-").rstrip("/")
                        for u in urls if (m := re.search(r"licenses/(by(-sa|-nc|-nd)*)", u))), None)
            out.append({"title": (it.get("title") or ["(untitled)"])[0], "doi": it["DOI"].lower(),
                        "venue": "BioHackrXiv", "year": when, "license": lic,
                        "source": "BioHackrXiv"})
    return out


def merge_biohackrxiv(wrap):
    """Add the BioHackrXiv preprints that OpenAlex does not have to the preprints
    of the articles section (again: earlier additions are taken out first)."""
    extra, articles = wrap.get("biohackrxiv"), wrap.get("articles")
    if extra is None or not articles or "preprint_list" not in articles:
        return
    pre = [p for p in articles["preprint_list"] if p.get("source") != "BioHackrXiv"]
    norm = lambda t: re.sub(r"\W+", " ", (t or "").lower()).strip()
    ids = {osf_id(p["doi"]) for p in pre if (p.get("doi") or "").startswith("10.37044/")}
    titles = {norm(p.get("title")) for p in pre}
    pre += [p for p in extra if osf_id(p["doi"]) not in ids and norm(p["title"]) not in titles]
    articles["preprint_list"] = pre
    articles["preprints"] = len(pre)


# ---------------------------------------------------------------- peer review


def crossref_reviews(orcid, year):
    """Open peer reviews registered at Crossref with the reviewer's ORCID."""
    params = {"filter": f"type:peer-review,orcid:{orcid}", "rows": 1000,
              "select": "DOI,title,publisher,created,relation"}
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    data = get_json("https://api.crossref.org/works", params) or {}
    items = (data.get("message") or {}).get("items", [])
    out = []
    for it in items:
        created = (it.get("created") or {}).get("date-parts", [[None]])[0][0]
        if created != year:
            continue
        reviewed = [r.get("id") for r in (it.get("relation") or {}).get("is-review-of", [])]
        out.append({"doi": it["DOI"], "title": (it.get("title") or [""])[0],
                    "publisher": it.get("publisher"), "review_of": reviewed})
    return {"total_all_years": len(items), "in_year": out}


def orcid_reviews(orcid, year):
    """Peer review records in the ORCID record (mostly not open reviews)."""
    data = get_json(f"https://pub.orcid.org/v3.0/{orcid}/peer-reviews",
                    headers={"Accept": "application/json"}) or {}
    total, in_year = 0, 0
    for group in data.get("group", []):
        for sub in group.get("peer-review-group", []):
            for r in sub.get("peer-review-summary", []):
                total += 1
                y = ((r.get("completion-date") or {}).get("year") or {}).get("value")
                if y and int(y) == year:
                    in_year += 1
    return {"total_all_years": total, "in_year": in_year}


def reviews_written(crossref, outputs, works, year):
    """Open peer reviews written in the year, merged by DOI: registered at
    Crossref with the reviewer's ORCID (Peer Community In, F1000, Copernicus,
    eLife, ...), published on Zenodo (PREreview and others) or at DataCite as
    peer reviews, and OpenAlex works of type peer-review."""
    out = {}

    def add(doi, title, venue, source, review_of=None):
        key = (doi or title).lower()
        r = out.setdefault(key, {"doi": doi, "title": title or "(untitled)", "venue": venue,
                                 "review_of": review_of or [], "sources": []})
        if source not in r["sources"]:
            r["sources"].append(source)

    for r in crossref["in_year"]:
        add(r["doi"].lower(), r["title"], r["publisher"], "Crossref", r["review_of"])
    for i in outputs:
        if i["type"] == "PeerReview":
            add(i["doi"], i["title"], i["publisher"], i["sources"][0], i.get("reviews_of"))
    for w in works:
        if w.get("type") == "peer-review" and w.get("publication_year") == year:
            s = work_summary(w)
            add((s["doi"] or "").lower() or None, s["title"], s["venue"], "OpenAlex")
    return list(out.values())


def reviews_received(orcid, works, year):
    """The person's works of the year with open peer reviews: reviews linked at
    Crossref (has-review: F1000Research, Open Research Europe, eLife, ...) and
    PREreview reviews of their preprints (on Zenodo)."""
    params = {"filter": f"orcid:{orcid},relation.type:has-review,"
                        f"from-pub-date:{year}-01-01,until-pub-date:{year}-12-31",
              "rows": 1000, "select": "DOI,title,relation,container-title"}
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    out = {}
    data = get_json("https://api.crossref.org/works", params) or {}
    for it in (data.get("message") or {}).get("items", []):
        revs = [r.get("id") for r in (it.get("relation") or {}).get("has-review", [])]
        out[it["DOI"].lower()] = {"doi": it["DOI"].lower(), "title": (it.get("title") or [""])[0],
                                  "venue": (it.get("container-title") or [None])[0],
                                  "reviews": revs, "sources": ["Crossref"]}
    for w in dedupe([w for w in works if w.get("publication_year") == year
                     and w.get("type") == "preprint" and w.get("doi")]):
        doi = w["doi"].replace("https://doi.org/", "").lower()
        try:
            data = get_json("https://zenodo.org/api/records",
                            {"q": f'communities:prereview-reviews AND related.identifier:"{doi}"', "size": 25})
        except (requests.RequestException, ValueError):
            continue
        hits = ((data or {}).get("hits") or {}).get("hits", [])
        if hits:
            r = out.setdefault(doi, {**{k: v for k, v in work_summary(w).items() if k in ("title", "venue")},
                                     "doi": doi, "reviews": [], "sources": []})
            r["reviews"] += [h.get("doi") for h in hits if h.get("doi") not in r["reviews"]]
            r["sources"].append("PREreview")
    return list(out.values())


# ---------------------------------------------------------------- DataCite

DATACITE = "https://api.datacite.org/dois"


def datacite_records(orcid, year):
    params = {"query": f'creators.nameIdentifiers.nameIdentifier:"https://orcid.org/{orcid}"',
              "published": str(year), "page[size]": 500,
              "fields[dois]": "doi,types,titles,rightsList,viewCount,downloadCount,"
                              "citationCount,publisher,relatedIdentifiers,publicationYear"}
    recs = []
    url = DATACITE
    while url:
        data = get_json(url, params) or {}
        recs.extend(data.get("data", []))
        url = (data.get("links") or {}).get("next")
        params = None
    return recs


OPEN_DATA_LICENCE = re.compile(r"^(cc0|cc-zero|cc-by(-sa)?(-[0-9.]+)?(-[a-z]+)?$|odc-(by|odbl|pddl)|pddl|other-open$)", re.I)


def is_open_data_licence(licence):
    """CC0, CC BY, CC BY-SA, Open Data Commons, PDDL and Zenodo's "other (open)"; not NC or ND."""
    return bool(licence and OPEN_DATA_LICENCE.match(licence))


# Zenodo resource types, as the DataCite resourceTypeGeneral they correspond to.
ZENODO_TYPES = {"dataset": "Dataset", "software": "Software", "publication": "Text",
                "poster": "Poster", "presentation": "Presentation", "image": "Image",
                "video": "Audiovisual", "lesson": "InteractiveResource", "event": "Event",
                "workflow": "Workflow", "model": "Model", "physicalobject": "PhysicalObject",
                "computationalnotebook": "ComputationalNotebook"}


def zenodo_records(orcid, year):
    """Every version published in the year of the Zenodo records with the ORCID.

    all_versions=true, so that each release in the year counts and a record
    whose newest version is from a later year is still found. Anonymous
    requests get at most 25 records a page."""
    params = {"q": f'creators.orcid:"{orcid}" AND publication_date:[{year}-01-01 TO {year}-12-31]',
              "all_versions": "true", "size": 25, "sort": "newest"}
    out, url = [], "https://zenodo.org/api/records"
    for _ in range(80):
        data = get_json(url, params) or {}
        out.extend((data.get("hits") or {}).get("hits", []))
        url = (data.get("links") or {}).get("next")
        params = None
        if not url:
            break
    return out


def datacite_items(orcid, year):
    """DataCite records of the year, with versions merged into one item."""
    recs = {r["attributes"]["doi"].lower(): r["attributes"] for r in datacite_records(orcid, year)}
    # Merge versions into the record they are a version of (figshare .vN, Zenodo).
    # Figshare's version DOIs only say they are a previous version of the item DOI.
    def parent(doi):
        rels = recs[doi].get("relatedIdentifiers") or []
        for kinds in (("IsVersionOf", "IsIdenticalTo"), ("IsPreviousVersionOf",)):
            for rel in rels:
                # Not always a string: some records give e.g. a PubMed id as a number
                other = str(rel.get("relatedIdentifier") or "").lower()
                if rel.get("relationType") in kinds and other in recs and other != doi:
                    return other
        return None

    merged = {}
    for doi, a in recs.items():
        target, seen = doi, {doi}
        while (up := parent(target)) and up not in seen:
            target = up
            seen.add(up)
        m = merged.setdefault(target, {"doi": target, "attrs": recs[target], "dois": set(),
                                       "views": 0, "downloads": 0, "citations": 0})
        m["dois"].add(doi)
        m["views"] += a.get("viewCount") or 0
        m["downloads"] += a.get("downloadCount") or 0
        m["citations"] += a.get("citationCount") or 0

    items = []
    for m in merged.values():
        a = m["attrs"]
        lic = [r.get("rightsIdentifier") for r in a.get("rightsList") or [] if r.get("rightsIdentifier")]
        learning = ((a.get("types") or {}).get("resourceType") or "").strip().lower() in LEARNING_TYPES
        if learning and not lic:
            # Many repositories of learning resources give only the licence's URL.
            lic = [licence_id(r.get("rightsUri")) for r in a.get("rightsList") or [] if r.get("rightsUri")]
        items.append({"doi": m["doi"], "dois": m["dois"],
                      "title": ((a.get("titles") or [{}])[0]).get("title", "(untitled)"),
                      "type": (a.get("types") or {}).get("resourceTypeGeneral") or "Other",
                      "publisher": a.get("publisher"), "license": lic[0].lower() if lic else None,
                      "views": m["views"], "downloads": m["downloads"],
                      "citations": m["citations"], "releases": 1, "sources": ["DataCite"]}
                     | ({"learning": True} if learning else {}))
    return items


def zenodo_items(orcid, year):
    """Zenodo records of the year, one item per concept (all its versions)."""
    groups = {}
    for r in zenodo_records(orcid, year):
        concept = (r.get("conceptdoi") or r.get("doi") or str(r.get("id"))).lower()
        groups.setdefault(concept, []).append(r)
    items = []
    for concept, recs in groups.items():
        recs.sort(key=lambda r: r["metadata"].get("publication_date", ""), reverse=True)
        latest = recs[0]
        m = latest["metadata"]
        st = latest.get("stats") or {}
        lic = ((m.get("license") or {}).get("id") or "").lower() or None
        rt = m.get("resource_type") or {}
        rtype = rt.get("type") or "other"
        kind = "PeerReview" if rt.get("subtype") == "peerreview" else ZENODO_TYPES.get(rtype, "Other")
        items.append({"doi": concept, "dois": {concept} | {(r.get("doi") or "").lower() for r in recs},
                      "title": m.get("title") or "(untitled)",
                      "type": kind, "publisher": "Zenodo",
                      "reviews_of": [x.get("identifier") for x in m.get("related_identifiers") or []
                                     if x.get("relation") == "reviews"],
                      "license": lic, "version": m.get("version"),
                      # Zenodo's unique_* count all versions together (version_* only
                      # this one), since the first version was published
                      "views": st.get("unique_views", 0) or 0,
                      "downloads": st.get("unique_downloads", 0) or 0,
                      "citations": 0, "releases": len(recs), "sources": ["Zenodo"]}
                     | ({"learning": True} if rtype == "lesson" else {}))
    return items


def datasets_section(orcid, year):
    """Section B: datasets and software, from DataCite and Zenodo.
    Also returns all the merged research outputs, for section D, and the
    learning resources among them, for open education."""
    items = datacite_items(orcid, year)
    by_doi = {d: i for i in items for d in i["dois"]}
    for z in zenodo_items(orcid, year):
        match = next((by_doi[d] for d in z["dois"] if d in by_doi), None)
        if match is None:
            items.append(z)
            for d in z["dois"]:
                by_doi[d] = z
            continue
        # The same record in both: Zenodo knows the versions, licence and usage best.
        match["sources"].append("Zenodo")
        match["license"] = match["license"] or z["license"]
        match["views"] = max(match["views"], z["views"])
        match["downloads"] = max(match["downloads"], z["downloads"])
        match["releases"] = max(match["releases"], z["releases"])
        if z.get("learning"):
            match["learning"] = True
        if match["type"] == "Other" or z["type"] == "PeerReview":
            match["type"] = z["type"]
            match["reviews_of"] = z.get("reviews_of", [])
    learning = [repository_resource(i) for i in items if i.get("learning")]
    for i in items:
        i.pop("dois", None)
        i.pop("learning", None)

    types = Counter(i["type"] for i in items)
    data_like = [i for i in items if i["type"] in ("Dataset", "Software", "Collection", "Workflow")]
    software = [i for i in items if i["type"] == "Software"]
    open_lic = sum(1 for i in data_like if i["type"] == "Dataset" and is_open_data_licence(i["license"]))
    return {
        "records_total": len(items),
        "types": dict(types.most_common()),
        "datasets": types.get("Dataset", 0),
        "open_datasets": open_lic,
        "software": len(software),
        "software_releases": sum(i["releases"] for i in software),
        "licenses": dict(Counter(i["license"] or "none given" for i in data_like).most_common()),
        "sources": dict(Counter(s for i in items for s in i["sources"])),
        "list": sorted(data_like, key=lambda i: (i["type"], -i["downloads"])),
    }, items, learning


# ---------------------------------------------------------------- citations of data and software

# The OpenCitations Index (Crossref, DataCite, PubMed and OpenAIRE citations),
# which dates each citation by the citing work. An access token is optional
# but asked for: OPENCITATIONS_TOKEN.
OPENCITATIONS = "https://api.opencitations.net/index/v2"


def opencitations_citations(doi):
    """The citations of a DOI in the OpenCitations Index ([] when it has none)."""
    token = os.environ.get("OPENCITATIONS_TOKEN")
    return get_json(f"{OPENCITATIONS}/citations/doi:{doi}",
                    headers={"authorization": token} if token else None) or []


def output_key(doi):
    """Figshare versions (….v2) count as the item they are a version of."""
    return re.sub(r"(figshare\.[\w.]+?)\.v\d+$", r"\1", doi.lower())


def citations_section(orcid, year, data_list):
    """Citations made in the year to the datasets and the software of the ORCID,
    of any year: the OpenAlex works of type dataset and software, and the
    DataCite and Zenodo records of the year (data_list). Each output counts the
    citations dated in the year by OpenCitations, or those of the year in
    OpenAlex (counts_by_year) when that has more: the OpenCitations Index is
    updated in releases and lags behind. Self-citations (an author in common)
    are known from OpenCitations only; they are counted, and also on their own."""
    works = openalex_works(orcid)
    outputs = {}  # key -> (kind, doi, title)
    openalex = Counter()  # key -> citations in the year in OpenAlex
    for w in works:
        kind = {"dataset": "data", "software": "software"}.get(w.get("type"))
        doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
        if kind and doi:
            outputs.setdefault(output_key(doi), (kind, doi, w.get("title") or doi))
            openalex[output_key(doi)] = max(openalex[output_key(doi)], cites_in(w, year))
    for i in data_list or []:
        kind = {"Dataset": "data", "Collection": "data", "Software": "software"}.get(i["type"])
        if kind:
            outputs[output_key(i["doi"])] = (kind, i["doi"].lower(), i["title"])
    groups = {}
    for key, (kind, doi, title) in outputs.items():
        groups.setdefault(key, (kind, title, set()))[2].add(doi)
    for w in works:   # the versions of figshare items in OpenAlex
        doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
        if doi and output_key(doi) in groups:
            groups[output_key(doi)][2].add(doi)

    out = {kind: {"outputs": 0, "citations": 0, "self_citations": 0, "cited": []}
           for kind in ("data", "software")}
    for key, (kind, title, dois) in groups.items():
        citing = {}
        for doi in sorted(dois):
            for c in opencitations_citations(doi):
                if (c.get("creation") or "").startswith(str(year)):
                    citing[c.get("citing")] = c.get("author_sc") == "yes"
        sec = out[kind]
        sec["outputs"] += 1
        own = sum(citing.values())
        n = max(len(citing), openalex[key])
        if n:
            sec["citations"] += n
            sec["self_citations"] += own
            sec["cited"].append({"doi": key, "title": title, "citations": n, "self_citations": own})
    for sec in out.values():
        sec["cited"].sort(key=lambda i: (-i["citations"], i["title"]))
        sec["cited"] = sec["cited"][:10]
    return out


# ---------------------------------------------------------------- Rogue Scholar

# Rogue Scholar (an InvenioRDM repository) archives blogs and gives each post a
# DOI and its authors' ORCIDs. Its search API finds the posts by ORCID.
ROGUE_SCHOLAR = "https://rogue-scholar.org/api/records"


def rogue_scholar_post(r):
    m = r.get("metadata") or {}
    cf = r.get("custom_fields") or {}
    entries = (((r.get("parent") or {}).get("communities") or {}).get("entries")) or []
    blog = next((e.get("metadata") or {} for e in entries
                 if (((e.get("metadata") or {}).get("type")) or {}).get("id") == "blog"), {})
    doi = bare_doi(((r.get("pids") or {}).get("doi") or {}).get("identifier"))
    return {"doi": doi or None,
            "title": m.get("title") or "(untitled)",
            "date": m.get("publication_date") or "",
            "blog": blog.get("title") or (cf.get("journal:journal") or {}).get("title") or "Rogue Scholar",
            "blog_url": blog.get("website") or (r.get("links") or {}).get("self_html"),
            "cited": (cf.get("pidbox:citation_count") or 0) > 0}


def rogue_scholar_posts(orcid):
    """All blog posts in Rogue Scholar with the ORCID among the authors, of any year."""
    params = {"q": f'metadata.creators.person_or_org.identifiers.identifier:"{orcid}"',
              "size": 100, "sort": "newest", "page": 1}
    posts = []
    while True:
        data = get_json(ROGUE_SCHOLAR, params)
        if data is None:
            break
        hits = data.get("hits") or {}
        posts.extend(rogue_scholar_post(r) for r in hits.get("hits") or [])
        total = hits.get("total")
        total = total.get("value", 0) if isinstance(total, dict) else (total or 0)
        if not hits.get("hits") or len(posts) >= min(total, 10000):
            break
        params = dict(params, page=params["page"] + 1)
    return posts


def rogue_scholar_dois(orcid):
    return {p["doi"] for p in rogue_scholar_posts(orcid) if p["doi"]}


def blogs_section(orcid, year, works):
    """Blog posts archived by Rogue Scholar: per blog, the posts of the year and
    the citations made in the year to its posts of any year. As for data and
    software (citations_section), each post counts the citations dated in the
    year by OpenCitations, or those of the year in OpenAlex when that has more.
    Only posts that Rogue Scholar or OpenAlex knows to be cited are looked up."""
    posts = rogue_scholar_posts(orcid)
    openalex = Counter()
    dois = {p["doi"] for p in posts if p["doi"]}
    for w in works:
        doi = bare_doi(w.get("doi"))
        if doi in dois:
            openalex[doi] = max(openalex[doi], cites_in(w, year))
    blogs = {}
    for p in posts:
        b = blogs.setdefault(p["blog"], {"platform": "Rogue Scholar", "handle": p["blog"], "url": p["blog_url"],
                                         "posts": 0, "citations": 0, "self_citations": 0, "cited": []})
        if p["date"].startswith(str(year)):
            b["posts"] += 1
        if not p["doi"] or not (p["cited"] or openalex[p["doi"]]):
            continue
        citing = {}
        for c in opencitations_citations(p["doi"]):
            if (c.get("creation") or "").startswith(str(year)):
                citing[c.get("citing")] = c.get("author_sc") == "yes"
        n = max(len(citing), openalex[p["doi"]])
        if n:
            own = sum(citing.values())
            b["citations"] += n
            b["self_citations"] += own
            b["cited"].append({"doi": p["doi"], "title": p["title"], "date": p["date"],
                               "citations": n, "self_citations": own})
    out = [b for b in blogs.values() if b["posts"] or b["citations"]]
    for b in out:
        b["cited"].sort(key=lambda i: (-i["citations"], i["title"]))
        b["cited"] = b["cited"][:3]
    out.sort(key=lambda b: (-b["posts"], -b["citations"], b["handle"]))
    return {"blogs": out,
            "posts_total": sum(b["posts"] for b in out),
            "citations": sum(b["citations"] for b in out),
            "self_citations": sum(b["self_citations"] for b in out)}


# ---------------------------------------------------------------- open methods


def methods_section(works, outputs, year):
    """Section: open methods. Preregistrations and study registrations, data
    management plans, workflows and computational notebooks (DataCite and
    Zenodo, from the outputs of the data section) and protocols (protocols.io,
    from OpenAlex). Needs no requests of its own."""
    def of(*types):
        return sorted((i for i in outputs if i["type"] in types), key=lambda i: -i["downloads"])
    protocols = dedupe([w for w in works if w.get("publication_year") == year and is_protocol(w)])
    return {
        "registrations": of("StudyRegistration"),
        "protocols": [work_summary(w) for w in protocols],
        "workflows": of("Workflow", "ComputationalNotebook"),
        "plans": of("OutputManagementPlan"),
    }


# ---------------------------------------------------------------- open education

# The free-text resourceType (DataCite) of learning resources, in lower case:
# "Educational resource" (Figshare and the repositories built on it), "Learning
# Object" (university libraries) and a few rarer ones. Zenodo's "lesson" is
# recognised by its own resource type.
LEARNING_TYPES = {"educational resource", "educational resources", "open educational resource",
                  "learning object", "learning resource", "lesson", "course", "course material",
                  "teaching material", "training material", "tutorial"}
# A learning resource counts as open with CC0, CC BY, CC BY-SA or public domain,
# as datasets do (is_open_data_licence), the Public Domain Mark, and the free and
# open source licences that teaching code and texts come with (as free as CC BY
# or CC BY-SA): MIT, BSD, Apache, MPL, the GPL family and the GNU FDL.
OPEN_SOURCE_LICENCE = re.compile(r"^(mit|0bsd|unlicense|bsd-[23]-clause|apache-2\.0|mpl-2\.0|"
                                 r"(a|l)?gpl-[23]\.[01](-only|-or-later)?|gfdl-1\.[23](-only|-or-later)?)$", re.I)
OERSI = "https://oersi.org/resources/api/search/oer_data/_search"
DALIA = "https://search.dalia.education/sparql-api"
DALIA_QUERY = """PREFIX dalia: <https://dalia.education/>
PREFIX dcterms: <http://purl.org/dc/terms/>
PREFIX m4i: <http://w3id.org/nfdi4ing/metadata4ing#>
PREFIX schema: <https://schema.org/>
PREFIX modalia: <https://purl.org/ontology/modalia#>
SELECT ?oer ?title ?url ?license ?date ?type WHERE {
  ?oer dalia:authorUnordered/m4i:orcidId "https://orcid.org/%s" ;
       dcterms:title ?title .
  OPTIONAL { ?oer schema:url ?url }
  OPTIONAL { ?oer dcterms:license ?license }
  OPTIONAL { ?oer schema:datePublished ?date }
  OPTIONAL { ?oer modalia:hasLearningType ?type }
}"""


def licence_id(value):
    """A licence as a short lower-case id (cc-by-4.0, cc-by-sa-3.0-de, cc0-1.0,
    pdm, ...), from a Creative Commons or SPDX URL or an id; None when not given."""
    s = (value or "").strip()
    if not s:
        return None
    m = re.search(r"creativecommons\.org/(licenses|publicdomain)/([a-z-]+)(?:/([0-9.]+))?(?:/([a-z]{2})(?=/|$))?", s, re.I)
    if m:
        kind, ver, port = m.group(2).lower(), m.group(3), m.group(4)
        if m.group(1).lower() == "publicdomain":
            return "cc0-1.0" if kind == "zero" else "pdm"
        return "-".join(x for x in ("cc", kind, ver, port and port.lower()) if x)
    m = re.search(r"spdx\.org/licenses/([\w.+-]+)", s, re.I) or \
        re.search(r"opensource\.org/licenses?/([\w.+-]+)", s, re.I)
    if m:
        return re.sub(r"\.(html?|php)$", "", m.group(1).lower())
    m = re.search(r"gnu\.org/licenses/((?:a|l)?gpl|fdl)-([0-9.]+)", s, re.I)
    if m:
        return f"{'g' if m.group(1).lower() == 'fdl' else ''}{m.group(1).lower()}-{m.group(2).rstrip('.')}"
    if re.search(r"apache\.org/licenses/LICENSE-2\.0", s, re.I):
        return "apache-2.0"
    if "proprietary" in s.lower() or re.search(r"rightsstatements\.org/vocab/InC", s, re.I):
        return "in-copyright" if "rightsstatements" in s.lower() else "proprietary"
    return s.lower()


def is_open_learning_licence(licence):
    """CC0, CC BY, CC BY-SA, public domain, the other open data licences and free
    and open source licences; not NC or ND."""
    return bool(licence) and (is_open_data_licence(licence) or licence in ("pdm", "public-domain")
                              or bool(OPEN_SOURCE_LICENCE.match(licence)))


def zenodo_doi(url):
    """The DOI of a Zenodo record from its address (zenodo.org/records/123), else None."""
    m = re.search(r"zenodo\.org/records?/(\d+)", url or "")
    return f"10.5281/zenodo.{m.group(1)}" if m else None


def url_doi(url):
    """The DOI in a doi.org address or a Zenodo record address, else None."""
    m = re.search(r"doi\.org/(10\.\S+)", url or "", re.I)
    return bare_doi(m.group(1)) if m else zenodo_doi(url)


def repository_resource(i):
    """A learning resource from DataCite or Zenodo (an item of datasets_section)."""
    return {"title": i["title"], "doi": i["doi"], "dois": sorted(i["dois"]),
            "url": f"https://doi.org/{i['doi']}", "license": i["license"],
            "publisher": i.get("publisher"), "kind": None,
            "views": i.get("views", 0), "downloads": i.get("downloads", 0),
            "sources": list(i["sources"])}


def oersi_resources(orcid, year):
    """OERSI, the Open Educational Resources Search Index (twillo, TIB AV-Portal,
    Switch OER, GitHub and more): the resources of the year with this ORCID as creator."""
    query = {"size": 500, "query": {"bool": {"filter": [
        {"terms": {"creator.id": [f"https://orcid.org/{orcid}", f"http://orcid.org/{orcid}"]}},
        {"range": {"datePublished": {"gte": f"{year}-01-01", "lte": f"{year}-12-31"}}}]}}}
    hits = (post_json(OERSI, query).get("hits") or {}).get("hits") or []
    out = []
    for h in hits:
        r = h.get("_source") or {}
        url = r.get("id")
        providers = [((p.get("provider") or {}).get("name")) for p in r.get("mainEntityOfPage") or []]
        kinds = [((t.get("prefLabel") or {}).get("en")) for t in r.get("learningResourceType") or []]
        out.append({"title": r.get("name") or "(untitled)", "url": url, "doi": url_doi(url),
                    "license": licence_id((r.get("license") or {}).get("id")),
                    "publisher": ", ".join(p for p in dict.fromkeys(providers) if p) or None,
                    "kind": next((k for k in kinds if k), None), "sources": ["OERSI"]})
    return out


def dalia_kind(iri):
    """A learning type of DALIA as words: …#Lecture → Lecture, …/PodcastSeries → Podcast series."""
    name = re.split(r"[#/]", iri or "")[-1]
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).split()
    return " ".join([words[0]] + [w.lower() for w in words[1:]]) if words else None


def dalia_resources(orcid, year):
    """DALIA, the knowledge graph of learning resources on research data management
    (SPARQL): the resources of the year with this ORCID among the authors."""
    data = get_json(DALIA, {"query": DALIA_QUERY % orcid},
                    headers={"Accept": "application/sparql-results+json"}) or {}
    rows = (data.get("results") or {}).get("bindings")
    if rows is None:
        raise ValueError("DALIA gave no SPARQL results")
    found = {}
    for b in rows:
        v = {k: x["value"] for k, x in b.items()}
        if not v.get("date", "").startswith(str(year)):
            continue
        r = found.setdefault(v["oer"], {"title": v["title"], "url": None, "doi": None, "license": None,
                                        "publisher": None, "kind": None, "sources": ["DALIA"]})
        if v.get("url") and (r["url"] is None or url_doi(v["url"])):
            r["url"], r["doi"] = v["url"], url_doi(v["url"]) or r["doi"]
        r["license"] = r["license"] or licence_id(v.get("license"))
        r["kind"] = r["kind"] or dalia_kind(v.get("type"))
    for oer, r in found.items():
        r["url"] = r["url"] or oer
    return list(found.values())


def merge_education(wrap):
    """The open education section from the learning resources of each source
    (DataCite and Zenodo, OERSI, DALIA), with each resource once: the same DOI
    (any version), address or title is the same resource. Done again after
    every update of one of these sources."""
    ed = wrap.get("education")
    if not ed:
        return
    norm = lambda t: re.sub(r"\W+", " ", (t or "").lower()).strip()

    def keys(r):
        ks = {("doi", d) for d in [r.get("doi")] + list(r.get("dois") or []) if d}
        if r.get("url"):
            ks.add(("url", r["url"].lower().rstrip("/").split("://")[-1]))
        if norm(r.get("title")) not in ("", "untitled"):
            ks.add(("title", norm(r.get("title"))))
        return ks

    merged, index = [], {}
    for group in ("repositories", "oersi", "dalia"):
        for r in ed.get(group) or []:
            ks = keys(r)
            m = next((index[k] for k in ks if k in index), None)
            if m is None:
                m = {k: v for k, v in r.items() if k != "dois"}
                m["sources"] = list(r["sources"])
                merged.append(m)
            else:
                m["sources"] += [s for s in r["sources"] if s not in m["sources"]]
                for f in ("doi", "license", "publisher", "kind"):
                    m[f] = m.get(f) or r.get(f)
            for k in ks:
                index.setdefault(k, m)
    for m in merged:
        m["open"] = is_open_learning_licence(m.get("license"))
    merged.sort(key=lambda m: (not m["open"], -(m.get("downloads") or 0), norm(m["title"])))
    ed["list"] = merged
    ed["resources"] = len(merged)
    ed["open"] = sum(1 for m in merged if m["open"])
    ed["downloads"] = sum(m.get("downloads") or 0 for m in merged if m["open"])


# ---------------------------------------------------------------- open knowledge (Wikimedia)

WIKIPEDIAS = ["da", "de", "en", "fr", "pt"]   # searched for citations, as in Scholia
CITING_WORKS = 150                             # the most cited works searched for
MAX_CONTRIB_PAGES = 200                        # 200 x 500 = 100,000 edits at most
OPEN_MEDIA_LICENCE = re.compile(r"^(cc0|cc-zero|cc-by(-sa)?(-[0-9.]+)?(-[a-z-]+)?$|pd|public domain)", re.I)


def wiki_api(host, params):
    return get_json(f"https://{host}/w/api.php", dict(params, format="json", formatversion=2))


def edits_in_year(host, user, year, max_pages=MAX_CONTRIB_PAGES):
    """Edits of a user on a wiki in the year: XTools when it gives a number,
    else counted from the user's contributions. Returns (count, capped)."""
    try:
        x = get_json(f"https://xtools.wmcloud.org/api/user/simple_editcount/{host}/"
                     f"{quote(user)}/all/{year}-01-01/{year}-12-31")
        if x and x.get("live_edit_count") is not None and not x.get("approximate"):
            return x["live_edit_count"] + (x.get("deleted_edit_count") or 0), False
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
    of the most cited works, found with the search of each Wikipedia; several DOIs
    are searched at once, as phrases joined with OR (at most 300 characters)."""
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


def gbif_data(orcid, year):
    """GBIF occurrences counts and identifications based on ORCID."""
    stats = {"occurrences": 0, "identifications": 0}
    # Occurrences
    params = {"recordedById": f"https://orcid.org/{orcid}", "year": f"{year}", "limit": "0"}
    data = get_json(f"https://api.gbif.org/v1/occurrence/search", params)
    stats["occurrences"] = data.get("count") or 0
    # Identifications
    params = {"identifiedById": f"https://orcid.org/{orcid}", "year": f"{year}", "limit": "0"}
    data = get_json(f"https://api.gbif.org/v1/occurrence/search", params)
    stats["identifications"] = data.get("count") or 0
    return stats


def knowledge_section(wd, works, year):
    """Section: open knowledge. Edits to Wikidata and Wikipedia, openly licensed
    uploads to Wikimedia Commons, and Wikipedia pages that cite the person's
    works. The Wikimedia usernames come from the Wikidata item (P4174)."""
    users = sorted(u.strip().replace(" ", "_") for u in wd.get("wmuser") or [] if u.strip())
    out = {"usernames": [u.replace("_", " ") for u in users], "wikidata_edits": 0, "wikidata_capped": False,
           "wikipedia_edits": 0, "wikipedias": [], "commons": [], "citations": None}
    per_wiki = {}
    for user in users:
        try:
            info = wiki_api("meta.wikimedia.org", {"action": "query", "meta": "globaluserinfo",
                                                   "guiuser": user, "guiprop": "merged"}) or {}
        except (requests.RequestException, ValueError):
            continue
        for w in ((info.get("query") or {}).get("globaluserinfo") or {}).get("merged", []):
            host = urlparse(w.get("url", "")).netloc
            if not w.get("editcount") or not host:
                continue
            if host == "www.wikidata.org":
                n, capped = edits_in_year(host, user, year)
                out["wikidata_edits"] += n
                out["wikidata_capped"] = out["wikidata_capped"] or capped
            elif host.endswith(".wikipedia.org"):
                n, capped = edits_in_year(host, user, year, max_pages=20)
                if n:
                    per_wiki[host] = per_wiki.get(host, 0) + n
        try:
            out["commons"] += commons_uploads(user, year)
        except (requests.RequestException, ValueError) as e:
            log(f"Commons uploads of {user} not found: {e}")
    out["wikipedias"] = [{"wiki": h.split(".")[0], "host": h, "edits": n}
                         for h, n in sorted(per_wiki.items(), key=lambda kv: -kv[1])]
    out["wikipedia_edits"] = sum(per_wiki.values())
    out["commons_open"] = sum(1 for f in out["commons"] if f["open"])
    try:
        out["citations"] = wikipedia_citations(works)
    except (requests.RequestException, ValueError) as e:
        log(f"Wikipedia citations not found: {e}")
    return out


# ---------------------------------------------------------------- talks, posters, nanopubs

# Nanopub Query, through the Nanopub Router, which sends each request to a
# healthy query instance (see https://github.com/knowledgepixels/nanopub-skill).
NANOPUB_META = "https://router.knowledgepixels.com/query/repo/meta"

# The nanopubs of a user: signed by the ORCID, or, when unsigned by anyone,
# with the ORCID as creator. Invalidated (superseded or retracted) nanopubs and
# retractions are left out. This is the logic of the published query
# "Get latest nanopublications by user" (RApT0O5Trs4SmBIKkhx7WsTktpeO3rNnD-yQSrRx0dJgk),
# without its limit of 100 and for one year.
NANOPUB_QUERY = """prefix npa: <http://purl.org/nanopub/admin/>
prefix npx: <http://purl.org/nanopub/x/>
prefix xsd: <http://www.w3.org/2001/XMLSchema#>
prefix dct: <http://purl.org/dc/terms/>
prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#>
select ?np ?date ?label ?type where {{
  graph npa:graph {{
    ?np npa:hasValidSignatureForPublicKey ?pubkey .
    ?np dct:created ?date .
    filter(?date >= "{year}-01-01T00:00:00Z"^^xsd:dateTime && ?date < "{next}-01-01T00:00:00Z"^^xsd:dateTime)
    filter not exists {{ ?npx npx:invalidates ?np ; npa:hasValidSignatureForPublicKey ?pubkey . }}
    filter not exists {{ ?np npx:hasNanopubType npx:retracts . }}
    optional {{ ?np rdfs:label ?label }}
    optional {{ ?np npx:hasNanopubType ?type }}
  }}
  {{ graph npa:graph {{ ?np npx:signedBy <https://orcid.org/{orcid}> . }} }}
  union
  {{ filter not exists {{ graph npa:graph {{ ?np npx:signedBy ?anyuser . }} }}
    graph npa:graph {{ ?np dct:creator <https://orcid.org/{orcid}> . }} }}
}} order by desc(?date)"""

# Readable names for common nanopub types; others are shown by their local name.
NANOPUB_TYPES = {
    "http://purl.org/spar/cito/cites": "citations (CiTO)",
    "http://www.w3.org/2000/01/rdf-schema#comment": "comments",
    "http://www.wikidata.org/entity/P1344": "event participations",
    "https://w3id.org/kpxl/gen/terms/hasObserver": "event observations",
    "https://w3id.org/np/o/ntemplate/AssertionTemplate": "assertion templates",
    "https://schema.org/CreativeWork": "creative works",
    "http://purl.org/spar/fabio/ScholarlyWork": "scholarly works",
    "http://purl.org/nanopub/x/declaredBy": "introductions",
}


def nanopubs(orcid, year, strict=False):
    """The nanopubs of the year; None when Nanopub Query fails (or, with
    strict, its error is raised)."""
    query = NANOPUB_QUERY.format(year=year, next=year + 1, orcid=orcid)
    try:
        data = get_json(NANOPUB_META, {"query": query},
                        headers={"Accept": "application/sparql-results+json"})
    except (requests.RequestException, ValueError) as e:
        if strict:
            raise
        log(f"[{orcid}] Nanopub Query failed: {e}")
        return None
    rows = ((data or {}).get("results") or {}).get("bindings", [])
    pubs, types = {}, Counter()
    for r in rows:
        uri = r["np"]["value"]
        p = pubs.setdefault(uri, {"uri": uri, "date": r["date"]["value"][:10],
                                  "label": (r.get("label") or {}).get("value"), "types": []})
        t = (r.get("type") or {}).get("value")
        if t and t not in p["types"]:
            p["types"].append(t)
    for p in pubs.values():
        for t in p["types"]:
            types[NANOPUB_TYPES.get(t) or re.split(r"[/#]", t)[-1]] += 1
    return {"total": len(pubs), "types": dict(types.most_common()),
            "latest": list(pubs.values())[:15]}


def outreach_section(orcid, year, outputs, with_nanopubs=True):
    """Section D: presentation slide decks and posters on Zenodo or any other
    repository that registers its DOIs at DataCite (Figshare, OSF, ...), and nanopubs."""
    slides = sorted((i for i in outputs if i["type"] == "Presentation"), key=lambda i: -(i.get("downloads") or 0))
    posters = sorted((i for i in outputs if i["type"] == "Poster"), key=lambda i: -(i.get("downloads") or 0))
    out = {"presentations": len(slides), "presentation_list": slides,
           "posters": len(posters), "poster_list": posters}
    if with_nanopubs:
        out["nanopubs"] = nanopubs(orcid, year)
    return out


# ---------------------------------------------------------------- accounts


def orcid_person(orcid):
    return get_json(f"https://pub.orcid.org/v3.0/{orcid}/person",
                    headers={"Accept": "application/json"}) or {}


def wikidata_person(orcid):
    query = f"""SELECT ?item ?itemLabel ?mastodon ?peertube ?bluesky ?fediverse ?wmuser WHERE {{
  ?item wdt:P496 "{orcid}" .
  OPTIONAL {{ ?item wdt:P4033 ?mastodon }}
  OPTIONAL {{ ?item wdt:P12622 ?peertube }}
  OPTIONAL {{ ?item wdt:P12361 ?bluesky }}
  OPTIONAL {{ ?item wdt:P14793 ?fediverse }}
  OPTIONAL {{ ?item wdt:P4174 ?wmuser }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" }}
}}"""
    data = get_json("https://query.wikidata.org/sparql", {"query": query},
                    headers={"Accept": "application/sparql-results+json"}) or {}
    rows = (data.get("results") or {}).get("bindings", [])
    out = {"item": None, "label": None, "mastodon": set(), "peertube": set(),
           "bluesky": set(), "fediverse": set(), "wmuser": set()}
    for r in rows:
        out["item"] = r["item"]["value"].rsplit("/", 1)[-1]
        out["label"] = r.get("itemLabel", {}).get("value")
        for k in ("mastodon", "peertube", "bluesky", "fediverse", "wmuser"):
            if k in r:
                out[k].add(r[k]["value"])
    return out


def handle_from_url(url):
    """Turn a profile URL into (kind, handle), or None."""
    u = urlparse(url.strip())
    host, path = u.netloc.lower(), u.path.rstrip("/")
    if host in ("bsky.app", "www.bsky.app"):
        m = re.match(r"^/profile/([^/]+)$", path)
        return ("bluesky", m.group(1)) if m else None
    m = re.match(r"^/@([A-Za-z0-9_.-]+)$", path)
    if m and host:
        return ("fediverse", f"{m.group(1)}@{host}")
    m = re.match(r"^/(?:a|c|accounts|video-channels)/([A-Za-z0-9_.-]+)(?:/videos)?$", path)
    if m and host:
        return ("peertube", f"{m.group(1)}@{host}")
    return None


def normalise_handle(h):
    h = h.strip().lstrip("@")
    if h.startswith("http"):
        parsed = handle_from_url(h)
        return parsed[1] if parsed else None
    return h if "@" in h else None


def manual_accounts(orcid):
    """Profile addresses for an ORCID in accounts.txt (ORCID, then address)."""
    path = ROOT / "accounts.txt"
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        parts = line.split("#", 1)[0].split()
        if len(parts) >= 2 and parts[0].replace("https://orcid.org/", "") == orcid:
            out.extend(parts[1:])
    return out


def find_accounts(orcid, wd):
    """Collect account handles from Wikidata, the ORCID record and accounts.txt."""
    accounts = {"fediverse": {}, "peertube": {}, "bluesky": {}}

    def add(kind, handle, source):
        # Bridgy Fed bridges (handle.ap.brid.gy, name@bsky.brid.gy) only mirror
        # another account, so they are left out.
        if not handle or handle.lower().rstrip(".").endswith("brid.gy"):
            return
        key = handle.lower()
        accounts[kind].setdefault(key, {"handle": handle, "sources": []})
        if source not in accounts[kind][key]["sources"]:
            accounts[kind][key]["sources"].append(source)

    for h in wd["mastodon"] | wd["fediverse"]:
        add("fediverse", normalise_handle(h), "Wikidata")
    for h in wd["peertube"]:
        add("peertube", normalise_handle(h), "Wikidata")
    for h in wd["bluesky"]:
        add("bluesky", h.strip().lstrip("@"), "Wikidata")

    for url in manual_accounts(orcid):
        parsed = handle_from_url(url)
        if parsed:
            add(parsed[0], parsed[1], "added by hand")
        else:
            log(f"[{orcid}] accounts.txt: not a profile address I know: {url}")

    person = orcid_person(orcid)
    for ru in ((person.get("researcher-urls") or {}).get("researcher-url") or []):
        parsed = handle_from_url((ru.get("url") or {}).get("value", ""))
        if parsed:
            add(parsed[0], parsed[1], "ORCID")
    return accounts, person


# ---------------------------------------------------------------- code repositories

FORGES = {"github": "github.com", "gitlab": "gitlab.com", "codeberg": "codeberg.org"}


def forge_accounts(orcid):
    """GitHub, GitLab and Codeberg usernames: from Wikidata (P2037, P8827,
    P12045), the websites in the ORCID record and accounts.txt."""
    query = f"""SELECT ?github ?gitlab ?codeberg WHERE {{
  ?item wdt:P496 "{orcid}" .
  OPTIONAL {{ ?item wdt:P2037 ?github }}
  OPTIONAL {{ ?item wdt:P8827 ?gitlab }}
  OPTIONAL {{ ?item wdt:P12045 ?codeberg }}
}}"""
    data = get_json("https://query.wikidata.org/sparql", {"query": query},
                    headers={"Accept": "application/sparql-results+json"}) or {}
    found = {}

    def add(forge, user, source):
        user = user.strip().strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", user):
            return
        acc = found.setdefault((forge, user.lower()), {"forge": forge, "user": user, "sources": []})
        if source not in acc["sources"]:
            acc["sources"].append(source)

    for r in (data.get("results") or {}).get("bindings", []):
        for forge in FORGES:
            if forge in r:
                add(forge, r[forge]["value"], "Wikidata")
    hosts = {h: f for f, h in FORGES.items()}
    urls = [((ru.get("url") or {}).get("value") or "") for ru in
            ((orcid_person(orcid).get("researcher-urls") or {}).get("researcher-url") or [])]
    for source, addresses in (("ORCID", urls), ("added by hand", manual_accounts(orcid))):
        for url in addresses:
            u = urlparse(url.strip())
            parts = [x for x in u.path.split("/") if x]
            forge = hosts.get(u.netloc.lower().removeprefix("www."))
            if forge and len(parts) == 1:
                add(forge, parts[0], source)
    return list(found.values())


def github_repositories(user, year):
    """The public GitHub repositories the user committed to or opened pull
    requests in during the year, and whether they have a CITATION.cff. Needs
    a token (GITHUB_TOKEN): GitHub's GraphQL API asks for one."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("GitHub needs a token (GITHUB_TOKEN)")
    repo = ("repository { nameWithOwner url isPrivate isFork "
            "cff: object(expression: \"HEAD:CITATION.cff\") { id } }")
    query = f"""query($login: String!, $from: DateTime!, $to: DateTime!) {{
  user(login: $login) {{ contributionsCollection(from: $from, to: $to) {{
    commitContributionsByRepository(maxRepositories: 100) {{ contributions {{ totalCount }} {repo} }}
    pullRequestContributionsByRepository(maxRepositories: 100) {{ contributions {{ totalCount }} {repo} }}
  }} }} }}"""
    data = post_json("https://api.github.com/graphql",
                     {"query": query, "variables": {"login": user, "from": f"{year}-01-01T00:00:00Z",
                                                    "to": f"{year}-12-31T23:59:59Z"}},
                     headers={"Authorization": f"bearer {token}"})
    if data.get("errors") and not (data.get("data") or {}).get("user"):
        if any(e.get("type") == "NOT_FOUND" for e in data["errors"]):
            return []
        raise ValueError(f"GitHub: {data['errors'][0].get('message')}")
    coll = ((data.get("data") or {}).get("user") or {}).get("contributionsCollection") or {}
    out = {}
    for kind in ("commitContributionsByRepository", "pullRequestContributionsByRepository"):
        for c in coll.get(kind) or []:
            r = c["repository"]
            if r["isPrivate"]:
                continue
            item = out.setdefault(r["nameWithOwner"].lower(), {
                "forge": "GitHub", "name": r["nameWithOwner"], "url": r["url"],
                "fork": r["isFork"], "citation_cff": bool(r.get("cff")), "contributions": 0})
            item["contributions"] += c["contributions"]["totalCount"]
    return list(out.values())


def gitlab_repositories(user, year, base="https://gitlab.com/api/v4", max_pages=20):
    """The public gitlab.com projects the user pushed to or opened merge requests in during the year."""
    users = get_json(f"{base}/users", {"username": user}) or []
    if not users:
        return []
    counts = Counter()
    for page in range(1, max_pages + 1):
        events = get_json(f"{base}/users/{users[0]['id']}/events",
                          {"after": f"{year - 1}-12-31", "before": f"{year + 1}-01-01",
                           "per_page": 100, "page": page}) or []
        for e in events:
            action = e.get("action_name") or ""
            if e.get("project_id") and (action.startswith("pushed") or
                                        (action == "opened" and e.get("target_type") == "MergeRequest")):
                counts[e["project_id"]] += (e.get("push_data") or {}).get("commit_count") or 1
        if len(events) < 100:
            break
    out = []
    for pid, n in counts.items():
        p = get_json(f"{base}/projects/{pid}")
        if not p or p.get("visibility") != "public":
            continue
        cff = p.get("default_branch") and get_json(
            f"{base}/projects/{pid}/repository/files/CITATION.cff", {"ref": p["default_branch"]})
        out.append({"forge": "GitLab", "name": p["path_with_namespace"], "url": p["web_url"],
                    "fork": bool(p.get("forked_from_project")), "citation_cff": bool(cff),
                    "contributions": n})
    return out


def codeberg_repositories(user, year, base="https://codeberg.org/api/v1", max_pages=40):
    """The public Codeberg repositories the user pushed to or opened pull requests in during the year."""
    if not get_json(f"{base}/users/{user}"):
        return []
    counts = Counter()
    for page in range(1, max_pages + 1):
        feed = get_json(f"{base}/users/{user}/activities/feeds",
                        {"only-performed-by": "true", "limit": 50, "page": page}) or []
        older = False
        for a in feed:
            y = iso_year(a.get("created"))
            if y and y < year:
                older = True
                continue
            if y == year and a.get("op_type") in ("commit_repo", "create_pull_request") and a.get("repo"):
                counts[a["repo"]["full_name"]] += 1
        if older or len(feed) < 50:
            break
    out = []
    for name, n in counts.items():
        r = get_json(f"{base}/repos/{name}")
        if not r or r.get("private"):
            continue
        cff = get_json(f"{base}/repos/{name}/contents/CITATION.cff")
        out.append({"forge": "Codeberg", "name": r["full_name"], "url": r["html_url"],
                    "fork": bool(r.get("fork")), "citation_cff": bool(cff), "contributions": n})
    return out


def repositories_section(orcid, year):
    """Section: the public repositories on GitHub, GitLab and Codeberg worked on
    in the year (commits, pull or merge requests), and which have a CITATION.cff."""
    accounts = forge_accounts(orcid)
    fetch = {"github": github_repositories, "gitlab": gitlab_repositories, "codeberg": codeberg_repositories}
    # A repository with the same owner and name on more than one forge (a
    # mirror) counts once, with a CITATION.cff when one of them has it.
    repos = {}
    for acc in accounts:
        for r in fetch[acc["forge"]](acc["user"], year):
            known = repos.get(r["name"].lower())
            if known is None:
                repos[r["name"].lower()] = dict(r, mirrors=[])
            elif r["forge"] != known["forge"] and r["url"] not in known["mirrors"]:
                known["mirrors"].append(r["url"])
                known["citation_cff"] = known["citation_cff"] or r["citation_cff"]
                known["contributions"] += r["contributions"]
    listed = sorted(repos.values(), key=lambda r: (not r["citation_cff"], -r["contributions"], r["name"].lower()))
    return {"accounts": accounts, "repositories": len(listed),
            "with_citation_cff": sum(r["citation_cff"] for r in listed), "list": listed}


def iso_year(ts):
    return int(ts[:4]) if ts else None


def mastodon_stats(handle, year, max_pages=60):
    """Posts in the year of a Mastodon-compatible account (Mastodon, Pixelfed, ...).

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


def peertube_stats(handle, year):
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


def bluesky_stats(handle, year, max_pages=40):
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


def social_section(accounts, year):
    out = []
    for key, a in accounts["fediverse"].items():
        s = mastodon_stats(a["handle"], year)
        if s:
            s["sources"] = a["sources"]
            out.append(s)
    for key, a in accounts["peertube"].items():
        s = peertube_stats(a["handle"], year)
        if s:
            s["sources"] = a["sources"]
            out.append(s)
    for key, a in accounts["bluesky"].items():
        s = bluesky_stats(a["handle"], year)
        if s:
            s["sources"] = a["sources"]
            out.append(s)
    own = [a for a in out if not a.get("bridged")]  # none since bridges are left out; kept for old wraps
    return {"accounts": out,
            "posts_total": sum(a.get("posts", 0) for a in own),
            "videos_total": sum(a.get("videos", 0) for a in out)}


# ---------------------------------------------------------------- main


def today():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def now():
    """The time a wrap is started, in UTC: "created", never changed afterwards
    (the front page shows the latest wraps by it)."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def person_name(person, wd, orcid):
    name = person.get("name") or {}
    given = ((name.get("given-names") or {}).get("value") or "").strip()
    family = ((name.get("family-name") or {}).get("value") or "").strip()
    credit = ((name.get("credit-name") or {}).get("value") or "").strip()
    return credit or " ".join(p for p in (given, family) if p) or wd.get("label") or orcid


def make_wrap(orcid, year):
    log(f"[{orcid}] Wikidata and ORCID")
    wd = wikidata_person(orcid)
    accounts, person = find_accounts(orcid, wd)
    log(f"[{orcid}] OpenAlex")
    works = openalex_works(orcid)
    log(f"[{orcid}] Rogue Scholar")
    try:
        blogs = blogs_section(orcid, year, works)
        blog_dois = rogue_scholar_dois(orcid)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] Rogue Scholar could not be asked: {e}")
        blogs, blog_dois = None, set()
    log(f"[{orcid}] Crossref and ORCID peer reviews")
    reviews = {"crossref": crossref_reviews(orcid, year), "orcid": orcid_reviews(orcid, year),
               "received": reviews_received(orcid, works, year)}
    log(f"[{orcid}] DataCite and Zenodo")
    data, outputs, learning = datasets_section(orcid, year)
    reviews["written"] = reviews_written(reviews["crossref"], outputs, works, year)
    log(f"[{orcid}] OpenCitations")
    citations = citations_section(orcid, year, data["list"])
    log(f"[{orcid}] Nanopublications")
    outreach = outreach_section(orcid, year, outputs)
    methods = methods_section(works, outputs, year)
    education = {"repositories": learning}
    log(f"[{orcid}] OERSI and DALIA")
    try:
        education.update(oersi=oersi_resources(orcid, year), dalia=dalia_resources(orcid, year))
        oer_failed = False
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] OERSI or DALIA could not be asked: {e}")
        oer_failed = True
    log(f"[{orcid}] Wikidata, Wikipedia and Wikimedia Commons")
    try:
        knowledge = knowledge_section(wd, works, year)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] Wikimedia could not be asked: {e}")
        knowledge = None
    log(f"[{orcid}] GBIF")
    try:
        gbif = gbif_data(orcid, year)
        knowledge = dict(knowledge or {}, gbif=gbif)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] GBIF could not be asked: {e}")
    log(f"[{orcid}] Code repositories")
    try:
        repositories = repositories_section(orcid, year)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] Code repositories could not be asked: {e}")
        repositories = None
    log(f"[{orcid}] Social media")
    social = social_section(accounts, year)
    log(f"[{orcid}] BioHackrXiv")
    try:
        bhx = biohackrxiv_preprints(orcid, year)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] BioHackrXiv could not be asked: {e}")
        bhx = None
    wrap = {
        "orcid": orcid,
        "year": year,
        "name": person_name(person, wd, orcid),
        "wikidata": wd["item"],
        "openalex": openalex_author(orcid),
        "generated": today(),
        "created": now(),
        "articles": articles_section(works, year, blog_dois),
        "biohackrxiv": bhx,
        "reviews": reviews,
        "data": data,
        "citations": citations,
        "outreach": outreach,
        "methods": methods,
        "education": education,
        "knowledge": knowledge,
        "social": social,
        "blogs": blogs,
        "repositories": repositories,
    }
    missing = []
    if blogs is None:   # the blog posts could not be left out of the articles
        missing += ["openalex", "rogue-scholar"]
    if oer_failed:
        missing.append("oer")
    if missing:
        wrap["missing"] = sorted(missing, key=list(PARTS).index)
    merge_biohackrxiv(wrap)
    merge_education(wrap)
    return wrap


# Parts of a wrap that can be collected again on their own with --only. Each
# code names a source; it updates the parts of the wrap that come from that
# source and asks only the sources those parts need (see the README). Each
# function updates the wrap in place; it raises, or returns False, when a
# source failed, and then the wrap is left as it was.
def update_person(wrap):
    """ORCID and Wikidata: the name and Wikidata item; also sets the date the wrap was made."""
    wd = wikidata_person(wrap["orcid"])
    person = orcid_person(wrap["orcid"])
    wrap["name"] = person_name(person, wd, wrap["orcid"])
    wrap["wikidata"] = wd["item"]
    wrap["generated"] = today()
    return True


def update_openalex(wrap):
    """OpenAlex: the author id, the articles section and the protocols of open
    methods; Rogue Scholar for the blog posts, which are left out of the articles."""
    works = openalex_works(wrap["orcid"])
    articles = articles_section(works, wrap["year"], rogue_scholar_dois(wrap["orcid"]))
    protocols = methods_section(works, [], wrap["year"])["protocols"]
    wrap["articles"] = articles
    wrap["openalex"] = openalex_author(wrap["orcid"])
    wrap.setdefault("methods", {})["protocols"] = protocols
    merge_biohackrxiv(wrap)
    return True


def update_biohackrxiv(wrap):
    """BioHackrXiv (and Crossref for the dates): preprints that OpenAlex misses."""
    wrap["biohackrxiv"] = biohackrxiv_preprints(wrap["orcid"], wrap["year"])
    merge_biohackrxiv(wrap)
    return True


def update_orcid_reviews(wrap):
    """ORCID: the peer review records."""
    wrap.setdefault("reviews", {})["orcid"] = orcid_reviews(wrap["orcid"], wrap["year"])
    return True


def update_reviews(wrap):
    """Open peer review written and received: Crossref, plus the OpenAlex works,
    the DataCite and Zenodo records and the PREreview reviews they need."""
    orcid, year = wrap["orcid"], wrap["year"]
    works = openalex_works(orcid)
    crossref = crossref_reviews(orcid, year)
    received = reviews_received(orcid, works, year)
    _, outputs, _ = datasets_section(orcid, year)
    written = reviews_written(crossref, outputs, works, year)
    wrap.setdefault("reviews", {}).update(crossref=crossref, received=received, written=written)
    return True


def update_datacite_zenodo(wrap):
    """DataCite and Zenodo: open data and software, slide decks and posters,
    open methods other than protocols, and their learning resources (open education)."""
    orcid, year = wrap["orcid"], wrap["year"]
    data, outputs, learning = datasets_section(orcid, year)
    outreach = outreach_section(orcid, year, outputs, with_nanopubs=False)
    methods = {k: v for k, v in methods_section([], outputs, year).items() if k != "protocols"}
    wrap["data"] = data
    wrap.setdefault("outreach", {}).update(outreach)
    wrap.setdefault("methods", {}).update(methods)
    education_part(wrap)["repositories"] = learning
    merge_education(wrap)
    return True


def education_part(wrap):
    """The open education section of the wrap, started when there is none."""
    if not isinstance(wrap.get("education"), dict):
        wrap["education"] = {}
    return wrap["education"]


def update_oer(wrap):
    """OERSI and DALIA: open educational resources (open education, with those of DataCite and Zenodo)."""
    orcid, year = wrap["orcid"], wrap["year"]
    oersi, dalia = oersi_resources(orcid, year), dalia_resources(orcid, year)
    education_part(wrap).update(oersi=oersi, dalia=dalia)
    merge_education(wrap)
    return True


def update_opencitations(wrap):
    """OpenCitations (and OpenAlex for the DOIs): citations of data and software in the year."""
    data_list = (wrap.get("data") or {}).get("list")
    wrap["citations"] = citations_section(wrap["orcid"], wrap["year"], data_list)
    return True


def update_nanopubs(wrap):
    """Nanopub Query: the nanopublications."""
    np = nanopubs(wrap["orcid"], wrap["year"], strict=True)
    wrap.setdefault("outreach", {})["nanopubs"] = np
    return True


def update_wikimedia(wrap):
    """Wikidata, Wikipedia and Wikimedia Commons: the open knowledge section; the
    DOIs searched for in Wikipedia come from OpenAlex."""
    wd = wikidata_person(wrap["orcid"])
    works = openalex_works(wrap["orcid"])
    knowledge = knowledge_section(wd, works, wrap["year"])
    gbif = (wrap.get("knowledge") or {}).get("gbif")
    if gbif is not None:
        knowledge["gbif"] = gbif   # GBIF has its own code
    wrap["knowledge"] = knowledge
    return True


def update_gbif(wrap):
    """GBIF: the biodiversity records, shown in the open knowledge section."""
    gbif = gbif_data(wrap["orcid"], wrap["year"])
    if not isinstance(wrap.get("knowledge"), dict):
        wrap["knowledge"] = {}
    wrap["knowledge"]["gbif"] = gbif
    return True


def update_repositories(wrap):
    """GitHub, GitLab and Codeberg (and Wikidata and ORCID for the usernames):
    repositories worked on in the year and their CITATION.cff."""
    wrap["repositories"] = repositories_section(wrap["orcid"], wrap["year"])
    return True


def update_social(wrap):
    """Social media: the accounts (from Wikidata, ORCID and accounts.txt) and their posts."""
    wd = wikidata_person(wrap["orcid"])
    accounts, _ = find_accounts(wrap["orcid"], wd)
    wrap["social"] = social_section(accounts, wrap["year"])
    return True


def update_rogue_scholar(wrap):
    """Rogue Scholar: blog posts and the citations to them in the year
    (OpenCitations, and OpenAlex for its yearly counts)."""
    works = openalex_works(wrap["orcid"])
    wrap["blogs"] = blogs_section(wrap["orcid"], wrap["year"], works)
    return True


PARTS = {
    "person": update_person,
    "openalex": update_openalex,
    "biohackrxiv": update_biohackrxiv,
    "orcid": update_orcid_reviews,
    "reviews": update_reviews,
    "datacite-zenodo": update_datacite_zenodo,
    "oer": update_oer,
    "opencitations": update_opencitations,
    "repositories": update_repositories,
    "nanopubs": update_nanopubs,
    "wikimedia": update_wikimedia,
    "gbif": update_gbif,
    "social": update_social,
    "rogue-scholar": update_rogue_scholar,
}


def write_page(orcid, year, name, page_file):
    """The stub page that Hugo renders with the wrap's data."""
    name = name.replace('"', '\\"')
    page_file.parent.mkdir(parents=True, exist_ok=True)
    page_file.write_text(f'---\ntitle: "{name}"\norcid: "{orcid}"\nyear: {year}\n---\n')


# The web services, by host name, to say which one failed.
SERVICES = {"api.openalex.org": "OpenAlex", "api.crossref.org": "Crossref", "pub.orcid.org": "ORCID",
            "api.datacite.org": "DataCite", "zenodo.org": "Zenodo", "query.wikidata.org": "Wikidata",
            "www.wikidata.org": "Wikidata", "commons.wikimedia.org": "Wikimedia Commons",
            "meta.wikimedia.org": "Wikimedia", "xtools.wmcloud.org": "XTools", "api.gbif.org": "GBIF",
            "public.api.bsky.app": "Bluesky", "api.opencitations.net": "OpenCitations",
            "api.github.com": "GitHub", "gitlab.com": "GitLab", "codeberg.org": "Codeberg", "index.biohackrxiv.org": "BioHackrXiv",
            "rogue-scholar.org": "Rogue Scholar", "oersi.org": "OERSI", "search.dalia.education": "DALIA"}


def describe_failure(e):
    """(service, what went wrong) for an exception of requests or json."""
    req = getattr(e, "request", None)
    resp = getattr(e, "response", None)
    url = (resp is not None and resp.url) or (req is not None and req.url) or ""
    host = urlparse(url).netloc.lower()
    service = SERVICES.get(host) or ("Wikipedia" if host.endswith(".wikipedia.org") else
                                     "Nanopub Query" if "knowledgepixels" in host else host or "a web service")
    if resp is not None:
        what = f"answered {resp.status_code} {resp.reason or ''}".strip()
    elif isinstance(e, requests.Timeout):
        what = "did not answer in time"
    elif isinstance(e, requests.ConnectionError):
        what = "could not be reached"
    elif isinstance(e, ValueError):
        what = "gave an answer that could not be read"
    else:
        what = f"failed ({type(e).__name__})"
    return service, what


def report_failure(orcid, part, service, what):
    """Add a failure to the file in $WRAP_REPORT, if it is set."""
    path = os.environ.get("WRAP_REPORT")
    if path:
        with open(path, "a") as f:
            f.write(f"{orcid}\t{part}\t{service}\t{what}\n")


def update_wrap(orcid, year, data_file, page_file, parts):
    """Collect the given parts of a wrap (again); the wrap is started when it
    does not exist yet. A part whose source fails is kept as it was and listed
    under "missing" in the wrap. Returns True if all parts worked."""
    if data_file.exists():
        wrap = json.loads(data_file.read_text())
    else:
        # Started without the person's details: the part "person" adds them.
        wrap = {"orcid": orcid, "year": year, "name": orcid, "wikidata": None,
                "generated": today(), "created": now()}
    # A new wrap lacks every part until it is collected, so that a run that
    # stopped half-way leaves a list of what is still to do.
    missing = set(wrap.get("missing") or ([] if data_file.exists() else PARTS))
    for part in parts:
        log(f"[{orcid}] {part}")
        try:
            done = PARTS[part](wrap)
            service, what = None, "failed"
        except (requests.RequestException, ValueError) as e:
            log(f"[{orcid}] {part}: {e}")
            service, what = describe_failure(e)
            done = False
        if done:
            missing.discard(part)
        else:
            log(f"[{orcid}] {part} failed, kept as it was: {service or part} {what}")
            report_failure(orcid, part, service or part, what)
            missing.add(part)
    if missing:
        wrap["missing"] = sorted(missing, key=list(PARTS).index)
    else:
        wrap.pop("missing", None)
    data_file.parent.mkdir(parents=True, exist_ok=True)
    data_file.write_text(json.dumps(wrap, indent=2, ensure_ascii=False) + "\n")
    write_page(orcid, year, wrap["name"], page_file)
    log(f"[{orcid}] updated {data_file.relative_to(ROOT)}")
    return not (missing & set(parts))


def read_orcids(path):
    out = []
    for line in Path(path).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            out.append(line.replace("https://orcid.org/", ""))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("orcids", nargs="*")
    ap.add_argument("--file", help="file with one ORCID per line")
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--force", action="store_true", help="replace wraps that already exist")
    ap.add_argument("--fresh", action="store_true",
                    help="do not use cached answers from before this run")
    ap.add_argument("--fresh-since", type=float, metavar="SECONDS",
                    help="do not use cached answers from before this time (seconds since 1970); implies --fresh")
    ap.add_argument("--only", metavar="PART[,PART]",
                    help="collect only these parts of the wraps (again): " + ", ".join(PARTS))
    args = ap.parse_args()
    global FRESH_SINCE
    if args.fresh_since is not None:
        FRESH_SINCE = args.fresh_since
    elif args.fresh:
        FRESH_SINCE = time.time()
    parts = [p.strip() for p in (args.only or "").split(",") if p.strip()]
    unknown = [p for p in parts if p not in PARTS]
    if unknown:
        ap.error(f"unknown part(s) {', '.join(unknown)}; known: {', '.join(PARTS)}")
    if args.only is not None and not parts:
        ap.error("--only needs at least one part")

    orcids = list(args.orcids)
    if args.file:
        orcids += read_orcids(args.file)
    if not orcids:
        ap.error("give at least one ORCID, or --file")

    failed = 0
    for orcid in orcids:
        if not ORCID_RE.match(orcid):
            log(f"[{orcid}] not a valid ORCID, skipped")
            failed += 1
            continue
        data_file = ROOT / "data" / "wraps" / str(args.year) / f"{orcid}.json"
        page_file = ROOT / "content" / "wraps" / str(args.year) / f"{orcid}.md"
        if parts:
            if not update_wrap(orcid, args.year, data_file, page_file, parts):
                failed += 1
            continue
        if data_file.exists() and not args.force:
            log(f"[{orcid}] wrap for {args.year} exists, kept (use --force to replace)")
        else:
            try:
                wrap = make_wrap(orcid, args.year)
            except requests.RequestException as e:
                log(f"[{orcid}] failed: {e}")
                failed += 1
                continue
            if data_file.exists():
                # Replaced with --force: it keeps the time it was first made.
                wrap["created"] = json.loads(data_file.read_text()).get("created") or wrap["created"]
            data_file.parent.mkdir(parents=True, exist_ok=True)
            data_file.write_text(json.dumps(wrap, indent=2, ensure_ascii=False) + "\n")
            log(f"[{orcid}] written {data_file.relative_to(ROOT)}")
            write_page(orcid, args.year, wrap["name"], page_file)
        if not page_file.exists():
            # Data was kept but the stub page is missing: recreate it from the data.
            write_page(orcid, args.year, json.loads(data_file.read_text())["name"], page_file)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
