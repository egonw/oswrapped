"""Rogue Scholar (CC BY): blog posts of an ORCID.

Used for panel 8: blog posts with the ORCID among the authors, per blog, and
(with opencitations.py and OpenAlex, see scripts/sections.py) the citations
made in the year to posts of any year. These posts are left out of the works
of panel 1, also when OpenAlex has them.

Rogue Scholar, an InvenioRDM repository, archives blogs and gives each post a
DOI and its authors' ORCIDs. Its search API finds the posts by ORCID.

API: InvenioRDM REST API, https://rogue-scholar.org/api/records,
q=metadata.creators.person_or_org.identifiers.identifier:"{orcid}"
"""

from common import bare_doi
from web import cli, get_json

ROGUE_SCHOLAR = "https://rogue-scholar.org/api/records"


def post(r):
    """What a wrap keeps of a Rogue Scholar record."""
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


def posts(orcid):
    """All blog posts in Rogue Scholar with the ORCID among the authors, of any year."""
    params = {"q": f'metadata.creators.person_or_org.identifiers.identifier:"{orcid}"',
              "size": 100, "sort": "newest", "page": 1}
    out = []
    while True:
        data = get_json(ROGUE_SCHOLAR, params)
        if data is None:
            break
        hits = data.get("hits") or {}
        out.extend(post(r) for r in hits.get("hits") or [])
        total = hits.get("total")
        total = total.get("value", 0) if isinstance(total, dict) else (total or 0)
        if not hits.get("hits") or len(out) >= min(total, 10000):
            break
        params = dict(params, page=params["page"] + 1)
    return out


def dois(orcid):
    """The DOIs of all the blog posts of the ORCID."""
    return {p["doi"] for p in posts(orcid) if p["doi"]}


if __name__ == "__main__":
    cli(posts, "ORCID")
