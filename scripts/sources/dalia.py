"""DALIA: learning resources on research data management of an ORCID.

Used for panel 6: learning resources of the year with the ORCID among the
authors, with their licences and learning types, from the DALIA knowledge
graph.

API: SPARQL, https://search.dalia.education/sparql-api, property m4i:orcidId
"""

import re

from common import licence_id, url_doi
from web import cli, sparql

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


def kind(iri):
    """A learning type of DALIA as words: …#Lecture → Lecture, …/PodcastSeries → Podcast series."""
    name = re.split(r"[#/]", iri or "")[-1]
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name).split()
    return " ".join([words[0]] + [w.lower() for w in words[1:]]) if words else None


def resources(orcid, year):
    """The resources of the year with this ORCID among the authors."""
    rows = sparql(DALIA, DALIA_QUERY % orcid)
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
        r["kind"] = r["kind"] or kind(v.get("type"))
    for oer, r in found.items():
        r["url"] = r["url"] or oer
    return list(found.values())


if __name__ == "__main__":
    cli(resources, "ORCID YEAR")
