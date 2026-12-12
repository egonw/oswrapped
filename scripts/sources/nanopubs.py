"""Nanopublication network: nanopublications of an ORCID.

Used for panel 4: nanopublications signed or created with the ORCID in the
year, and their types.

API: SPARQL, Nanopub Query (https://query.knowledgepixels.com/), the
query/repo/meta endpoint, through the Nanopub Router, which sends each
request to a healthy query instance (see
https://github.com/knowledgepixels/nanopub-skill).
"""

import re
from collections import Counter

import requests

from web import cli, log, sparql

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


def find(orcid, year, strict=False):
    """The nanopubs of the year; None when Nanopub Query fails (or, with
    strict, its error is raised)."""
    query = NANOPUB_QUERY.format(year=year, next=year + 1, orcid=orcid)
    try:
        rows = sparql(NANOPUB_META, query) or []
    except (requests.RequestException, ValueError) as e:
        if strict:
            raise
        log(f"[{orcid}] Nanopub Query failed: {e}")
        return None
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


if __name__ == "__main__":
    cli(lambda orcid, year: find(orcid, year, strict=True), "ORCID YEAR")
