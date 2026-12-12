"""GBIF (CC0 and CC BY data): biodiversity occurrences of an ORCID.

Used for panel 7: occurrences of the year with the person's ORCID as recorder
(recordedByID) or as identifier (identifiedByID).

API: https://api.gbif.org/v1/occurrence/search
"""

from web import cli, get_json


def occurrences(orcid, year):
    """GBIF occurrences counts and identifications based on ORCID."""
    stats = {"occurrences": 0, "identifications": 0}
    # Occurrences
    params = {"recordedById": f"https://orcid.org/{orcid}", "year": f"{year}", "limit": "0"}
    data = get_json("https://api.gbif.org/v1/occurrence/search", params)
    stats["occurrences"] = data.get("count") or 0
    # Identifications
    params = {"identifiedById": f"https://orcid.org/{orcid}", "year": f"{year}", "limit": "0"}
    data = get_json("https://api.gbif.org/v1/occurrence/search", params)
    stats["identifications"] = data.get("count") or 0
    return stats


if __name__ == "__main__":
    cli(occurrences, "ORCID YEAR")
