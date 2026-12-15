Sources
=======

One script per source of the table on the About page (`content/about.md`).
Each script asks one web service. Its first lines say which panels use it and
which API it asks. Each script can also be run on its own, and prints what it
gives as JSON, for example:

    python3 scripts/sources/gbif.py 0000-0001-7542-0286 2026
    python3 scripts/sources/fediverse.py egonw@social.edu.nl 2026

Run a script without arguments to see what it needs. Answers are cached for a
day in `.cache`, as for `scripts/wrap.py`.

| Source on the About page | Script |
|---|---|
| OpenAlex | `openalex.py` |
| BioHackrXiv index | `biohackrxiv.py` |
| Crossref | `crossref.py` |
| ORCID | `orcid.py` |
| PREreview | `prereview.py` |
| DataCite | `datacite.py` |
| Zenodo | `zenodo.py` |
| OpenCitations | `opencitations.py` |
| GitHub, GitLab and Codeberg | `forges.py` |
| OERSI | `oersi.py` |
| DALIA | `dalia.py` |
| ELIXIR | `elixir.py` |
| Nanopublication network | `nanopubs.py` |
| Wikidata | `wikidata.py` |
| XTools | `xtools.py` |
| GBIF | `gbif.py` |
| Wikidata, Wikipedia and Wikimedia Commons | `wikimedia.py` |
| Mastodon and other fediverse servers | `fediverse.py` |
| PeerTube servers | `peertube.py` |
| Bluesky | `bluesky.py` |
| Rogue Scholar | `rogue_scholar.py` |

Two helpers are not sources: `web.py` (web access, with the cache) and
`common.py` (DOIs, licences, and the accounts added by hand in `accounts.txt`).

The sources only ask and read. Counting, and merging what several sources
know about the same thing (a record in both DataCite and Zenodo, for
example), is done in `scripts/sections.py`.
