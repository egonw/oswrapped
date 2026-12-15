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

The table lists each source, what the wraps take from it, the API that is
asked, and the script in the source code that asks it. All of these APIs are public; OpenCitations asks for a free access token, and GitHub's GraphQL API for a GitHub token.

## Data sources

| Source | What it gives | API | Script |
|---|---|---|---|
| [OpenAlex](https://openalex.org/) (CC0) | Panel 1: works, journal articles, preprints, licences, open access status and citations in the year. Panel 5: protocols (protocols.io). Panel 7: the most cited works, whose DOIs are looked up in Wikipedia. Panels 2 and 3: the datasets and software of any year, and their citations in the year. Also open peer reviews of the type `peer-review`. | REST API, `api.openalex.org/works`, filter `author.orcid` | [openalex.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/openalex.py) |
| [BioHackrXiv index](https://index.biohackrxiv.org/) | Panel 1: BioHackrXiv preprints of the ORCID that OpenAlex misses; their dates come from Crossref. | `index.biohackrxiv.org/api/v1/listAuthors.json` | [biohackrxiv.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/biohackrxiv.py) |
| [Crossref](https://www.crossref.org/) (open metadata) | Panel 1: open peer reviews written with a DOI (F1000, eLife, PeerJ, Copernicus, ...), and works that received open reviews (relation `has-review`). | REST API, `api.crossref.org/works`, filters `type:peer-review,orcid` and `orcid,relation.type:has-review` | [crossref.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/crossref.py) |
| [ORCID](https://orcid.org/) (CC0) | Panel 1: the number of verified peer reviews in the record. Panel 8: the websites and social media links of the record. | Public API v3.0, `pub.orcid.org/v3.0/{orcid}/peer-reviews` and `/person` | [orcid.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/orcid.py) |
| [PREreview](https://prereview.org/) | Panel 1: reviews of preprints, written or received. | Zenodo REST API, community `prereview-reviews` | [prereview.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/prereview.py) |
| [DataCite](https://datacite.org/) (CC0) | Panels 2 and 3: datasets and software, their licences, views and downloads. Panel 4: presentation slide decks and posters from other repositories, such as Figshare. Panel 5: preregistrations, workflows, computational notebooks and data management plans. Panel 6: learning resources (resource type “Educational resource”, “Learning Object” and the like), with the licence also from its URL. Panel 1: peer reviews with a DataCite DOI. | REST API, `api.datacite.org/dois`, query `creators.nameIdentifiers.nameIdentifier` | [datacite.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/datacite.py) |
| [Zenodo](https://zenodo.org/) (CC0 metadata) | Panels 2 and 3: datasets and software releases, with views and downloads of all versions. Panel 4: presentation slide decks and posters. Panels 1 and 5: reviews, workflows and plans deposited there. Panel 6: lessons. | REST API, `zenodo.org/api/records`, query `creators.orcid` | [zenodo.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/zenodo.py) |
| [OpenCitations](https://opencitations.net/) (CC0) | Panels 2 and 3: the citations made in the year to the person's datasets and software of any year, and which of them are self-citations. OpenAlex's count of the year is used when it is higher, as the OpenCitations Index is updated in releases. | REST API, `api.opencitations.net/index/v2/citations/doi:{doi}`, with a free [access token](https://opencitations.net/accesstoken) | [opencitations.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/opencitations.py) |
| [GitHub](https://github.com/), [GitLab](https://gitlab.com/) and [Codeberg](https://codeberg.org/) | Panel 3: the public repositories with commits, pull requests or merge requests in the year, and whether they have a [CITATION.cff](https://citation-file-format.github.io/). The usernames come from Wikidata (P2037, P8827, P12045) and the ORCID record. | GitHub GraphQL API (`contributionsCollection`, needs a token), GitLab REST API (`users/{id}/events`), Codeberg (Forgejo) API (`users/{user}/activities/feeds`) | [forges.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/forges.py) |
| [OERSI](https://oersi.org/) | Panel 6: open educational resources of the year with the ORCID as creator, collected by the Open Educational Resources Search Index from twillo, the TIB AV-Portal, Switch OER, GitHub and other sources, with their licences and kinds. | Elasticsearch search API, `oersi.org/resources/api/search/oer_data/_search`, term `creator.id` | [oersi.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/oersi.py) |
| [DALIA](https://search.dalia.education/) | Panel 6: learning resources on research data management of the year with the ORCID among the authors, with their licences and learning types. | SPARQL, `search.dalia.education/sparql-api`, property `m4i:orcidId` | [dalia.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/dalia.py) |
| [ELIXIR](https://tess.elixir-europe.org/) | Panel 6: training materials and courses of the year with the ORCID as author or contributor, and the older ones updated in the year, from ELIXIR's training registries (TeSS and others, in Bioschemas), with their licences and learning resource types. | SPARQL, `biosoda.unil.ch/elixir-trainer/sparql`, properties `schema:author` and `schema:contributor` | [elixir.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/elixir.py) |
| [Nanopublication network](https://nanopub.net/) | Panel 4: nanopublications signed or created with the ORCID, and their types. | SPARQL, [Nanopub Query](https://query.knowledgepixels.com/) (`query/repo/meta`) | [nanopubs.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/nanopubs.py) |
| [Wikidata](https://www.wikidata.org/) (CC0) | The person's item (by ORCID, property P496). Panel 7: the Wikimedia username (P4174). Panel 8: the Mastodon (P4033), Fediverse (P14793), PeerTube (P12622) and Bluesky (P12361) accounts. | SPARQL, [Wikidata Query Service](https://query.wikidata.org/) | [wikidata.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikidata.py) |
| [XTools](https://xtools.wmcloud.org/) | Panel 7: edits to Wikidata and the Wikipedias in the year. | REST API, `api/user/simple_editcount` | [xtools.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/xtools.py) |
| [GBIF](https://www.gbif.org/) (CC0 and CC BY data) | Panel 7: occurrences of the year with the person's ORCID as recorder (`recordedByID`) or as identifier (`identifiedByID`). | REST API, `api.gbif.org/v1/occurrence/search` | [gbif.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/gbif.py) |
| [Wikidata, Wikipedia](https://www.wikipedia.org/) and [Wikimedia Commons](https://commons.wikimedia.org/) | Panel 7: edits of very active accounts, the Wikipedias a person edits, uploads to Commons and their licences, and Wikipedia pages (da, de, en, fr, pt) that hold the DOI of one of the person's works. | MediaWiki Action API, `w/api.php`: `usercontribs`, `globaluserinfo`, `logevents`, `imageinfo` and `search` | [wikimedia.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/wikimedia.py) |
| Mastodon and other fediverse servers | Panel 8: posts, replies, boosts and favourites in the year, followers, and the top post. | Mastodon API of the person's server, `api/v1/accounts/lookup` and `accounts/{id}/statuses` | [fediverse.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/fediverse.py) |
| [PeerTube](https://joinpeertube.org/) servers | Panel 8: videos in the year and their views. | PeerTube REST API of the server, `api/v1/accounts/{name}/videos` and `video-channels/{name}/videos` | [peertube.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/peertube.py) |
| [Bluesky](https://bsky.app/) | Panel 8: posts, replies, reposts and likes in the year, and followers. | AT Protocol public API, `public.api.bsky.app/xrpc`: `app.bsky.actor.getProfile` and `app.bsky.feed.getAuthorFeed` | [bluesky.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/bluesky.py) |
| [Rogue Scholar](https://rogue-scholar.org/) (CC BY) | Panel 8: blog posts of the year with the ORCID among the authors, per blog, and the citations made in the year to posts of any year (from OpenCitations, or OpenAlex when that has more). These posts are left out of the works of panel 1, also when OpenAlex has them. | InvenioRDM REST API, `api/records?q=metadata.creators.person_or_org.identifiers.identifier:"{orcid}"` | [rogue_scholar.py](https://github.com/egonw/oswrapped/blob/main/scripts/sources/rogue_scholar.py) |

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
