"""Web access shared by all sources: GET and POST of JSON, with a disk cache.

Answers of web services are cached for a day in WRAP_CACHE_DIR (default:
.cache). Cached answers written before FRESH_SINCE (seconds since 1970) are
not used: scripts/wrap.py sets it with --fresh and --fresh-since.

Each source module can also be run on its own, to see what it gives, for
example:

  python3 scripts/sources/gbif.py 0000-0001-7542-0286 2026
"""

import hashlib
import json
import os
import sys
import time
import tomllib
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = Path(os.environ.get("WRAP_CACHE_DIR", ROOT / ".cache"))
CACHE_HOURS = 24
# Cached answers written before this time (seconds since 1970) are not used:
# set by --fresh and --fresh-since of scripts/wrap.py.
FRESH_SINCE = 0
# Web services (Wikimedia in particular) ask scripts to say who runs them: the
# User-Agent names the project's repository, the "repo" setting in hugo.toml.
REPO = tomllib.loads((ROOT / "hugo.toml").read_text()).get("params", {}).get("repo", "")
USER_AGENT = f"OpenScienceWrapped/0.1 (+{REPO})" if REPO else "OpenScienceWrapped/0.1"
if os.environ.get("CONTACT_EMAIL"):
    USER_AGENT += f" mailto:{os.environ['CONTACT_EMAIL']}"

session = requests.Session()
session.headers["User-Agent"] = USER_AGENT


def log(*args):
    print(*args, file=sys.stderr)


def cached(path):
    """Whether the cached answer in path can be used: less than CACHE_HOURS
    old, and not from before FRESH_SINCE."""
    if not path.exists():
        return False
    mtime = path.stat().st_mtime
    return time.time() - mtime < CACHE_HOURS * 3600 and mtime >= FRESH_SINCE


def get_json(url, params=None, headers=None, cache=True):
    """GET a JSON document, with a disk cache. Returns None on 404."""
    key_src = url + json.dumps(params or {}, sort_keys=True)
    path = CACHE_DIR / (hashlib.sha256(key_src.encode()).hexdigest() + ".json")
    if cache and cached(path):
        return json.loads(path.read_text())
    for attempt in range(5):
        resp = session.get(url, params=params, headers=headers or {}, timeout=60)
        if resp.status_code == 429 or resp.status_code >= 500:
            # wait as long as the server asks (Retry-After), else back off
            wait = resp.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 120) if wait.isdigit() else 2 ** attempt * 3)
            continue
        break
    if resp.status_code == 404:
        data = None
    else:
        resp.raise_for_status()
        data = resp.json()
    if cache:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return data


def post_json(url, payload, headers=None, cache=True):
    """POST a JSON document (GraphQL) and return the JSON answer, with the disk cache of get_json."""
    key_src = "POST " + url + json.dumps(payload, sort_keys=True)
    path = CACHE_DIR / (hashlib.sha256(key_src.encode()).hexdigest() + ".json")
    if cache and cached(path):
        return json.loads(path.read_text())
    for attempt in range(5):
        resp = session.post(url, json=payload, headers=headers or {}, timeout=60)
        if resp.status_code == 429 or resp.status_code >= 500:
            wait = resp.headers.get("Retry-After", "")
            time.sleep(min(int(wait), 120) if wait.isdigit() else 2 ** attempt * 3)
            continue
        break
    resp.raise_for_status()
    data = resp.json()
    # GraphQL reports errors (a refused token, for example) in a 200 answer:
    # those are not cached, so that the next run asks again.
    if cache and not data.get("errors"):
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data))
    return data


def sparql(endpoint, query):
    """The result rows (bindings) of a SPARQL SELECT query, through get_json."""
    data = get_json(endpoint, {"query": query},
                    headers={"Accept": "application/sparql-results+json"}) or {}
    return (data.get("results") or {}).get("bindings")


def cli(fn, usage):
    """Run a source on its own: call fn with the command line arguments (a
    year as a number) and print what it gives as JSON."""
    args = sys.argv[1:]
    if len(args) != len(usage.split()) or "-h" in args or "--help" in args:
        module = sys.modules["__main__"]
        print((module.__doc__ or "").strip() + f"\n\nUsage: {Path(sys.argv[0]).name} {usage}",
              file=sys.stderr)
        sys.exit(2)
    args = [int(a) if name == "YEAR" else a for name, a in zip(usage.split(), args)]
    print(json.dumps(fn(*args), indent=2, ensure_ascii=False, default=sorted))
