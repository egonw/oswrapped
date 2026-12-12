#!/usr/bin/env python3
"""Handle an approved wrap request: an issue made with the issue form
.github/ISSUE_TEMPLATE/wrap-request.yml.

Reads the issue text (from the environment variable ISSUE_BODY, or from a
file given as argument), checks the ORCID (its form and its check digit) and
the consent box, and adds the ORCID to ORCID.txt, the account addresses to
accounts.txt, and the chosen look of the preview card (day, summer) to
cards.txt. Writes what happened as key=value lines to $GITHUB_OUTPUT (or
standard output) for the workflow .github/workflows/request.yml:

  result   added | exists | invalid
  orcid    the ORCID, when one was found
  url      the address the wrap will have
  year     the year of the wrap, when it was added
  message  a text for a comment on the issue

Needs only the Python standard library.
"""

import os
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORCID_RE = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dXx])")
# Profile addresses accepted for accounts.txt: Mastodon and other fediverse
# servers (/@name), PeerTube (/a/, /c/, /accounts/, /video-channels/) and Bluesky.
ACCOUNT_RE = re.compile(
    r"^https://[a-z0-9.-]+\.[a-z]{2,}/(@[A-Za-z0-9_.-]+|(a|c|accounts|video-channels)/[A-Za-z0-9_.-]+)/?$"
    r"|^https://bsky\.app/profile/[A-Za-z0-9_.:-]+/?$")


def valid_orcid(orcid):
    """The ORCID check digit (ISO 7064 MOD 11-2)."""
    digits = orcid.replace("-", "")
    total = 0
    for d in digits[:15]:
        total = (total + int(d)) * 2
    check = (12 - total % 11) % 11
    return digits[15].upper() == ("X" if check == 10 else str(check))


def sections(body):
    """The answers of the issue form: {heading: text}."""
    out, current = {}, None
    for line in body.splitlines():
        m = re.match(r"^###\s+(.*\S)\s*$", line)
        if m:
            current = m.group(1)
            out[current] = []
        elif current:
            out[current].append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def card_style(answer):
    """The ticked looks of the preview card, as words for cards.txt: [], or "day" and/or "summer"."""
    ticked = lambda word: re.search(rf"-\s*\[[xX]\]\s*\W*{word}:", answer)  # noqa: E731
    return [w for w in ("day", "summer") if ticked(w.capitalize())]


def site():
    cfg = tomllib.loads((ROOT / "hugo.toml").read_text())
    return cfg["baseURL"].rstrip("/") + "/", cfg.get("params", {}).get("year", 2026)


def handle(body):
    answers = sections(body)
    base, year = site()
    m = ORCID_RE.search(answers.get("ORCID", ""))
    if not m:
        return {"result": "invalid",
                "message": "I could not find an ORCID iD in the request. It looks like 0000-0002-1825-0097. "
                           "Please edit the issue and put your ORCID iD in the ORCID field."}
    orcid = m.group(1).upper()
    url = f"{base}wraps/{year}/{orcid}/"
    if not valid_orcid(orcid):
        return {"result": "invalid", "orcid": orcid,
                "message": f"{orcid} is not a valid ORCID iD: its last character does not match the others. "
                           "Please check it for a typing error and edit the issue."}
    consent = answers.get("Your page is public", "")
    if not re.search(r"-\s*\[[xX]\]", consent):
        return {"result": "invalid", "orcid": orcid,
                "message": "The box that agrees to a public page is not ticked. Please edit the issue and tick it."}

    orcid_file = ROOT / "ORCID.txt"
    known = [l.split("#", 1)[0].strip().replace("https://orcid.org/", "")
             for l in orcid_file.read_text().splitlines()]
    if orcid in known:
        return {"result": "exists", "orcid": orcid, "url": url,
                "message": f"{orcid} is already in the list. Its Open Science Wrapped is at {url}"}

    text = orcid_file.read_text()
    orcid_file.write_text(text + ("" if text.endswith("\n") or not text else "\n") + orcid + "\n")

    accounts, skipped = [], []
    for line in answers.get("Social media accounts (optional)", "").splitlines():
        line = line.strip().strip("<>")
        if not line or line == "_No response_":
            continue
        (accounts if ACCOUNT_RE.match(line) else skipped).append(line)
    if accounts:
        acc_file = ROOT / "accounts.txt"
        text = acc_file.read_text() if acc_file.exists() else ""
        acc_file.write_text(text + ("" if text.endswith("\n") or not text else "\n")
                            + "".join(f"{orcid} {a}\n" for a in accounts))

    card = card_style(answers.get("Your preview image (optional)", ""))
    if card:
        card_file = ROOT / "cards.txt"
        text = card_file.read_text() if card_file.exists() else ""
        card_file.write_text(text + ("" if text.endswith("\n") or not text else "\n")
                             + f"{orcid} {' '.join(card)}\n")

    message = f"Thanks! {orcid} has been added. Your Open Science Wrapped {year} is being made, and will be at {url} in a few minutes."
    if accounts:
        message += f" Accounts added: {', '.join(accounts)}."
    if card:
        message += (f" Your preview image shows a {'summer' if 'summer' in card else 'winter'} "
                    f"{'day' if 'day' in card else 'night'}.")
    if skipped:
        message += (f" Not added, because they do not look like a profile address on Mastodon, PeerTube or Bluesky: "
                    f"{', '.join(skipped)}.")
    return {"result": "added", "orcid": orcid, "year": year, "url": url, "message": message}


def main():
    body = Path(sys.argv[1]).read_text() if len(sys.argv) > 1 else os.environ.get("ISSUE_BODY", "")
    out = handle(body)
    lines = "".join(f"{k}={v}\n" for k, v in out.items())
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(lines)
    print(lines, end="")


if __name__ == "__main__":
    main()
