Ideas
=====

More open infrastructures that could feed Open Science Wrapped. None of them
is built yet. Each one finds a researcher by ORCID, or through something
linked to it, such as their works or their Wikidata item.

1. Open citations: OpenCitations
--------------------------------

* **Panel:** 1, Open access publishing.
* **What:** how many of the citations to a person's works are open citation
  data (CC0) in [OpenCitations](https://opencitations.net/), next to the
  OpenAlex count. It shows how open the person's impact is, and supports the
  Initiative for Open Citations.
* **How:** the OpenCitations API, with the DOIs of the works found in OpenAlex.
  `wrap.py` already asks it for data, software and blog posts
  (`opencitations_citations`), so this can reuse that.
* **Layout:** panel 1 has two rows of three numbers, so this replaces one of
  them or starts a third row.

2. Archived software: Software Heritage
---------------------------------------

* **Panel:** 3, Open software.
* **What:** whether the person's code repositories are archived in
  [Software Heritage](https://www.softwareheritage.org/). The panel already
  lists the repositories on GitHub, GitLab and Codeberg with work in the year,
  and whether they have a CITATION.cff; this would add whether they are
  preserved.
* **How:** the repository addresses that `repositories_section` already
  finds, then the Software Heritage API (origin search and visits).

3. Blog posts in the key numbers and the preview card
-----------------------------------------------------

* **Panel:** 7, Open social media, and the key numbers and the card for
  social media (`keynumbers.html`, `preview.py`).
* **What:** blog posts archived by Rogue Scholar, and the citations to them,
  are shown in panel 7 but not yet in the key numbers or on the preview card,
  which count only posts on the fediverse and Bluesky.
* **How:** use `blogs.posts_total` from the wrap. A blog post is a different
  unit than a toot, so it should be a number of its own, not added to the
  posts.
