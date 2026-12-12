"""BioHackrXiv index: BioHackrXiv preprints of an ORCID.

Used for panel 1: the BioHackrXiv preprints that OpenAlex (through OSF)
misses. BioHackrXiv keeps its own index of the preprints of each author ORCID.
It has no dates: those come from Crossref, where the DOIs are registered.

API: https://index.biohackrxiv.org/api/v1/listAuthors.json
"""

import re

import crossref
from web import cli, get_json

BIOHACKRXIV_INDEX = "https://index.biohackrxiv.org/api/v1/listAuthors.json"


def osf_id(doi):
    """The OSF id of a BioHackrXiv DOI, without its version: 10.37044/osf.io/u3fnh_v2 -> u3fnh."""
    return re.sub(r"_v\d+$", "", (doi or "").lower().rstrip("/").split("/")[-1])


def preprints(orcid, year):
    """The BioHackrXiv preprints of the ORCID posted in the year."""
    index = get_json(BIOHACKRXIV_INDEX) or {}
    dois = [p["doi"] for a in index.get("authors", []) if a.get("orcid") == orcid
            for p in a.get("preprints", []) if p.get("doi")]
    out = []
    for i in range(0, len(dois), 40):
        for it in crossref.works({"filter": ",".join("doi:" + d for d in dois[i:i + 40]), "rows": 100,
                                  "select": "DOI,title,posted,issued,license"}):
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


if __name__ == "__main__":
    cli(preprints, "ORCID YEAR")
