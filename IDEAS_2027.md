Ideas for 2027
==============

Ideas for the 2027 edition of Open Science Wrapped. None of them is built yet.

1. An open science animal
-------------------------

* **Panel:** the top section of the page, below the summary sentence; maybe
  also the preview card (`preview.py`).
* **What:** an animal that matches the person's open science profile, chosen
  from the figures the wrap already has, with one sentence that says why. It
  needs no new sources, gives the same animal every time the same figures are
  built, and shows the numbers that chose it.

### Traits

Each trait takes one figure from the wrap, on a log scale so that one very
large number (such as a thousand toots) does not always win. Each figure is
compared with a fixed reference value, not with the other wraps, because
there are too few wraps for that.

| Trait | Figure in the wrap | Animal | Why |
|---|---|---|---|
| Data sharer | `data` records and their downloads | Honeybee | brings things back and shares them with the hive |
| Builder | repositories, software releases | Beaver | builds infrastructure others use |
| Reviewer | open reviews written | Owl | careful judging |
| Early sharer | preprints | Robin | the early bird |
| Methods | protocols, workflows, data management plans | Weaver bird | careful, reproducible building |
| Wiki contributor | Wikidata and Wikipedia edits, Commons uploads | Ant | many small contributions build the colony |
| Micro-publisher | nanopublications | Hummingbird | many tiny, precise visits |
| Field observer | GBIF records | Heron | patient observer |
| Social | fediverse and Bluesky posts | Starling | a murmuration, many voices together |
| Blogger | blog posts on Rogue Scholar | Raven | the storyteller |
| Presenter | slide decks and posters | Peacock | shows the work |
| Open access author | CC-BY journal articles | Sea turtle | travels far, belongs to everyone |

### Choosing the animal

* The trait with the highest score chooses the animal.
* When the three highest scores are within about 15% of each other, the
  animal is the octopus: an all-rounder with many arms.
* When there is too little to go on, no animal is shown (no sloths).
* A trait whose source is listed under `missing` takes no part, so a failed
  source does not change the animal.
* The sentence names the winning figure and the runner-up, for example: "The
  raven: 33 blog posts on Rogue Scholar, more than anything else in 2026, with
  the starling (1,199 posts) a close second."

### How

* A function `animal_section(wrap)` in `wrap.py`, without web requests. It
  runs every time a wrap is written, also after each `--only` part, so the
  animal always matches the figures on the page.
* The traits, animals and reference values in a small data file, so that they
  are easy to tune.
* A picture from [PhyloPic](https://www.phylopic.org/), many of which are
  CC0; check the licence of each image and give credit where it is needed.
  [OpenMoji](https://openmoji.org/) (CC BY-SA) is the fallback.
* Links to the Wikidata item and the GBIF page of the animal.
* A short section in `content/about.md` that explains the rules.
* Try it on all wraps; if they all get the same animal, tune the reference
  values.

### Still to decide

* **Name:** "open science animal" or "favourite animal" (not "spirit animal",
  which many people find culturally insensitive).
* **Tone:** playful one-liners, or a plain factual explanation.
* **Animals:** keep the twelve traits and the octopus, or swap some.
* **Preview card:** the animal on it too, or only on the page.
