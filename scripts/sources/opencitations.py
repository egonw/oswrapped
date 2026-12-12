"""OpenCitations (CC0): the citations of a DOI, dated by the citing work.

Used for panels 2 and 3 (the citations made in the year to the person's
datasets and software of any year, and which of them are self-citations) and
panel 8 (citations of blog posts on Rogue Scholar). scripts/sections.py uses
OpenAlex's count of the year instead when it is higher, as the OpenCitations
Index (Crossref, DataCite, PubMed and OpenAIRE citations) is updated in releases.

API: https://api.opencitations.net/index/v2/citations/doi:{doi}

Environment: OPENCITATIONS_TOKEN, a free access token
(https://opencitations.net/accesstoken); optional, but asked for.
"""

import os

from web import cli, get_json

OPENCITATIONS = "https://api.opencitations.net/index/v2"


def citations(doi):
    """The citations of a DOI in the OpenCitations Index ([] when it has none)."""
    token = os.environ.get("OPENCITATIONS_TOKEN")
    return get_json(f"{OPENCITATIONS}/citations/doi:{doi}",
                    headers={"authorization": token} if token else None) or []


def citing_in_year(doi, year):
    """The works that cited the DOI in the year, each with whether it is a
    self-citation (an author in common): {citing: True or False}."""
    return {c.get("citing"): c.get("author_sc") == "yes"
            for c in citations(doi) if (c.get("creation") or "").startswith(str(year))}


if __name__ == "__main__":
    cli(citing_in_year, "DOI YEAR")
