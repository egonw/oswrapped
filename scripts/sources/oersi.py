"""OERSI, the Open Educational Resources Search Index: learning resources of an ORCID.

Used for panel 6: open educational resources of the year with the ORCID as
creator, collected by OERSI from twillo, the TIB AV-Portal, Switch OER,
GitHub and other sources, with their licences and kinds.

API: Elasticsearch search API,
https://oersi.org/resources/api/search/oer_data/_search, term creator.id
"""

from common import licence_id, url_doi
from web import cli, post_json

OERSI = "https://oersi.org/resources/api/search/oer_data/_search"


def resources(orcid, year):
    """The resources of the year with this ORCID as creator."""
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


if __name__ == "__main__":
    cli(resources, "ORCID YEAR")
