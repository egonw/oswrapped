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
* **Layout:** panel 1 has two rows of three numbers, so this replaces one of
  them or starts a third row.

2. Archived software: Software Heritage and Codeberg
---------------------------------------------------

* **Panel:** 2, Open data and software.
* **What:** whether the person's code repositories are archived in
  [Software Heritage](https://www.softwareheritage.org/), and how many got new
  commits in the year. Today's panel shows whether software was released; this
  would add whether it is preserved.
* **How:** take the repository addresses (GitHub, GitLab, Codeberg) from the
  websites in the ORCID record, and from Wikidata. Then use the Software
  Heritage API (origin search and visits).
* **Codeberg:** as an open forge, its own public API could also count commits.

3. Open funding: OpenAIRE Graph
-------------------------------

* **Panel:** a new "Open funding" panel, above social media.
* **What:** EU projects and other grants linked to the person's works of the
  year, and which outputs came from each project.
* **How:** the [OpenAIRE Graph](https://graph.openaire.eu/) API, by ORCID or by
  the DOIs of the works.

4. Workflows: WorkflowHub
-------------------------

* **Panel:** 4, Open methods.
* **What:** most WorkflowHub workflows already show up in that panel, because
  they get DataCite DOIs. Asking [WorkflowHub](https://workflowhub.eu/) itself
  by ORCID would also find workflows that were never given a DOI.
* **How:** the WorkflowHub API (people by ORCID, then their workflows),
  without counting twice a workflow that DataCite already found.
