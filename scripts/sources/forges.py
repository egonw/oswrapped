"""GitHub, GitLab and Codeberg: public code repositories worked on in the year.

Used for panel 3: the public repositories with commits, pull requests or
merge requests in the year, and whether they have a CITATION.cff. The
usernames come from Wikidata (P2037, P8827, P12045), the ORCID record and
accounts.txt (see scripts/sections.py).

APIs: GitHub GraphQL API (contributionsCollection, needs a token), GitLab
REST API (users/{id}/events), Codeberg (Forgejo) API
(users/{user}/activities/feeds)

Environment: GITHUB_TOKEN, needed for GitHub (the GitHub Actions have one).
"""

import os
from collections import Counter

from common import iso_year
from web import cli, get_json, post_json

FORGES = {"github": "github.com", "gitlab": "gitlab.com", "codeberg": "codeberg.org"}


def github(user, year):
    """The public GitHub repositories the user committed to or opened pull
    requests in during the year, and whether they have a CITATION.cff. Needs
    a token (GITHUB_TOKEN): GitHub's GraphQL API asks for one."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise ValueError("GitHub needs a token (GITHUB_TOKEN)")
    repo = ("repository { nameWithOwner url isPrivate isFork "
            "cff: object(expression: \"HEAD:CITATION.cff\") { id } }")
    query = f"""query($login: String!, $from: DateTime!, $to: DateTime!) {{
  user(login: $login) {{ contributionsCollection(from: $from, to: $to) {{
    commitContributionsByRepository(maxRepositories: 100) {{ contributions {{ totalCount }} {repo} }}
    pullRequestContributionsByRepository(maxRepositories: 100) {{ contributions {{ totalCount }} {repo} }}
  }} }} }}"""
    data = post_json("https://api.github.com/graphql",
                     {"query": query, "variables": {"login": user, "from": f"{year}-01-01T00:00:00Z",
                                                    "to": f"{year}-12-31T23:59:59Z"}},
                     headers={"Authorization": f"bearer {token}"})
    if data.get("errors") and not (data.get("data") or {}).get("user"):
        if any(e.get("type") == "NOT_FOUND" for e in data["errors"]):
            return []
        raise ValueError(f"GitHub: {data['errors'][0].get('message')}")
    coll = ((data.get("data") or {}).get("user") or {}).get("contributionsCollection") or {}
    out = {}
    for kind in ("commitContributionsByRepository", "pullRequestContributionsByRepository"):
        for c in coll.get(kind) or []:
            r = c["repository"]
            if r["isPrivate"]:
                continue
            item = out.setdefault(r["nameWithOwner"].lower(), {
                "forge": "GitHub", "name": r["nameWithOwner"], "url": r["url"],
                "fork": r["isFork"], "citation_cff": bool(r.get("cff")), "contributions": 0})
            item["contributions"] += c["contributions"]["totalCount"]
    return list(out.values())


def gitlab(user, year, base="https://gitlab.com/api/v4", max_pages=20):
    """The public gitlab.com projects the user pushed to or opened merge requests in during the year."""
    users = get_json(f"{base}/users", {"username": user}) or []
    if not users:
        return []
    counts = Counter()
    for page in range(1, max_pages + 1):
        events = get_json(f"{base}/users/{users[0]['id']}/events",
                          {"after": f"{year - 1}-12-31", "before": f"{year + 1}-01-01",
                           "per_page": 100, "page": page}) or []
        for e in events:
            action = e.get("action_name") or ""
            if e.get("project_id") and (action.startswith("pushed") or
                                        (action == "opened" and e.get("target_type") == "MergeRequest")):
                counts[e["project_id"]] += (e.get("push_data") or {}).get("commit_count") or 1
        if len(events) < 100:
            break
    out = []
    for pid, n in counts.items():
        p = get_json(f"{base}/projects/{pid}")
        if not p or p.get("visibility") != "public":
            continue
        cff = p.get("default_branch") and get_json(
            f"{base}/projects/{pid}/repository/files/CITATION.cff", {"ref": p["default_branch"]})
        out.append({"forge": "GitLab", "name": p["path_with_namespace"], "url": p["web_url"],
                    "fork": bool(p.get("forked_from_project")), "citation_cff": bool(cff),
                    "contributions": n})
    return out


def codeberg(user, year, base="https://codeberg.org/api/v1", max_pages=40):
    """The public Codeberg repositories the user pushed to or opened pull requests in during the year."""
    if not get_json(f"{base}/users/{user}"):
        return []
    counts = Counter()
    for page in range(1, max_pages + 1):
        feed = get_json(f"{base}/users/{user}/activities/feeds",
                        {"only-performed-by": "true", "limit": 50, "page": page}) or []
        older = False
        for a in feed:
            y = iso_year(a.get("created"))
            if y and y < year:
                older = True
                continue
            if y == year and a.get("op_type") in ("commit_repo", "create_pull_request") and a.get("repo"):
                counts[a["repo"]["full_name"]] += 1
        if older or len(feed) < 50:
            break
    out = []
    for name, n in counts.items():
        r = get_json(f"{base}/repos/{name}")
        if not r or r.get("private"):
            continue
        cff = get_json(f"{base}/repos/{name}/contents/CITATION.cff")
        out.append({"forge": "Codeberg", "name": r["full_name"], "url": r["html_url"],
                    "fork": bool(r.get("fork")), "citation_cff": bool(cff), "contributions": n})
    return out


REPOSITORIES = {"github": github, "gitlab": gitlab, "codeberg": codeberg}


if __name__ == "__main__":
    cli(lambda forge, user, year: REPOSITORIES[forge](user, year), "FORGE USER YEAR")
