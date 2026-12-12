"""Wikidata (CC0): the person's item, found by ORCID (property P496).

Used for the person's name (when ORCID gives none), panel 7 (the Wikimedia
username, P4174), panel 8 (the Mastodon (P4033), Fediverse (P14793),
PeerTube (P12622) and Bluesky (P12361) accounts) and panel 3 (the GitHub
(P2037), GitLab (P8827) and Codeberg (P12045) usernames).

API: SPARQL, Wikidata Query Service (https://query.wikidata.org/)
"""

from web import cli, sparql

WDQS = "https://query.wikidata.org/sparql"


def person(orcid):
    """The item, its English label and the account properties of the person with the ORCID."""
    query = f"""SELECT ?item ?itemLabel ?mastodon ?peertube ?bluesky ?fediverse ?wmuser WHERE {{
  ?item wdt:P496 "{orcid}" .
  OPTIONAL {{ ?item wdt:P4033 ?mastodon }}
  OPTIONAL {{ ?item wdt:P12622 ?peertube }}
  OPTIONAL {{ ?item wdt:P12361 ?bluesky }}
  OPTIONAL {{ ?item wdt:P14793 ?fediverse }}
  OPTIONAL {{ ?item wdt:P4174 ?wmuser }}
  SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" }}
}}"""
    out = {"item": None, "label": None, "mastodon": set(), "peertube": set(),
           "bluesky": set(), "fediverse": set(), "wmuser": set()}
    for r in sparql(WDQS, query) or []:
        out["item"] = r["item"]["value"].rsplit("/", 1)[-1]
        out["label"] = r.get("itemLabel", {}).get("value")
        for k in ("mastodon", "peertube", "bluesky", "fediverse", "wmuser"):
            if k in r:
                out[k].add(r[k]["value"])
    return out


def forge_usernames(orcid):
    """The GitHub, GitLab and Codeberg usernames of the person: [(forge, username)]."""
    query = f"""SELECT ?github ?gitlab ?codeberg WHERE {{
  ?item wdt:P496 "{orcid}" .
  OPTIONAL {{ ?item wdt:P2037 ?github }}
  OPTIONAL {{ ?item wdt:P8827 ?gitlab }}
  OPTIONAL {{ ?item wdt:P12045 ?codeberg }}
}}"""
    return [(forge, r[forge]["value"]) for r in sparql(WDQS, query) or []
            for forge in ("github", "gitlab", "codeberg") if forge in r]


if __name__ == "__main__":
    cli(lambda orcid: dict(person(orcid), forges=forge_usernames(orcid)), "ORCID")
