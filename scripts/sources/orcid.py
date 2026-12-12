"""ORCID (CC0): the public record of an ORCID.

Used for panel 1 (the number of verified peer reviews in the record) and
panel 8 (the websites and social media links of the record, also used to find
the code repository accounts of panel 3), and for the person's name.

API: public API v3.0, https://pub.orcid.org/v3.0/{orcid}/peer-reviews and
https://pub.orcid.org/v3.0/{orcid}/person
"""

from web import cli, get_json


def person(orcid):
    """The person section of the record: names, websites, ..."""
    return get_json(f"https://pub.orcid.org/v3.0/{orcid}/person",
                    headers={"Accept": "application/json"}) or {}


def websites(record):
    """The addresses of the websites and social media in a person section."""
    return [((ru.get("url") or {}).get("value") or "")
            for ru in ((record.get("researcher-urls") or {}).get("researcher-url") or [])]


def name(record):
    """The credit name, else the given and family names, of a person section; "" when none."""
    n = record.get("name") or {}
    given = ((n.get("given-names") or {}).get("value") or "").strip()
    family = ((n.get("family-name") or {}).get("value") or "").strip()
    credit = ((n.get("credit-name") or {}).get("value") or "").strip()
    return credit or " ".join(p for p in (given, family) if p)


def peer_reviews(orcid, year):
    """Peer review records in the ORCID record (mostly not open reviews)."""
    data = get_json(f"https://pub.orcid.org/v3.0/{orcid}/peer-reviews",
                    headers={"Accept": "application/json"}) or {}
    total, in_year = 0, 0
    for group in data.get("group", []):
        for sub in group.get("peer-review-group", []):
            for r in sub.get("peer-review-summary", []):
                total += 1
                y = ((r.get("completion-date") or {}).get("year") or {}).get("value")
                if y and int(y) == year:
                    in_year += 1
    return {"total_all_years": total, "in_year": in_year}


if __name__ == "__main__":
    cli(lambda orcid, year: {"name": name(person(orcid)), "websites": websites(person(orcid)),
                             "peer_reviews": peer_reviews(orcid, year)}, "ORCID YEAR")
