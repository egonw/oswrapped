"""ELIXIR: training materials and courses of an ORCID, from ELIXIR's training registries.

Used for panel 6: learning resources and courses of the year with the ORCID
as author or contributor, and the older ones updated in the year (like a
software release), with their licences and learning resource types,
from the knowledge graph of ELIXIR training resources (TeSS and other
registries, in Bioschemas) that the BioSODA project serves.

API: SPARQL, https://biosoda.unil.ch/elixir-trainer/sparql, properties
schema:author and schema:contributor
"""

from common import bare_doi, licence_id, url_doi
from web import cli, sparql

ELIXIR = "https://biosoda.unil.ch/elixir-trainer/sparql"
ELIXIR_QUERY = """PREFIX schema: <https://schema.org/>
SELECT ?r ?type ?name ?url ?license ?published ?created ?modified ?kind ?id ?provider WHERE {
  VALUES ?person { <https://orcid.org/%(orcid)s> <http://orcid.org/%(orcid)s> }
  VALUES ?type { schema:LearningResource schema:Course }
  ?r schema:author|schema:contributor ?person ;
     a ?type ;
     schema:name ?name .
  OPTIONAL { ?r schema:url ?url }
  OPTIONAL { ?r schema:license ?license }
  OPTIONAL { ?r schema:datePublished ?published }
  OPTIONAL { ?r schema:dateCreated ?created }
  OPTIONAL { ?r schema:dateModified ?modified }
  OPTIONAL { ?r schema:learningResourceType ?kind }
  OPTIONAL { ?r schema:identifier ?id }
  OPTIONAL { ?r schema:provider/schema:name ?provider }
}"""


def id_doi(value):
    """The DOI in an identifier, given as a doi.org address or as a bare DOI, else None."""
    v = (value or "").strip()
    return url_doi(v) or (bare_doi(v) if v.startswith("10.") else None)


def kind(value):
    """A learning resource type, written by hand in the registries, as words: slides → Slides."""
    v = " ".join((value or "").split())
    return v[:1].upper() + v[1:] if v else None


def records(orcid):
    """Every learning resource and course with this ORCID as author or
    contributor, each with its dates: (resource, {published, created, modified})."""
    rows = sparql(ELIXIR, ELIXIR_QUERY % {"orcid": orcid})
    if rows is None:
        raise ValueError("ELIXIR gave no SPARQL results")
    found, dates = {}, {}
    for b in rows:
        v = {k: x["value"] for k, x in b.items()}
        r = found.setdefault(v["r"], {"title": v["name"], "url": None, "doi": None, "license": None,
                                      "publisher": None, "kind": None, "sources": ["ELIXIR"]})
        d = dates.setdefault(v["r"], {})
        for f in ("published", "created"):
            if v.get(f):
                d[f] = min(d.get(f, v[f]), v[f])
        if v.get("modified"):
            d["modified"] = max(d.get("modified", v["modified"]), v["modified"])
        if v.get("url") and (r["url"] is None or url_doi(v["url"])):
            r["url"] = v["url"]
        r["doi"] = r["doi"] or id_doi(v.get("id")) or url_doi(v.get("url"))
        r["license"] = r["license"] or licence_id(v.get("license"))
        r["publisher"] = r["publisher"] or v.get("provider")
        r["kind"] = r["kind"] or ("Course" if v["type"].endswith("/Course") else kind(v.get("kind")))
    for iri, r in found.items():
        r["url"] = r["url"] or iri
    return [(r, dates[iri]) for iri, r in found.items()]


def first(d):
    """The date a resource first appeared: that of publication, else that of the record."""
    return d.get("published") or d.get("created") or ""


def resources(orcid, year):
    """The learning resources and courses of the year with this ORCID as author
    or contributor. The year is that of publication, else that of the record."""
    return [r for r, d in records(orcid) if first(d).startswith(str(year))]


def updated(orcid, year):
    """The learning resources and courses with this ORCID as author or
    contributor that were changed in the year but did not first appear in it
    (an older one, or one without a date of publication), with the date of
    the last change."""
    return [dict(r, modified=d["modified"][:10]) for r, d in records(orcid)
            if d.get("modified", "").startswith(str(year)) and not first(d).startswith(str(year))]


def both(orcid, year):
    """What the command line prints: the resources of the year, and the older ones updated in it."""
    return {"resources": resources(orcid, year), "updated": updated(orcid, year)}


if __name__ == "__main__":
    cli(both, "ORCID YEAR")
