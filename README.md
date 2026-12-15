Open Science Wrapped
====================

A Hugo website with a "Wrapped" page for each researcher in `ORCID.txt`
(one ORCID per line). Each page has eight panels — open access publishing,
open data, open software, presentations, posters and nanopublications,
open methods, open education, open knowledge, open social media — and ends
with the list of open sources the figures came from.

Setting up
----------

The scripts need Python 3.11 or newer with the packages in
`requirements.txt`: `requests` for everything, and Pillow and numpy only
for `scripts/sunspots.py`. The preview cards also need `rsvg-convert` and
the Noto fonts, and the site needs [Hugo](https://gohugo.io/) (the extended
edition, as in `.github/workflows/wrap.yml`).

On Debian or Ubuntu, the system packages are enough:

    sudo apt install python3 python3-requests python3-pil python3-numpy \
                     librsvg2-bin fonts-noto-core hugo

Elsewhere, or for packages that your system does not have, use a virtual
environment:

    make install

This makes `.venv/` (with `--system-site-packages`, so Python packages that
are installed on the system already are used, and pip only adds what is
missing), installs `requirements.txt` into it, and says whether
`rsvg-convert` and `hugo` are missing. You do not need to activate it: when
`.venv/` exists, every `make` command runs the scripts with its Python
(`make ... PYTHON=python3` uses another one). To run a script by hand, use
`.venv/bin/python3 scripts/wrap.py ...`, or first `. .venv/bin/activate`.

Making wraps
------------

    make wraps                               # wraps that are missing, for all ORCIDs in ORCID.txt
    make wrap ORCID=0000-0001-7542-0286      # one ORCID
    make wraps FORCE=1                       # replace wraps that already exist
    make wraps YEAR=2025                     # another year (default 2026)
    make wrap ORCID=0000-0001-7542-0286 ONLY=nanopubs   # collect one source (again)
    make wraps ONLY=gbif                     # the same, for every wrap that exists
    make wrap ORCID=0000-0001-7542-0286 FORCE=1 FRESH=1   # again, without cached answers
    make serve                               # preview at http://localhost:1313/oswrapped/
    make build                               # write the site to public/

`scripts/wrap.py` (Python 3, `requests`) writes the figures to
`data/wraps/<year>/<orcid>.json` and a stub page to
`content/wraps/<year>/<orcid>.md`. A wrap that exists is never changed unless
`FORCE=1` is given, so the committed JSON is the record of that year.
`scripts/preview.py` (run by the same make commands, or `make previews`) draws
for each wrap a 1200×630 preview card in the style of the site: the person's
two highlights in large (as in the boxes on the front page) and the key
numbers of the other four panels below them. The card shows a winter night,
unless `cards.txt` asks for another look: a line with the ORCID and `day`
and/or `summer` gives a sky by day with the sun, and/or green hills with
leafy trees (and fireflies by night). It writes the card to
`static/previews/<year>/<orcid>.svg` and converts it to PNG with
`rsvg-convert` (Debian package `librsvg2-bin`), because social media do not
show SVG. Cards are kept like wraps, unless `FORCE=1`.

`make wrap` collects a wrap source by source, each a separate run of
`scripts/wrap.py --only <code>` (the codes are listed under
[Sources](#sources), and in `SOURCES` in the `Makefile`). The JSON is written
after every source, so when one fails (a server is down, a rate limit), the
others go on and what they collected is kept. A source that failed is listed
under `"missing"` in the JSON, its figures show as – on the page, with a note
that names it, and `make wrap` ends with an error that names it. Missing parts
are not collected again by themselves: `make wrap` and `make wraps` keep a
wrap that exists, also one with missing parts (they only say what it lacks).
To collect them, use `FORCE=1` (every source again) or `ONLY=<code>`.

`ONLY=<code>` collects just that source (again), also in a complete wrap;
several codes go with commas, e.g. `ONLY=nanopubs,social`. Only the parts
from that source are replaced and everything else is kept. If the source
fails again, its parts stay as they were. The preview card is drawn again
after every `make wrap` that collected something. With `FORCE=1` every
source is collected again; a source that fails then keeps its earlier
figures.

`scripts/wrap.py ORCID` without `--only` still collects a whole wrap in one
go, as before, but writes nothing when one of the main sources fails.

The front page shows the six latest wraps (newest first, by `created` in the JSON: the time, in UTC, the wrap was started) as
boxes with the name, the ORCID and two highlights, with a link to the page
with all wraps by year (`/wraps/`). The highlights are the person's two strongest figures, from different
panels: each figure is compared with a typical value for its kind (500
citations, 20 nanopublications, 1,000 Wikidata edits, ...) on a log scale.
The typical values are in `layouts/partials/highlights.html`.

Every wrap page has metadata for search engines and social media: a
description with the key numbers, a canonical address, Open Graph and Twitter
card tags with the preview card, JSON-LD (a ProfilePage about the Person, with
ORCID, Wikidata and accounts), and `fediverse:creator` with the person's first
fediverse account, so Mastodon shows them as the author of a shared link. For
that, the person must allow the site under Preferences > Public profile >
Verification > Author attribution on their Mastodon server (for this site:
`egonw.github.io`).

The page `/network/` (`content/network.md`, `layouts/_default/network.html`)
shows the wraps of the year as a network: each wrap is linked to its most
similar wraps, by the numbers of what the person did in the open, with as
many links as give a median of about three per wrap; each dot has the colour
of the panel in which the person stands out most. Hugo writes the numbers
into the page (`layouts/partials/network-data.html`), and
`static/js/network.js` computes the links and draws them in the browser, so
the network follows the wraps without a script to run. It uses d3 5.16
(`static/js/d3.min.js`, BSD-3-Clause, see `static/js/d3.LICENSE`), copied from
the Debian package `node-d3` (`/usr/share/nodejs/d3/dist/d3.min.js`).

The scene behind every page is written by `scripts/scene.py` (`make scene`)
into `layouts/partials/scene.html`. Two buttons in the header switch it
between day and night, and between winter and summer; the choices are
remembered in the browser. Without a choice, day or night follows the
browser's light or dark preference, and the season is the one where the
visitor is, from the month and the time zone (a southern-hemisphere time
zone has summer from October to March). In winter the hills are snowy and
the night shows, at random on each visit, slowly moving northern lights or
the Milky Way; in summer the hills are green with leafy trees, the sun stands
higher, and the night shows the Milky Way with fireflies. By day the sun has today's
sunspots: `scripts/sunspots.py` (`make sunspots`; run every day by the GitHub
Action `.github/workflows/sunspots.yml`, which then redeploys the site) finds them in NASA's latest SDO/HMI image of the sun and writes their
positions to `data/sunspots.json` (needs Pillow and numpy: Debian packages
`python3-pil` and `python3-numpy`). It also finds that image in SDO's archive
(the "latest" image is replaced every 15 minutes, the archive copy stays),
so by day a click on the sun, and the credit in the footer, open the image
the sunspots come from. Image courtesy of NASA/SDO and the AIA, EVE, and HMI
science teams.

Web service answers are cached for a day in `.cache/` (`make clean-cache`).
`FORCE=1` does not change that: it replaces the wrap, but with the answers in
the cache. Add `FRESH=1` (`scripts/wrap.py --fresh`) to ask the web services
again, for example after someone added their GitHub account to Wikidata:
answers cached before the run are then not used, and the new answers are
cached for the rest of the run (and the day). It goes with `FORCE=1` and with
`ONLY=`, e.g. `make wrap ORCID=... ONLY=repositories FRESH=1`.

Optional environment variables: `OPENALEX_KEY` (a larger OpenAlex budget),
`OPENCITATIONS_TOKEN` (an [OpenCitations access token](https://opencitations.net/accesstoken)),
`GITHUB_TOKEN` (needed for GitHub repositories; any token that can read public data)
and `CONTACT_EMAIL` (the polite pools of OpenAlex and Crossref). In the GitHub
Actions, the first two are repository secrets of the same name, and
`GITHUB_TOKEN` is the token every workflow gets.

Sources
-------

The site's About page (`content/about.md`) lists the same sources for visitors,
with the API asked for each. Keep the two in step when a source is added.

Each source on the About page has its own script in
[`scripts/sources/`](scripts/sources/), named in the table's Script column:
it asks one web service, says in its first lines what it is used for, and can
be run on its own to see what it gives (`python3 scripts/sources/gbif.py
0000-0001-7542-0286 2026`). `scripts/sections.py` makes the panels of a wrap
from what the sources give (it counts, and merges records that several sources
know), and `scripts/wrap.py` puts the panels together and writes the wrap. A
new source gets a script of its own, a row on the About page and, when it can
be collected on its own, a code below.

The codes of the sources, for `ONLY=` and `--only`, in the order `make wrap`
collects them, with the parts of the wrap each replaces. Some parts combine
sources, so a code may ask more than its own source; those are named too.

| Code | Replaces | Asks |
|------|----------|------|
| `person` | the name, the Wikidata item and the date the wrap was made (`name`, `wikidata`, `generated`) | ORCID, Wikidata |
| `openalex` | the OpenAlex author id (`openalex`), open access publishing (`articles`), protocols (`methods.protocols`) | OpenAlex, Rogue Scholar (the DOIs of blog posts, left out) |
| `biohackrxiv` | BioHackrXiv preprints that OpenAlex misses (`biohackrxiv`, added to `articles.preprint_list`) | BioHackrXiv index, Crossref (the dates) |
| `orcid` | ORCID peer review records (`reviews.orcid`) | ORCID |
| `reviews` | open peer review written and received (`reviews.crossref`, `.written`, `.received`) | Crossref, OpenAlex, DataCite, Zenodo |
| `datacite-zenodo` | open data and software (`data`), slide decks and posters (`outreach`), open methods but protocols (`methods`), learning resources from DataCite and Zenodo (`education.repositories`) | DataCite, Zenodo |
| `oer` | open educational resources from OERSI and DALIA (`education.oersi`, `.dalia`) | OERSI, DALIA |
| `elixir` | training materials and courses from ELIXIR's training registries (`education.elixir`), and the older ones updated in the year (`education.elixir_updated`) | ELIXIR (BioSODA SPARQL endpoint) |
| `repositories` | public repositories worked on in the year and their CITATION.cff (`repositories`) | Wikidata and ORCID (the usernames), GitHub (needs `GITHUB_TOKEN`), GitLab.com, Codeberg |
| `opencitations` | citations in the year of data and software of any year (`citations`) | OpenCitations, OpenAlex (the DOIs and its yearly counts) |
| `nanopubs` | nanopublications (`outreach.nanopubs`) | Nanopub Query |
| `wikimedia` | open knowledge (`knowledge`), except GBIF | Wikidata, Wikipedia, Wikimedia Commons, XTools, OpenAlex (the DOIs to search for) |
| `gbif` | biodiversity records (`knowledge.gbif`) | GBIF |
| `social` | open social media (`social`) | Wikidata, ORCID, `accounts.txt`, Mastodon, PeerTube, Bluesky |
| `rogue-scholar` | blog posts and the citations to them in the year, shown with open social media (`blogs`) | Rogue Scholar, OpenCitations, OpenAlex (its yearly counts) |

The reviews that come from DataCite and Zenodo records are not updated by
`datacite-zenodo`; use `reviews` for those. A wrap that `make wrap` starts
lists every code as missing until that source has been collected, so a run
that was stopped half-way shows what it still lacks.

* OpenAlex: works, CC-BY journal articles, preprints, open access status,
  citations received in the year (`counts_by_year`)
* BioHackrXiv index (`index.biohackrxiv.org/api/v1/listAuthors.json`): the
  BioHackrXiv preprints of each ORCID, with the dates from Crossref; those that
  OpenAlex misses (same OSF id or title) are added to the preprints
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
* `exclude.txt`: works that OpenAlex wrongly gives to an ORCID (ORCID, then
  the DOI or OpenAlex id of the work); they are left out of every panel. To
  apply a new line to a wrap that exists: `make wrap ORCID=... ONLY=openalex,reviews,wikimedia`
* DataCite and Zenodo: presentation slide decks and posters (Zenodo, Figshare
  and other repositories that register their DOIs at DataCite)
* Open education: learning resources with the ORCID, published in the year:
  lessons on Zenodo, DataCite records with the resource type "Educational
  resource", "Learning Object" and the like (Figshare and university
  repositories), resources in [OERSI](https://oersi.org/) (search API, by
  `creator.id`) and in [DALIA](https://search.dalia.education/) (SPARQL at
  `search.dalia.education/sparql-api`; DALIA has little time for maintenance,
  so expect it to fail now and then), and training materials and courses in
  ELIXIR's training registries, such as [TeSS](https://tess.elixir-europe.org/)
  (SPARQL at `biosoda.unil.ch/elixir-trainer/sparql`, by `schema:author` and
  `schema:contributor`; the year is that of `datePublished`, else of
  `dateCreated`; older ones with a `dateModified` in the year are listed apart
  as updated, like a software release, in `education.updated_list`, and not
  counted with the others). `scripts/wrap.py` merges them into
  `education.list`, with each resource once (same DOI, of any version, address
  or title), after `datacite-zenodo`, after `oer` and after `elixir`. Only CC0, CC BY, CC BY-SA,
  public domain and free and open source licences (MIT, Apache, BSD, GPL,
  GNU FDL, ...) count as open; NC, ND and resources without a licence are
  listed but not counted. Licences are read from Creative Commons,
  SPDX, opensource.org and GNU addresses as well as from ids. Wraps made before this panel do not show it
  until both codes are collected: `make wraps ONLY=datacite-zenodo,oer`; to add
  ELIXIR to wraps made before it: `make wraps ONLY=elixir`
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
  Also biodiversity records on GBIF: occurrences of the year with the ORCID
  as recorder (`recordedByID`) or identifier (`identifiedByID`).
* Mastodon-compatible servers, PeerTube servers and the public Bluesky API
* Rogue Scholar (InvenioRDM API, by ORCID): blog posts, per blog, and the
  citations made in the year to them (OpenCitations by creation date, or the
  yearly counts of OpenAlex when those are higher). Works with the DOI of one
  of these posts are left out of the OpenAlex works (`openalex` asks Rogue
  Scholar for the DOIs too), so that a post is not also counted as an article

Requests
--------

People can ask for their own wrap with the issue form
`.github/ISSUE_TEMPLATE/wrap-request.yml` (linked from the home page; the
`repo` setting in `hugo.toml` gives the repository). It asks for the ORCID,
optional social media accounts and consent to a public page, and labels the
issue `wrap request`.

When such an issue is opened or edited (and not approved yet), the workflow
`.github/workflows/preview.yml` checks it as below and, if it is valid, makes
the wrap and its preview card in the GitHub runner. Only the card is kept: it
goes on the branch `previews` (`requests/<issue>/<orcid>.png`, a branch of its
own, without the site) and is shown in a comment on the issue, with a heads-up
when sources failed. Nothing is committed to `main`, so the site does not show
the wrap before the request is approved. The web answers of the preview are
kept in the Actions cache (key `wrap-cache-<orcid>-...`); when the request is
approved, "Make wraps and deploy" starts from them, so the sources are not
asked twice. As always, `scripts/wrap.py` uses cached answers only when they
are less than a day old, and failed requests are never cached, so a source
that failed in the preview is asked again.

The preview then checks whether the request looks serious, with
`scripts/triage.py` (the limits are in `triage.toml`): the ORCID record is not
empty and was registered at least 30 days ago, OpenAlex knows the ORCID with at
least 3 works (over all years), the names in ORCID and OpenAlex share a word,
no source failed for the preview, and the GitHub account did not ask for
other ORCIDs. A check that cannot be done (a service that does not answer)
counts as failed. The checks are listed in the preview comment, and the issue
gets the label `looks ok` or `needs review`. When the repository variable
`AUTO_APPROVE` is `true` (Settings > Secrets and variables > Actions >
Variables), a request that passes every check is approved straight away: it
gets the labels `approved` and `auto-approved`, and the preview starts
`request.yml` for it. Without that variable, nothing is approved
automatically, and the labels show what would have been. A request with
`needs review` waits for a maintainer. To try the checks locally:
`python3 scripts/triage.py --orcid 0000-0001-7542-0286 --login egonw`.

To accept a request, put the label `approved` on the issue. The workflow
`.github/workflows/request.yml` then runs `scripts/request.py`, which checks
the ORCID (its form and check digit) and the consent box:

* valid and new: the ORCID is added to `ORCID.txt`, the accounts that look
  like a Mastodon, PeerTube or Bluesky profile address to `accounts.txt`, and
  the look of the preview card that the form's two optional boxes ask for
  (day, summer) to `cards.txt` (the preview of the request already uses it). The
  change is committed, "Make wraps and deploy" is started for that ORCID, and
  the issue gets a comment with the address of the wrap and is closed. When
  sources fail while that wrap is made, "Make wraps and deploy" adds a
  heads-up to the issue that says which service failed and how to collect
  the missing parts later (`scripts/report.py`, from the failures that
  `scripts/wrap.py` writes to the file in `WRAP_REPORT`);
* already in `ORCID.txt`: a comment with the address, and the issue is closed;
* invalid: a comment that says why, and the label `approved` is removed, so it
  can be put on again after the issue is edited.

The labels `wrap request` and `approved` must exist in the repository (Issues >
Labels); the preview makes `looks ok`, `needs review` and `auto-approved`
itself. To try the script locally on an issue text saved in a file:
`python3 scripts/request.py issue.md` (this changes `ORCID.txt`).

GitHub Action
-------------

`.github/workflows/wrap.yml` runs on every push to `main`/`master` and by
hand (Actions > "Make wraps and deploy" > Run workflow, with optional ORCID,
year and "only": source codes, as `ONLY=` above, which need an ORCID). It never
uses `FORCE=1`, so it only makes wraps that do not exist yet; collect parts of
an existing wrap with "only", or locally with `FORCE=1`.
It runs `make wraps`, commits new wraps, builds the site and deploys it to
GitHub Pages (Settings > Pages > Source = "GitHub Actions"). When a source
fails, the step "Make wraps" is marked as failed, but the wraps are still
committed and deployed with what was collected; the missing parts stay
missing until they are collected by hand.
Set `baseURL` in `hugo.toml` if the site is not built by the workflow.

License
-------

The code of Open Science Wrapped (the scripts, templates, styles and
workflows) is free software under the GNU Affero General Public License,
version 3 (AGPL-3.0); see [LICENSE.md](LICENSE.md). The figures in the wraps
come from the open sources named on each page, under their own terms.
