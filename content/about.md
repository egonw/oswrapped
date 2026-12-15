---
title: "About"
description: "Where the figures of Open Science Wrapped come from: the open data sources and the APIs used to ask them."
---

Open Science Wrapped shows one year of open science of one researcher.

## Use of AI (LLMs)

The website is created with the help of *Opus 5.5*, an LLM model by Anthropic. Creation of the profiles
is not done by LLMs. The content is created using deterministic Python scripts and made from open data
infrastructures only.

## How the content is collected

The profile data collection starts with information found with the researcher's
[ORCID](https://orcid.org/). Every page is made once, by the scripts in the
[source code](https://github.com/egonw/oswrapped), and shows the figures as the
sources gave them on the date of the page. A work that is missing from a source
is missing here too.

The data sources are listed below by the panel of the wrap they are used
for, with the API that is asked and the script in the source code that asks
it; a source can serve more than one panel. All of these APIs are public; OpenCitations asks for a free access token,
and GitHub's GraphQL API for a GitHub token.

## Data sources

### The person

| Source | What it gives | API | Script |
|---|---|---|---|
| [ORCID](https://orcid.org/) (CC0) | The name. | Public API v3.0, `pub.orcid.org/v3.0/{orcid}/peer-reviews` and `/person` | [orcid.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/orcid.py) |
| [Wikidata](https://www.wikidata.org/) (CC0) | The person's item, found by ORCID (property P496), and the name when ORCID has none. | SPARQL, [Wikidata Query Service](https://query.wikidata.org/) | [wikidata.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikidata.py) |

### Open access publishing

| Source | What it gives | API | Script |
|---|---|---|---|
| [OpenAlex](https://openalex.org/) (CC0) | Works, journal articles, preprints, licences, open access status and citations in the year; open peer reviews of the type `peer-review`. | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |
| [BioHackrXiv index](https://index.biohackrxiv.org/) | BioHackrXiv preprints of the ORCID that OpenAlex misses. | `index.biohackrxiv.org/api/v1/listAuthors.json` | [biohackrxiv.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/biohackrxiv.py) |
| [Crossref](https://www.crossref.org/) (open metadata) | Open peer reviews written with a DOI (F1000, eLife, PeerJ, Copernicus, ...), works that received open reviews (relation `has-review`), and the dates of BioHackrXiv preprints. | REST API, `api.crossref.org/works`, filters `type:peer-review,orcid` and `orcid,relation.type:has-review` | [crossref.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/crossref.py) |
| [ORCID](https://orcid.org/) (CC0) | The number of verified peer reviews in the record. | Public API v3.0, `pub.orcid.org/v3.0/{orcid}/peer-reviews` and `/person` | [orcid.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/orcid.py) |
| [PREreview](https://prereview.org/) | Reviews of preprints, written or received. | Zenodo REST API, community `prereview-reviews` | [prereview.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/prereview.py) |
| [DataCite](https://datacite.org/) (CC0) | Peer reviews with a DataCite DOI. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Peer reviews deposited there. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [Rogue Scholar](https://rogue-scholar.org/) (CC BY) | Blog posts, which are left out of the works, also when OpenAlex has them (they are shown with open social media). | InvenioRDM REST API, `api/records?q=metadata.creators.person_or_org.identifiers.identifier:"{orcid}"` | [rogue_scholar.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/rogue_scholar.py) |

### Open data

| Source | What it gives | API | Script |
|---|---|---|---|
| [DataCite](https://datacite.org/) (CC0) | Datasets, their licences, views and downloads. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Datasets, with views and downloads of all versions. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [OpenCitations](https://opencitations.net/) (CC0) | The citations made in the year to the person's datasets of any year, and which of them are self-citations. | REST API, `api.opencitations.net/index/v2/citations/doi:{doi}`, with a free [access token](https://opencitations.net/accesstoken) | [opencitations.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/opencitations.py) |
| [OpenAlex](https://openalex.org/) (CC0) | The datasets of any year, and its count of their citations in the year, used when it is higher, as the OpenCitations Index is updated in releases. | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |

### Open software

| Source | What it gives | API | Script |
|---|---|---|---|
| [DataCite](https://datacite.org/) (CC0) | Software, its licences, views and downloads. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Software releases, such as archived GitHub releases, with views and downloads of all versions. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [OpenCitations](https://opencitations.net/) (CC0) | The citations made in the year to the person's software of any year, and which of them are self-citations. | REST API, `api.opencitations.net/index/v2/citations/doi:{doi}`, with a free [access token](https://opencitations.net/accesstoken) | [opencitations.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/opencitations.py) |
| [OpenAlex](https://openalex.org/) (CC0) | The software of any year, and its count of their citations in the year, used when it is higher. | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |
| [GitHub](https://github.com/), [GitLab](https://gitlab.com/) and [Codeberg](https://codeberg.org/) | The public repositories with commits, pull requests or merge requests in the year, and whether they have a [CITATION.cff](https://citation-file-format.github.io/). | GitHub GraphQL API (`contributionsCollection`, needs a token), GitLab REST API (`users/{id}/events`), Codeberg (Forgejo) API (`users/{user}/activities/feeds`) | [forges.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/forges.py) |
| [Wikidata](https://www.wikidata.org/) (CC0) and [ORCID](https://orcid.org/) (CC0) | The usernames on GitHub (P2037), GitLab (P8827) and Codeberg (P12045). | Wikidata: SPARQL, [Wikidata Query Service](https://query.wikidata.org/); ORCID: Public API v3.0, `pub.orcid.org/v3.0/{orcid}/peer-reviews` and `/person` | [wikidata.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikidata.py), [orcid.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/orcid.py) |

### Presentations, posters and nanopublications

| Source | What it gives | API | Script |
|---|---|---|---|
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Presentation slide decks and posters. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [DataCite](https://datacite.org/) (CC0) | Presentation slide decks and posters from other repositories, such as Figshare. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Nanopublication network](https://nanopub.net/) | Nanopublications signed or created with the ORCID, and their types. | SPARQL, [Nanopub Query](https://query.knowledgepixels.com/) (`query/repo/meta`) | [nanopubs.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/nanopubs.py) |

### Open methods

| Source | What it gives | API | Script |
|---|---|---|---|
| [OpenAlex](https://openalex.org/) (CC0) | Protocols (protocols.io). | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |
| [DataCite](https://datacite.org/) (CC0) | Preregistrations and study registrations (such as OSF Registries), workflows (such as WorkflowHub), computational notebooks and data management plans. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Workflows and data management plans deposited there. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |

### Open education

| Source | What it gives | API | Script |
|---|---|---|---|
| [DataCite](https://datacite.org/) (CC0) | Learning resources (resource type “Educational resource”, “Learning Object” and the like, from Figshare and many university repositories), with the licence also from its URL. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Lessons. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [OERSI](https://oersi.org/) | Open educational resources of the year with the ORCID as creator, collected by the Open Educational Resources Search Index from twillo, the TIB AV-Portal, Switch OER, GitHub and other sources, with their licences and kinds. | Elasticsearch search API, `oersi.org/resources/api/search/oer_data/_search`, term `creator.id` | [oersi.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/oersi.py) |
| [DALIA](https://search.dalia.education/) | Learning resources on research data management of the year with the ORCID among the authors, with their licences and learning types. | SPARQL, `search.dalia.education/sparql-api`, property `m4i:orcidId` | [dalia.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/dalia.py) |
| [ELIXIR](https://tess.elixir-europe.org/) | Training materials and courses of the year with the ORCID as author or contributor, and the older ones updated in the year, from ELIXIR's training registries (TeSS and others, in Bioschemas), with their licences and learning resource types. | SPARQL, `biosoda.unil.ch/elixir-trainer/sparql`, properties `schema:author` and `schema:contributor` | [elixir.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/elixir.py) |

### Open knowledge

| Source | What it gives | API | Script |
|---|---|---|---|
| [Wikidata](https://www.wikidata.org/) (CC0) | The Wikimedia username (P4174). | SPARQL, [Wikidata Query Service](https://query.wikidata.org/) | [wikidata.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikidata.py) |
| [XTools](https://xtools.wmcloud.org/) | Edits to Wikidata and the Wikipedias in the year. | REST API, `api/user/simple_editcount` | [xtools.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/xtools.py) |
| [Wikidata, Wikipedia](https://www.wikipedia.org/) and [Wikimedia Commons](https://commons.wikimedia.org/) | Edits of very active accounts, the Wikipedias a person edits, uploads to Commons and their licences, and Wikipedia pages (da, de, en, fr, pt) that hold the DOI of one of the person's works. | MediaWiki Action API, `w/api.php`: `usercontribs`, `globaluserinfo`, `logevents`, `imageinfo` and `search` | [wikimedia.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikimedia.py) |
| [OpenAlex](https://openalex.org/) (CC0) | The most cited works, whose DOIs are looked up in Wikipedia. | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |
| [GBIF](https://www.gbif.org/) (CC0 and CC BY data) | Occurrences of the year with the person's ORCID as recorder (`recordedByID`) or as identifier (`identifiedByID`). | REST API, `api.gbif.org/v1/occurrence/search` | [gbif.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/gbif.py) |

### Open social media

| Source | What it gives | API | Script |
|---|---|---|---|
| [Wikidata](https://www.wikidata.org/) (CC0) | The Mastodon (P4033), Fediverse (P14793), PeerTube (P12622) and Bluesky (P12361) accounts. | SPARQL, [Wikidata Query Service](https://query.wikidata.org/) | [wikidata.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikidata.py) |
| [ORCID](https://orcid.org/) (CC0) | The websites and social media links of the record. | Public API v3.0, `pub.orcid.org/v3.0/{orcid}/peer-reviews` and `/person` | [orcid.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/orcid.py) |
| Mastodon and other fediverse servers | Posts, replies, boosts and favourites in the year, followers, and the top post. | Mastodon API of the person's server, `api/v1/accounts/lookup` and `accounts/{id}/statuses` | [fediverse.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/fediverse.py) |
| [PeerTube](https://joinpeertube.org/) servers | Videos in the year and their views. | PeerTube REST API of the server, `api/v1/accounts/{name}/videos` and `video-channels/{name}/videos` | [peertube.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/peertube.py) |
| [Bluesky](https://bsky.app/) | Posts, replies, reposts and likes in the year, and followers. | AT Protocol public API, `public.api.bsky.app/xrpc`: `app.bsky.actor.getProfile` and `app.bsky.feed.getAuthorFeed` | [bluesky.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/bluesky.py) |
| [Rogue Scholar](https://rogue-scholar.org/) (CC BY) | Blog posts of the year with the ORCID among the authors, per blog, and the citations made in the year to posts of any year. | InvenioRDM REST API, `api/records?q=metadata.creators.person_or_org.identifiers.identifier:"{orcid}"` | [rogue_scholar.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/rogue_scholar.py) |
| [OpenCitations](https://opencitations.net/) (CC0) and [OpenAlex](https://openalex.org/) (CC0) | The citations to the blog posts (OpenAlex when it has more). | OpenCitations: REST API, `api.opencitations.net/index/v2/citations/doi:{doi}`, with a free [access token](https://opencitations.net/accesstoken); OpenAlex: REST API, `api.openalex.org/works`, filter `author.orcid` | [opencitations.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/opencitations.py), [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |

Social media accounts added by hand, in the file `accounts.txt` or with a wrap
request, are asked through the same APIs. Accounts bridged with Bridgy Fed are
left out, because they only mirror another account.

When OpenAlex gives a work to the wrong person, it can be left out of that
person's wrap by hand, in the file `exclude.txt`.

## The sky

The sunspots on the day sky are those in the latest image of the sun by
NASA's [Solar Dynamics Observatory](https://sdo.gsfc.nasa.gov/) (HMI
Intensitygram), courtesy of NASA/SDO and the AIA, EVE, and HMI science teams.
The image is fetched once a day, and the spots in it are found by a script.

## Your own wrap

Anyone with an ORCID can ask for a wrap: see the [home page](../).
The code is free software under the GNU Affero General Public License, version
3 (AGPL-3.0).
