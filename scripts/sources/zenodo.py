"""Zenodo (CC0 metadata): the records of an ORCID, with all their versions.

Used for panels 2 and 3 (datasets and software releases, with views and
downloads of all versions), panel 4 (presentation slide decks and posters),
panels 1 and 5 (reviews, workflows and plans deposited there) and panel 6
(lessons). The records are merged with those of DataCite in scripts/sections.py.

API: https://zenodo.org/api/records, query creators.orcid
"""

from web import cli, get_json

# Zenodo resource types, as the DataCite resourceTypeGeneral they correspond to.
ZENODO_TYPES = {"dataset": "Dataset", "software": "Software", "publication": "Text",
                "poster": "Poster", "presentation": "Presentation", "image": "Image",
                "video": "Audiovisual", "lesson": "InteractiveResource", "event": "Event",
                "workflow": "Workflow", "model": "Model", "physicalobject": "PhysicalObject",
                "computationalnotebook": "ComputationalNotebook"}


def records(orcid, year):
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


def items(orcid, year):
    """Zenodo records of the year, one item per concept (all its versions)."""
    groups = {}
    for r in records(orcid, year):
        concept = (r.get("conceptdoi") or r.get("doi") or str(r.get("id"))).lower()
        groups.setdefault(concept, []).append(r)
    out = []
    for concept, recs in groups.items():
        recs.sort(key=lambda r: r["metadata"].get("publication_date", ""), reverse=True)
        latest = recs[0]
        m = latest["metadata"]
        st = latest.get("stats") or {}
        lic = ((m.get("license") or {}).get("id") or "").lower() or None
        rt = m.get("resource_type") or {}
        rtype = rt.get("type") or "other"
        kind = "PeerReview" if rt.get("subtype") == "peerreview" else ZENODO_TYPES.get(rtype, "Other")
        out.append({"doi": concept, "dois": {concept} | {(r.get("doi") or "").lower() for r in recs},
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
    return out


if __name__ == "__main__":
    cli(items, "ORCID YEAR")
