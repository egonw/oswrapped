#!/usr/bin/env python3
"""Turn the failures that scripts/wrap.py wrote to $WRAP_REPORT into a
"heads-up" for an issue comment (Markdown, on standard output). Prints
nothing when nothing failed.

Usage:
  scripts/report.py FILE [ORCID]

With ORCID, only the failures of that ORCID. Needs only the Python standard
library.
"""

import sys
from pathlib import Path

# What each code of wrap.py collects, as the reader of the wrap sees it.
PARTS = {
    "person": "your name and Wikidata item",
    "openalex": "open access publishing (works, citations, preprints) and protocols",
    "biohackrxiv": "BioHackrXiv preprints that OpenAlex misses",
    "orcid": "the peer review records in your ORCID record",
    "reviews": "open peer review written and received",
    "datacite-zenodo": "open data and software, slide decks, posters, other open methods and learning resources",
    "oer": "open educational resources in OERSI and DALIA",
    "elixir": "training materials and courses in ELIXIR's training registries, and the older ones updated in the year",
    "opencitations": "citations of your data and software in the year",
    "repositories": "code repositories worked on and their CITATION.cff",
    "nanopubs": "nanopublications",
    "wikimedia": "edits to Wikidata and Wikipedia, and uploads to Wikimedia Commons",
    "gbif": "biodiversity records on GBIF",
    "social": "posts on open social media",
    "rogue-scholar": "blog posts archived by Rogue Scholar, and the citations to them",
}


def failures(path, orcid=None):
    p = Path(path)
    if not p.exists():
        return []
    out = []
    for line in p.read_text().splitlines():
        fields = line.split("\t")
        if len(fields) == 4 and (orcid is None or fields[0] == orcid) and fields not in out:
            out.append(fields)
    return out


def heads_up(rows):
    if not rows:
        return ""
    orcid = rows[0][0]
    lines = ["**Heads-up:** not every source could be asked, so some figures are missing (shown as –) for now:", ""]
    for _, part, service, what in rows:
        lines.append(f"* {PARTS.get(part, part)}: {service} {what} (`{part}`)")
    codes = ",".join(dict.fromkeys(part for _, part, _, _ in rows))
    lines += ["", "This is usually a busy or briefly unavailable service. The rest is there; "
                  f"a maintainer can collect the missing parts later with `make wrap ORCID={orcid} ONLY={codes}`."]
    return "\n".join(lines)


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    text = heads_up(failures(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None))
    if text:
        print(text)


if __name__ == "__main__":
    main()
