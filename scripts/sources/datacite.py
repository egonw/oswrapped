"""DataCite (CC0): research outputs with a DataCite DOI of an ORCID.

Used for panels 2 and 3 (datasets and software, their licences, views and
downloads), panel 4 (presentation slide decks and posters from repositories
such as Figshare), panel 5 (preregistrations, workflows, computational
notebooks and data management plans), panel 6 (learning resources) and
panel 1 (peer reviews with a DataCite DOI). The records are merged with those
of Zenodo in scripts/sections.py.

API: https://api.datacite.org/dois, query creators.nameIdentifiers.nameIdentifier
"""

from common import licence_id
from web import cli, get_json

DATACITE = "https://api.datacite.org/dois"

# The free-text resourceType (DataCite) of learning resources, in lower case:
# "Educational resource" (Figshare and the repositories built on it), "Learning
# Object" (university libraries) and a few rarer ones. Zenodo's "lesson" is
# recognised by its own resource type (zenodo.py).
LEARNING_TYPES = {"educational resource", "educational resources", "open educational resource",
                  "learning object", "learning resource", "lesson", "course", "course material",
                  "teaching material", "training material", "tutorial"}


def records(orcid, year):
    """The DataCite records of the ORCID published in the year (every version)."""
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


def items(orcid, year):
    """DataCite records of the year, with versions merged into one item."""
    recs = {r["attributes"]["doi"].lower(): r["attributes"] for r in records(orcid, year)}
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

    out = []
    for m in merged.values():
        a = m["attrs"]
        lic = [r.get("rightsIdentifier") for r in a.get("rightsList") or [] if r.get("rightsIdentifier")]
        learning = ((a.get("types") or {}).get("resourceType") or "").strip().lower() in LEARNING_TYPES
        if learning and not lic:
            # Many repositories of learning resources give only the licence's URL.
            lic = [licence_id(r.get("rightsUri")) for r in a.get("rightsList") or [] if r.get("rightsUri")]
        out.append({"doi": m["doi"], "dois": m["dois"],
                    "title": ((a.get("titles") or [{}])[0]).get("title", "(untitled)"),
                    "type": (a.get("types") or {}).get("resourceTypeGeneral") or "Other",
                    "publisher": a.get("publisher"), "license": lic[0].lower() if lic else None,
                    "views": m["views"], "downloads": m["downloads"],
                    "citations": m["citations"], "releases": 1, "sources": ["DataCite"]}
                   | ({"learning": True} if learning else {}))
    return out


if __name__ == "__main__":
    cli(items, "ORCID YEAR")
