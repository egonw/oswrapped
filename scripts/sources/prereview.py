"""PREreview: reviews of preprints, published on Zenodo.

Used for panel 1: reviews of preprints, written (found among the Zenodo
records of the ORCID, see zenodo.py) or received (the PREreview reviews of the
person's preprints, found here by the DOI of the preprint).

API: Zenodo REST API, https://zenodo.org/api/records, community prereview-reviews
"""

from web import cli, get_json


def reviews_of(doi):
    """The DOIs of the PREreview reviews of a preprint, by its DOI."""
    data = get_json("https://zenodo.org/api/records",
                    {"q": f'communities:prereview-reviews AND related.identifier:"{doi}"', "size": 25})
    return [h.get("doi") for h in ((data or {}).get("hits") or {}).get("hits", [])]


if __name__ == "__main__":
    cli(reviews_of, "DOI")
