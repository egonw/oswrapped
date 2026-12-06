Open Science Wrapped
====================

A Hugo website with a "Wrapped" page for each researcher in `ORCID.txt`
(one ORCID per line). Each page has six sections — open access publishing,
open data and software, presentations, posters and nanopublications,
open methods, open knowledge, open social media — and ends with the list of open
sources the figures came from.

Making wraps
------------

    make wraps                               # wraps that are missing, for all ORCIDs in ORCID.txt
    make wrap ORCID=0000-0001-7542-0286      # one ORCID
    make wraps FORCE=1                       # replace wraps that already exist
    make wraps YEAR=2025                     # another year (default 2026)
    make wrap ORCID=0000-0001-7542-0286 ONLY=nanopubs   # collect one source again
    make serve                               # preview at http://localhost:1313/oswrapped/
    make build                               # write the site to public/

`scripts/wrap.py` (Python 3, `requests`) writes the figures to
`data/wraps/<year>/<orcid>.json` and a stub page to
`content/wraps/<year>/<orcid>.md`. A wrap that exists is never changed unless
`FORCE=1` is given, so the committed JSON is the record of that year.
`scripts/preview.py` (run by the same make commands, or `make previews`) draws
for each wrap a 1200×630 preview card with its key numbers in the night-sky
style, `static/previews/<year>/<orcid>.svg`, and converts it to PNG with
`rsvg-convert` (Debian package `librsvg2-bin`), because social media do not
show SVG. Cards are kept like wraps, unless `FORCE=1`.

When one source failed while a wrap was made (the log says so, and the wrap
then lacks those figures), that source can be asked again on its own with
`ONLY=<code>` (`scripts/wrap.py --only <code>`; several codes with commas,
e.g. `ONLY=nanopubs,social`). This updates the existing JSON in place: only
the parts from that source are replaced, everything else (including the
`generated` date) is kept, and the preview card is drawn again. If the source
fails again, the wrap stays as it was. The codes are listed under
[Sources](#sources).

Every wrap page has metadata for search engines and social media: a
description with the key numbers, a canonical address, Open Graph and Twitter
card tags with the preview card, JSON-LD (a ProfilePage about the Person, with
ORCID, Wikidata and accounts), and `fediverse:creator` with the person's first
fediverse account, so Mastodon shows them as the author of a shared link. For
that, the person must allow the site under Preferences > Public profile >
Verification > Author attribution on their Mastodon server (for this site:
`egonw.github.io`).

The scene behind every page is written by `scripts/scene.py` (`make scene`)
into `layouts/partials/scene.html`. At night it shows, at random on each visit,
slowly moving northern lights or the Milky Way. By day the sun has today's
sunspots: `scripts/sunspots.py` (`make sunspots`; run every day by the GitHub
Action `.github/workflows/sunspots.yml`, which then redeploys the site) finds them in NASA's latest SDO/HMI image of the sun and writes their
positions to `data/sunspots.json` (needs Pillow and numpy: Debian packages
`python3-pil` and `python3-numpy`). Image courtesy of NASA/SDO and the AIA,
EVE, and HMI science teams.

Web service answers are cached for a day in `.cache/` (`make clean-cache`).

Optional environment variables: `OPENALEX_KEY` (a larger OpenAlex budget) and
`CONTACT_EMAIL` (the polite pools of OpenAlex and Crossref).

Sources
-------

The site's About page (`content/about.md`) lists the same sources for visitors,
with the API asked for each. Keep the two in step when a source is added.

Codes for `ONLY=` / `--only`, with the parts of the wrap each replaces. Some
parts combine sources, so a code may ask more than its own source; those are
named too.

| Code | Replaces | Asks |
|------|----------|------|
| `openalex` | open access publishing (`articles`), protocols (`methods.protocols`) | OpenAlex |
| `orcid` | ORCID peer review records (`reviews.orcid`) | ORCID |
| `reviews` | open peer review written and received (`reviews.crossref`, `.written`, `.received`) | Crossref, OpenAlex, DataCite, Zenodo |
| `datacite-zenodo` | open data and software (`data`), slide decks and posters (`outreach`), open methods but protocols (`methods`) | DataCite, Zenodo |
| `nanopubs` | nanopublications (`outreach.nanopubs`) | Nanopub Query |
| `wikimedia` | open knowledge (`knowledge`) | Wikidata, Wikipedia, Wikimedia Commons, XTools, OpenAlex (the DOIs to search for) |
| `social` | open social media (`social`) | Wikidata, ORCID, `accounts.txt`, Mastodon, PeerTube, Bluesky |

The name, Wikidata item and the reviews that come from DataCite and Zenodo
records are not updated by `datacite-zenodo`; use `reviews` for those, or
`FORCE=1` for the whole wrap.

* OpenAlex: works, CC-BY journal articles, preprints, open access status,
  citations received in the year (`counts_by_year`)
* Open peer review written: Crossref (type `peer-review`, with the reviewer's
  ORCID: Peer Community In, F1000Research, Copernicus, ...), Zenodo (peer
  reviews, such as those of PREreview), DataCite (type PeerReview) and OpenAlex
  (type peer-review), counted once per DOI
* Open peer review received: the works of the year with reviews linked at
  Crossref (`has-review`) or written on PREreview (on Zenodo)
* ORCID: peer review records (shown, but not counted as open), name, profile links
* DataCite and Zenodo (by ORCID): datasets, software and their releases, licences,
  views, downloads and citations; a record in both is counted once
* Wikidata: Mastodon address (P4033), Fediverse address (P14793), PeerTube
  channel (P12622) and Bluesky handle (P12361)
* `accounts.txt`: accounts added by hand (ORCID, then the profile address), for
  accounts that are in neither Wikidata nor ORCID
* Zenodo: presentation slide decks and posters
* Open methods: preregistrations and study registrations (such as OSF
  Registries), workflows (such as WorkflowHub), computational notebooks and data
  management plans from DataCite and Zenodo; protocols.io protocols from
  OpenAlex (recognised by their DOI prefix, and not counted as preprints)
* Nanopub Query (through the Nanopub Router): nanopublications signed with the
  ORCID, or with it as creator
* Open knowledge: edits to Wikidata and the Wikipedias (XTools, or the
  MediaWiki API for very active accounts, at most 100,000 edits), openly
  licensed uploads to Wikimedia Commons (CC0, CC BY, CC BY-SA, public domain),
  and Wikipedia pages that hold the DOI of one of the 150 most cited works (the
  Danish, German, English, French and Portuguese Wikipedias, as in Scholia).
  The Wikimedia usernames come from the Wikidata item (property P4174).
* Mastodon-compatible servers, PeerTube servers and the public Bluesky API

Requests
--------

People can ask for their own wrap with the issue form
`.github/ISSUE_TEMPLATE/wrap-request.yml` (linked from the home page; the
`repo` setting in `hugo.toml` gives the repository). It asks for the ORCID,
optional social media accounts and consent to a public page, and labels the
issue `wrap request`.

To accept a request, put the label `approved` on the issue. The workflow
`.github/workflows/request.yml` then runs `scripts/request.py`, which checks
the ORCID (its form and check digit) and the consent box:

* valid and new: the ORCID is added to `ORCID.txt`, and the accounts that look
  like a Mastodon, PeerTube or Bluesky profile address to `accounts.txt`. The
  change is committed, "Make wraps and deploy" is started for that ORCID, and
  the issue gets a comment with the address of the wrap and is closed;
* already in `ORCID.txt`: a comment with the address, and the issue is closed;
* invalid: a comment that says why, and the label `approved` is removed, so it
  can be put on again after the issue is edited.

The labels `wrap request` and `approved` must exist in the repository (Issues >
Labels). To try the script locally on an issue text saved in a file:
`python3 scripts/request.py issue.md` (this changes `ORCID.txt`).

GitHub Action
-------------

`.github/workflows/wrap.yml` runs on every push to `main`/`master` and by
hand (Actions > "Make wraps and deploy" > Run workflow, with optional ORCID,
force, year and "only": source codes, as `ONLY=` above, which need an ORCID). It runs `make wraps`, commits new wraps, builds the site and
deploys it to GitHub Pages (Settings > Pages > Source = "GitHub Actions").
Set `baseURL` in `hugo.toml` if the site is not built by the workflow.

License
-------

The code of Open Science Wrapped (the scripts, templates, styles and
workflows) is free software under the GNU Affero General Public License,
version 3 (AGPL-3.0); see [LICENSE.md](LICENSE.md). The figures in the wraps
come from the open sources named on each page, under their own terms.
