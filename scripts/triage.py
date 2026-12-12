#!/usr/bin/env python3
"""Check whether a wrap request looks serious enough to approve without a
maintainer: run by .github/workflows/preview.yml after the preview wrap is
made.

Every check must pass for "approve"; any check that fails, or that cannot be
done (a service that does not answer), gives "review", which leaves the
request to a maintainer. The limits are in triage.toml.

  * the ORCID record is not empty (a name, an employment or education, or works)
  * the ORCID record is old enough (min_orcid_age_days)
  * OpenAlex knows the ORCID, with enough works over all years (min_works)
  * the names in ORCID and OpenAlex share a word
  * the wrap has no missing sources
  * the GitHub account did not ask for wraps of other ORCIDs

Whether the GitHub account and the ORCID record link to each other is
reported, but is not required.

Usage:
  triage.py --orcid ORCID --login GITHUB_LOGIN [--issue N] [--wrap FILE] [--report FILE]

Writes decision=approve|review to $GITHUB_OUTPUT (or standard output), and
the checks as Markdown to the --report file (or standard error). Uses
GH_REPO and GH_TOKEN for the GitHub API, and OPENALEX_KEY and CONTACT_EMAIL
for OpenAlex, when they are set. Needs only the Python standard library.
"""

import argparse
import datetime as dt
import json
import os
import re
import sys
import tomllib
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORCID_RE = re.compile(r"\d{4}-\d{4}-\d{4}-\d{3}[\dXx]")


def get(url, headers=None):
    """A JSON document, or None when the service did not answer well."""
    req = urllib.request.Request(url, headers={"User-Agent": "oswrapped-triage", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except Exception as e:  # noqa: BLE001 - any failure means: leave it to a maintainer
        print(f"{url}: {e}", file=sys.stderr)
        return None


def github(path):
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {os.environ['GH_TOKEN']}"
    return get(f"https://api.github.com/{path}", headers)


def words(name):
    plain = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return {w for w in re.findall(r"[a-z]+", plain) if len(w) > 1}


def orcid_record(orcid):
    rec = get(f"https://pub.orcid.org/v3.0/{orcid}/record", {"Accept": "application/json"})
    if rec is None:
        return None
    person = rec.get("person") or {}
    name = person.get("name") or {}
    value = lambda x: (x or {}).get("value")  # noqa: E731
    full = " ".join(filter(None, [value(name.get("given-names")), value(name.get("family-name"))]))
    acts = rec.get("activities-summary") or {}
    created = value((rec.get("history") or {}).get("submission-date"))
    return {
        "name": full or value(name.get("credit-name")) or "",
        "works": len((acts.get("works") or {}).get("group") or []),
        "affiliations": sum(len((acts.get(k) or {}).get("affiliation-group") or [])
                            for k in ("employments", "educations")),
        "created": dt.datetime.fromtimestamp(created / 1000, dt.timezone.utc) if created else None,
        "urls": [value(u.get("url")) or "" for u in
                 ((person.get("researcher-urls") or {}).get("researcher-url") or [])],
    }


def openalex_author(orcid):
    params = {"select": "id,display_name,display_name_alternatives,works_count"}
    if os.environ.get("OPENALEX_KEY"):
        params["api_key"] = os.environ["OPENALEX_KEY"]
    if os.environ.get("CONTACT_EMAIL"):
        params["mailto"] = os.environ["CONTACT_EMAIL"]
    url = f"https://api.openalex.org/authors/orcid:{orcid}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": "oswrapped-triage"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.load(resp)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return {}  # not in OpenAlex
        print(f"OpenAlex: {e}", file=sys.stderr)
    except Exception as e:  # noqa: BLE001
        print(f"OpenAlex: {e}", file=sys.stderr)
    return None


def other_orcids(login, orcid, issue):
    """ORCIDs in the other wrap requests of this GitHub account, or None."""
    repo = os.environ.get("GH_REPO")
    if not repo:
        return set()
    q = urllib.parse.urlencode({"labels": "wrap request", "state": "all",
                                "creator": login, "per_page": 100})
    issues = github(f"repos/{repo}/issues?{q}")
    if issues is None:
        return None
    found = set()
    for i in issues:
        if str(i.get("number")) != str(issue):
            found |= {o.upper() for o in ORCID_RE.findall(i.get("body") or "")}
    return found - {orcid}


def linked(login, orcid, record):
    """Whether the GitHub account names the ORCID, or the ORCID record the account."""
    user = github(f"users/{login}") or {}
    social = github(f"users/{login}/social_accounts") or []
    texts = [s.get("url", "") for s in social if isinstance(s, dict)]
    texts += [user.get("blog") or "", user.get("bio") or ""]
    if any(orcid in t for t in texts):
        return True
    gh = re.compile(rf"^https?://(www\.)?github\.com/{re.escape(login)}/?$", re.I)
    return any(gh.match(u) for u in (record or {}).get("urls", []))


def triage(orcid, login, issue=None, wrap=None, today=None):
    """[(ok, text)] for every check, and whether the accounts link (True/False)."""
    cfg = tomllib.loads((ROOT / "triage.toml").read_text())
    today = today or dt.datetime.now(dt.timezone.utc)
    checks = []

    rec = orcid_record(orcid)
    if rec is None:
        checks.append((False, "The ORCID record could not be read."))
    else:
        if rec["name"] or rec["affiliations"] or rec["works"]:
            checks.append((True, f"The ORCID record has a name, affiliations or works "
                                 f"({rec['affiliations']} affiliations, {rec['works']} works)."))
        else:
            checks.append((False, "The ORCID record is empty: no public name, affiliations or works."))
        if rec["created"]:
            age = (today - rec["created"]).days
            checks.append((age >= cfg["min_orcid_age_days"],
                           f"The ORCID iD was registered {age} days ago "
                           f"(at least {cfg['min_orcid_age_days']} needed)."))

    author = openalex_author(orcid)
    if author is None:
        checks.append((False, "OpenAlex could not be asked."))
    elif not author:
        checks.append((False, "OpenAlex has no author with this ORCID."))
    else:
        n = author.get("works_count") or 0
        checks.append((n >= cfg["min_works"],
                       f"OpenAlex has {n} works of this ORCID, over all years "
                       f"(at least {cfg['min_works']} needed)."))
        names = [author.get("display_name") or ""] + (author.get("display_name_alternatives") or [])
        if rec and rec["name"]:
            same = any(words(rec["name"]) & words(n) for n in names)
            checks.append((same, f"The name in ORCID ({rec['name']}) "
                                 f"{'matches' if same else 'does not match'} the one in OpenAlex ({names[0]})."))

    if wrap is not None:
        path = Path(wrap)
        data = json.loads(path.read_text()) if path.exists() else None
        if data is None:
            checks.append((False, "The preview wrap could not be made."))
        elif data.get("missing"):
            checks.append((False, f"Sources failed for the preview: {', '.join(data['missing'])}."))
        else:
            checks.append((True, "All sources answered for the preview."))

    others = other_orcids(login, orcid, issue)
    if others is None:
        checks.append((False, "The other requests of this GitHub account could not be listed."))
    elif others:
        checks.append((False, f"This GitHub account also asked for: {', '.join(sorted(others))}."))
    else:
        checks.append((True, "This GitHub account asked for no other ORCIDs."))

    return checks, linked(login, orcid, rec)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--orcid", required=True)
    ap.add_argument("--login", required=True)
    ap.add_argument("--issue")
    ap.add_argument("--wrap", help="the wrap JSON of the preview")
    ap.add_argument("--report", help="write the checks as Markdown to this file")
    args = ap.parse_args()

    checks, link = triage(args.orcid.upper(), args.login, args.issue, args.wrap)
    decision = "approve" if all(ok for ok, _ in checks) else "review"
    lines = [f"- {'✅' if ok else '⚠️'} {text}" for ok, text in checks]
    if link:
        lines.append(f"- 🔗 The GitHub account {args.login} and the ORCID record link to each other.")
    report = "\n".join(lines) + "\n"
    if args.report:
        Path(args.report).write_text(report)
    else:
        sys.stderr.write(report)

    out = f"decision={decision}\n"
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(out)
    print(out, end="")


if __name__ == "__main__":
    main()
