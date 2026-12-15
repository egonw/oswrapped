"""The sections (panels) of a wrap, made from what the sources give.

Each source has its own module in scripts/sources/, which asks one web
service and says what it is used for. This module combines them: it counts,
merges records that several sources know (DataCite and Zenodo, for example)
and leaves out what is counted elsewhere. scripts/wrap.py puts the sections
together into a wrap.
"""

import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent / "sources"))

# The sources, found through the path above
import bluesky
import crossref
import datacite
import fediverse
import forges
import nanopubs
import openalex
import opencitations
import orcid as orcid_record
import peertube
import prereview
import rogue_scholar
import wikidata
import wikimedia
import zenodo
from biohackrxiv import osf_id
from common import (bare_doi, is_open_data_licence, is_open_learning_licence,
                    manual_accounts, norm_title)
from openalex import cites_in, dedupe, is_protocol, work_summary
from web import log


# ---------------------------------------------------------------- the person


def person_name(person, wd, orcid):
    """The name in the ORCID record, else the label of the Wikidata item, else the ORCID."""
    return orcid_record.name(person) or wd.get("label") or orcid


# ---------------------------------------------------------------- panel 1: articles and preprints


def articles_section(works, year, blog_dois=()):
    """Section A: journal articles, preprints, citations in the year (OpenAlex).
    Works with a DOI of a blog post on Rogue Scholar (blog_dois) are left out:
    they are counted with open social media."""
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


def merge_biohackrxiv(wrap):
    """Add the BioHackrXiv preprints that OpenAlex does not have to the preprints
    of the articles section (again: earlier additions are taken out first)."""
    extra, articles = wrap.get("biohackrxiv"), wrap.get("articles")
    if extra is None or not articles or "preprint_list" not in articles:
        return
    pre = [p for p in articles["preprint_list"] if p.get("source") != "BioHackrXiv"]
    ids = {osf_id(p["doi"]) for p in pre if (p.get("doi") or "").startswith("10.37044/")}
    titles = {norm_title(p.get("title")) for p in pre}
    pre += [p for p in extra if osf_id(p["doi"]) not in ids and norm_title(p["title"]) not in titles]
    articles["preprint_list"] = pre
    articles["preprints"] = len(pre)


# ---------------------------------------------------------------- panel 1: peer review


def reviews_written(crossref_reviews, outputs, works, year):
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

    for r in crossref_reviews["in_year"]:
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
    Crossref (has-review) and PREreview reviews of their preprints (OpenAlex)."""
    out = {r["doi"]: r for r in crossref.reviewed_works(orcid, year)}
    for w in dedupe([w for w in works if w.get("publication_year") == year
                     and w.get("type") == "preprint" and w.get("doi")]):
        doi = w["doi"].replace("https://doi.org/", "").lower()
        try:
            reviews = prereview.reviews_of(doi)
        except (requests.RequestException, ValueError):
            continue
        if reviews:
            r = out.setdefault(doi, {**{k: v for k, v in work_summary(w).items() if k in ("title", "venue")},
                                     "doi": doi, "reviews": [], "sources": []})
            r["reviews"] += [d for d in reviews if d not in r["reviews"]]
            r["sources"].append("PREreview")
    return list(out.values())


# ---------------------------------------------------------------- panels 2 and 3: data and software


def datasets_section(orcid, year):
    """Section B: datasets and software, from DataCite and Zenodo.
    Also returns all the merged research outputs, for the other sections, and
    the learning resources among them, for open education."""
    items = datacite.items(orcid, year)
    by_doi = {d: i for i in items for d in i["dois"]}
    for z in zenodo.items(orcid, year):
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
    works = openalex.works(orcid)
    outputs = {}  # key -> (kind, doi, title)
    in_openalex = Counter()  # key -> citations in the year in OpenAlex
    for w in works:
        kind = {"dataset": "data", "software": "software"}.get(w.get("type"))
        doi = (w.get("doi") or "").replace("https://doi.org/", "").lower()
        if kind and doi:
            outputs.setdefault(output_key(doi), (kind, doi, w.get("title") or doi))
            in_openalex[output_key(doi)] = max(in_openalex[output_key(doi)], cites_in(w, year))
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
            citing.update(opencitations.citing_in_year(doi, year))
        sec = out[kind]
        sec["outputs"] += 1
        own = sum(citing.values())
        n = max(len(citing), in_openalex[key])
        if n:
            sec["citations"] += n
            sec["self_citations"] += own
            sec["cited"].append({"doi": key, "title": title, "citations": n, "self_citations": own})
    for sec in out.values():
        sec["cited"].sort(key=lambda i: (-i["citations"], i["title"]))
        sec["cited"] = sec["cited"][:10]
    return out


# ---------------------------------------------------------------- panel 3: code repositories


def forge_accounts(orcid):
    """GitHub, GitLab and Codeberg usernames: from Wikidata (P2037, P8827,
    P12045), the websites in the ORCID record and accounts.txt."""
    found = {}

    def add(forge, user, source):
        user = user.strip().strip("/")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", user):
            return
        acc = found.setdefault((forge, user.lower()), {"forge": forge, "user": user, "sources": []})
        if source not in acc["sources"]:
            acc["sources"].append(source)

    for forge, user in wikidata.forge_usernames(orcid):
        add(forge, user, "Wikidata")
    hosts = {h: f for f, h in forges.FORGES.items()}
    urls = orcid_record.websites(orcid_record.person(orcid))
    for source, addresses in (("ORCID", urls), ("added by hand", manual_accounts(orcid))):
        for url in addresses:
            u = urlparse(url.strip())
            parts = [x for x in u.path.split("/") if x]
            forge = hosts.get(u.netloc.lower().removeprefix("www."))
            if forge and len(parts) == 1:
                add(forge, parts[0], source)
    return list(found.values())


def repositories_section(orcid, year):
    """Section: the public repositories on GitHub, GitLab and Codeberg worked on
    in the year (commits, pull or merge requests), and which have a CITATION.cff."""
    accounts = forge_accounts(orcid)
    # A repository with the same owner and name on more than one forge (a
    # mirror) counts once, with a CITATION.cff when one of them has it.
    repos = {}
    for acc in accounts:
        for r in forges.REPOSITORIES[acc["forge"]](acc["user"], year):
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


# ---------------------------------------------------------------- panels 4 and 5: outreach and open methods


def outreach_section(orcid, year, outputs, with_nanopubs=True):
    """Section D: presentation slide decks and posters on Zenodo or any other
    repository that registers its DOIs at DataCite (Figshare, OSF, ...), and nanopubs."""
    slides = sorted((i for i in outputs if i["type"] == "Presentation"), key=lambda i: -(i.get("downloads") or 0))
    posters = sorted((i for i in outputs if i["type"] == "Poster"), key=lambda i: -(i.get("downloads") or 0))
    out = {"presentations": len(slides), "presentation_list": slides,
           "posters": len(posters), "poster_list": posters}
    if with_nanopubs:
        out["nanopubs"] = nanopubs.find(orcid, year)
    return out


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


# ---------------------------------------------------------------- panel 6: open education


def repository_resource(i):
    """A learning resource from DataCite or Zenodo (an item of datasets_section)."""
    return {"title": i["title"], "doi": i["doi"], "dois": sorted(i["dois"]),
            "url": f"https://doi.org/{i['doi']}", "license": i["license"],
            "publisher": i.get("publisher"), "kind": None,
            "views": i.get("views", 0), "downloads": i.get("downloads", 0),
            "sources": list(i["sources"])}


def merge_education(wrap):
    """The open education section from the learning resources of each source
    (DataCite and Zenodo, OERSI, DALIA, ELIXIR), with each resource once: the same DOI
    (any version), address or title is the same resource. Done again after
    every update of one of these sources. Older resources updated in the year
    (ELIXIR) go in "updated_list", each once, and not when already listed as
    new in the year."""
    ed = wrap.get("education")
    if not ed:
        return

    def keys(r):
        ks = {("doi", d) for d in [r.get("doi")] + list(r.get("dois") or []) if d}
        if r.get("url"):
            ks.add(("url", r["url"].lower().rstrip("/").split("://")[-1]))
        if norm_title(r.get("title")) not in ("", "untitled"):
            ks.add(("title", norm_title(r.get("title"))))
        return ks

    merged, index = [], {}
    for group in ("repositories", "oersi", "dalia", "elixir"):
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
    merged.sort(key=lambda m: (not m["open"], -(m.get("downloads") or 0), norm_title(m["title"])))
    ed["list"] = merged
    updated = []
    for r in ed.get("elixir_updated") or []:
        ks = keys(r)
        if any(k in index for k in ks):
            continue
        m = {k: v for k, v in r.items() if k != "dois"}
        m["sources"] = list(r["sources"])
        m["open"] = is_open_learning_licence(m.get("license"))
        updated.append(m)
        for k in ks:
            index[k] = m
    # Open ones first, then the latest change first, then by title.
    updated.sort(key=lambda m: norm_title(m["title"]))
    updated.sort(key=lambda m: m.get("modified") or "", reverse=True)
    updated.sort(key=lambda m: not m["open"])
    ed["updated_list"] = updated
    ed["updated"] = len(updated)
    ed["resources"] = len(merged)
    ed["open"] = sum(1 for m in merged if m["open"])
    ed["downloads"] = sum(m.get("downloads") or 0 for m in merged if m["open"])


# ---------------------------------------------------------------- panel 7: open knowledge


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
            wikis = wikimedia.wikis(user)
        except (requests.RequestException, ValueError):
            continue
        for host, editcount in wikis:
            if not editcount or not host:
                continue
            if host == "www.wikidata.org":
                n, capped = wikimedia.edits_in_year(host, user, year)
                out["wikidata_edits"] += n
                out["wikidata_capped"] = out["wikidata_capped"] or capped
            elif host.endswith(".wikipedia.org"):
                n, capped = wikimedia.edits_in_year(host, user, year, max_pages=20)
                if n:
                    per_wiki[host] = per_wiki.get(host, 0) + n
        try:
            out["commons"] += wikimedia.commons_uploads(user, year)
        except (requests.RequestException, ValueError) as e:
            log(f"Commons uploads of {user} not found: {e}")
    out["wikipedias"] = [{"wiki": h.split(".")[0], "host": h, "edits": n}
                         for h, n in sorted(per_wiki.items(), key=lambda kv: -kv[1])]
    out["wikipedia_edits"] = sum(per_wiki.values())
    out["commons_open"] = sum(1 for f in out["commons"] if f["open"])
    try:
        out["citations"] = wikimedia.wikipedia_citations(works)
    except (requests.RequestException, ValueError) as e:
        log(f"Wikipedia citations not found: {e}")
    return out


# ---------------------------------------------------------------- panel 8: social media and blogs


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


def find_accounts(orcid, wd):
    """Collect social media handles from Wikidata, the ORCID record and
    accounts.txt. Returns them and the ORCID record's person section."""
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

    person = orcid_record.person(orcid)
    for url in orcid_record.websites(person):
        parsed = handle_from_url(url)
        if parsed:
            add(parsed[0], parsed[1], "ORCID")
    return accounts, person


def social_section(accounts, year):
    """Posts and videos of the year of each account (fediverse, PeerTube, Bluesky)."""
    out = []
    for kind, source in (("fediverse", fediverse), ("peertube", peertube), ("bluesky", bluesky)):
        for a in accounts[kind].values():
            s = source.stats(a["handle"], year)
            if s:
                s["sources"] = a["sources"]
                out.append(s)
    own = [a for a in out if not a.get("bridged")]  # none since bridges are left out; kept for old wraps
    return {"accounts": out,
            "posts_total": sum(a.get("posts", 0) for a in own),
            "videos_total": sum(a.get("videos", 0) for a in out)}


def blogs_section(orcid, year, works):
    """Blog posts archived by Rogue Scholar: per blog, the posts of the year and
    the citations made in the year to its posts of any year. As for data and
    software (citations_section), each post counts the citations dated in the
    year by OpenCitations, or those of the year in OpenAlex (works) when that
    has more. Only posts that Rogue Scholar or OpenAlex knows to be cited are
    looked up."""
    posts = rogue_scholar.posts(orcid)
    in_openalex = Counter()
    dois = {p["doi"] for p in posts if p["doi"]}
    for w in works:
        doi = bare_doi(w.get("doi"))
        if doi in dois:
            in_openalex[doi] = max(in_openalex[doi], cites_in(w, year))
    blogs = {}
    for p in posts:
        b = blogs.setdefault(p["blog"], {"platform": "Rogue Scholar", "handle": p["blog"], "url": p["blog_url"],
                                         "posts": 0, "citations": 0, "self_citations": 0, "cited": []})
        if p["date"].startswith(str(year)):
            b["posts"] += 1
        if not p["doi"] or not (p["cited"] or in_openalex[p["doi"]]):
            continue
        citing = opencitations.citing_in_year(p["doi"], year)
        n = max(len(citing), in_openalex[p["doi"]])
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
