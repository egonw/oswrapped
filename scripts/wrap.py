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
datacite-zenodo, oer, elixir, opencitations, repositories, nanopubs, wikimedia, gbif, social and rogue-scholar (several with commas); the
README says which parts and sources each covers. "make wrap" runs them one by
one, so that one failing source does not lose the others.

Each source has its own module in scripts/sources/ (one per row of the table
on the About page), which can also be run on its own; scripts/sections.py
makes the sections (panels) of a wrap from what they give. This script puts
the sections together and writes the wrap.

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
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from sections import (articles_section, blogs_section, citations_section, datasets_section,
                      find_accounts, knowledge_section, merge_biohackrxiv, merge_education,
                      methods_section, outreach_section, person_name, repositories_section,
                      reviews_received, reviews_written, social_section)
# The sources (scripts/sources/), on the path that sections.py adds
import biohackrxiv
import crossref
import dalia
import elixir
import gbif
import nanopubs
import oersi
import openalex
import orcid as orcid_record
import rogue_scholar
import web
import wikidata
from web import ROOT, log

ORCID_RE = re.compile(r"^\d{4}-\d{4}-\d{4}-\d{3}[\dX]$")


# ---------------------------------------------------------------- main


def today():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")


def now():
    """The time a wrap is started, in UTC: "created", never changed afterwards
    (the front page shows the latest wraps by it)."""
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make_wrap(orcid, year):
    log(f"[{orcid}] Wikidata and ORCID")
    wd = wikidata.person(orcid)
    accounts, person = find_accounts(orcid, wd)
    log(f"[{orcid}] OpenAlex")
    works = openalex.works(orcid)
    log(f"[{orcid}] Rogue Scholar")
    try:
        blogs = blogs_section(orcid, year, works)
        blog_dois = rogue_scholar.dois(orcid)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] Rogue Scholar could not be asked: {e}")
        blogs, blog_dois = None, set()
    log(f"[{orcid}] Crossref and ORCID peer reviews")
    reviews = {"crossref": crossref.peer_reviews(orcid, year), "orcid": orcid_record.peer_reviews(orcid, year),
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
        education.update(oersi=oersi.resources(orcid, year), dalia=dalia.resources(orcid, year))
        oer_failed = False
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] OERSI or DALIA could not be asked: {e}")
        oer_failed = True
    log(f"[{orcid}] ELIXIR training resources")
    try:
        education.update(elixir=elixir.resources(orcid, year), elixir_updated=elixir.updated(orcid, year))
        elixir_failed = False
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] ELIXIR could not be asked: {e}")
        elixir_failed = True
    log(f"[{orcid}] Wikidata, Wikipedia and Wikimedia Commons")
    try:
        knowledge = knowledge_section(wd, works, year)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] Wikimedia could not be asked: {e}")
        knowledge = None
    log(f"[{orcid}] GBIF")
    try:
        occurrences = gbif.occurrences(orcid, year)
        knowledge = dict(knowledge or {}, gbif=occurrences)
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
        bhx = biohackrxiv.preprints(orcid, year)
    except (requests.RequestException, ValueError) as e:
        log(f"[{orcid}] BioHackrXiv could not be asked: {e}")
        bhx = None
    wrap = {
        "orcid": orcid,
        "year": year,
        "name": person_name(person, wd, orcid),
        "wikidata": wd["item"],
        "openalex": openalex.author(orcid),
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
    if elixir_failed:
        missing.append("elixir")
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
    wd = wikidata.person(wrap["orcid"])
    person = orcid_record.person(wrap["orcid"])
    wrap["name"] = person_name(person, wd, wrap["orcid"])
    wrap["wikidata"] = wd["item"]
    wrap["generated"] = today()
    return True


def update_openalex(wrap):
    """OpenAlex: the author id, the articles section and the protocols of open
    methods; Rogue Scholar for the blog posts, which are left out of the articles."""
    works = openalex.works(wrap["orcid"])
    articles = articles_section(works, wrap["year"], rogue_scholar.dois(wrap["orcid"]))
    protocols = methods_section(works, [], wrap["year"])["protocols"]
    wrap["articles"] = articles
    wrap["openalex"] = openalex.author(wrap["orcid"])
    wrap.setdefault("methods", {})["protocols"] = protocols
    merge_biohackrxiv(wrap)
    return True


def update_biohackrxiv(wrap):
    """BioHackrXiv (and Crossref for the dates): preprints that OpenAlex misses."""
    wrap["biohackrxiv"] = biohackrxiv.preprints(wrap["orcid"], wrap["year"])
    merge_biohackrxiv(wrap)
    return True


def update_orcid_reviews(wrap):
    """ORCID: the peer review records."""
    wrap.setdefault("reviews", {})["orcid"] = orcid_record.peer_reviews(wrap["orcid"], wrap["year"])
    return True


def update_reviews(wrap):
    """Open peer review written and received: Crossref, plus the OpenAlex works,
    the DataCite and Zenodo records and the PREreview reviews they need."""
    orcid, year = wrap["orcid"], wrap["year"]
    works = openalex.works(orcid)
    crossref_reviews = crossref.peer_reviews(orcid, year)
    received = reviews_received(orcid, works, year)
    _, outputs, _ = datasets_section(orcid, year)
    written = reviews_written(crossref_reviews, outputs, works, year)
    wrap.setdefault("reviews", {}).update(crossref=crossref_reviews, received=received, written=written)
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
    education_part(wrap).update(oersi=oersi.resources(orcid, year), dalia=dalia.resources(orcid, year))
    merge_education(wrap)
    return True


def update_elixir(wrap):
    """ELIXIR: training materials and courses from ELIXIR's training registries
    (open education, with the other learning resources), and the older ones
    updated in the year."""
    orcid, year = wrap["orcid"], wrap["year"]
    education_part(wrap).update(elixir=elixir.resources(orcid, year), elixir_updated=elixir.updated(orcid, year))
    merge_education(wrap)
    return True


def update_opencitations(wrap):
    """OpenCitations (and OpenAlex for the DOIs): citations of data and software in the year."""
    data_list = (wrap.get("data") or {}).get("list")
    wrap["citations"] = citations_section(wrap["orcid"], wrap["year"], data_list)
    return True


def update_nanopubs(wrap):
    """Nanopub Query: the nanopublications."""
    np = nanopubs.find(wrap["orcid"], wrap["year"], strict=True)
    wrap.setdefault("outreach", {})["nanopubs"] = np
    return True


def update_wikimedia(wrap):
    """Wikidata, Wikipedia and Wikimedia Commons: the open knowledge section; the
    DOIs searched for in Wikipedia come from OpenAlex."""
    wd = wikidata.person(wrap["orcid"])
    works = openalex.works(wrap["orcid"])
    knowledge = knowledge_section(wd, works, wrap["year"])
    occurrences = (wrap.get("knowledge") or {}).get("gbif")
    if occurrences is not None:
        knowledge["gbif"] = occurrences   # GBIF has its own code
    wrap["knowledge"] = knowledge
    return True


def update_gbif(wrap):
    """GBIF: the biodiversity records, shown in the open knowledge section."""
    occurrences = gbif.occurrences(wrap["orcid"], wrap["year"])
    if not isinstance(wrap.get("knowledge"), dict):
        wrap["knowledge"] = {}
    wrap["knowledge"]["gbif"] = occurrences
    return True


def update_repositories(wrap):
    """GitHub, GitLab and Codeberg (and Wikidata and ORCID for the usernames):
    repositories worked on in the year and their CITATION.cff."""
    wrap["repositories"] = repositories_section(wrap["orcid"], wrap["year"])
    return True


def update_social(wrap):
    """Social media: the accounts (from Wikidata, ORCID and accounts.txt) and their posts."""
    wd = wikidata.person(wrap["orcid"])
    accounts, _ = find_accounts(wrap["orcid"], wd)
    wrap["social"] = social_section(accounts, wrap["year"])
    return True


def update_rogue_scholar(wrap):
    """Rogue Scholar: blog posts and the citations to them in the year
    (OpenCitations, and OpenAlex for its yearly counts)."""
    works = openalex.works(wrap["orcid"])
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
    "elixir": update_elixir,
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
            "rogue-scholar.org": "Rogue Scholar", "oersi.org": "OERSI", "search.dalia.education": "DALIA",
            "biosoda.unil.ch": "ELIXIR"}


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
    if args.fresh_since is not None:
        web.FRESH_SINCE = args.fresh_since
    elif args.fresh:
        web.FRESH_SINCE = time.time()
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
