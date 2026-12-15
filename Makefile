# Open Science Wrapped
#
#   make wraps                       make the missing wraps for every ORCID in ORCID.txt
#   make wrap ORCID=0000-0000-0000-0000   make the wrap of one ORCID
#   add FORCE=1 to replace wraps that already exist, YEAR=2025 for another year
#   make wrap ORCID=... ONLY=nanopubs  collect only that part of the wrap (again)
#   make wraps ONLY=gbif               the same for every wrap that exists
#   add FRESH=1 to ask the web services again instead of using answers cached
#   before the run (e.g. after someone added their GitHub account to Wikidata)
#
# A wrap is collected source by source (SOURCES): when one fails, the others
# are kept, and the failed ones are listed under "missing" in the wrap's JSON.
# A wrap that exists is kept as it is, also when it lacks parts: FORCE=1
# collects every source again, ONLY=<code> just the ones given.
#   make previews                    make the missing preview cards for social media
#   make sunspots                    update the sunspots of the day sky from NASA's SDO
#   make serve / make build          preview / build the Hugo site
#   make install                     put the Python packages in .venv (see the README)

YEAR ?= 2026
FORCE ?=
ONLY ?=
FRESH ?=
# The Python of .venv (made by "make install") when there is one, else python3
VENV = .venv
PYTHON ?= $(if $(wildcard $(VENV)/bin/python3),$(VENV)/bin/python3,python3)
FORCE_FLAG = $(if $(filter 1 yes true,$(FORCE)),--force,)
# FRESH: cached answers from before the start of the run are not used. The
# start is fixed once (and passed on by "make wraps"), so that the separate
# runs of wrap.py share the answers they fetch.
FRESH_SINCE := $(if $(filter 1 yes true,$(FRESH)),$(shell date +%s),)
FRESH_FLAG = $(if $(FRESH_SINCE),--fresh-since $(FRESH_SINCE),)
# The parts of a wrap, by source, in the order they are collected (see the README)
SOURCES = person openalex biohackrxiv orcid reviews datacite-zenodo oer elixir opencitations repositories nanopubs wikimedia gbif social rogue-scholar
comma := ,
DATA = data/wraps/$(YEAR)/$(ORCID).json

.PHONY: install wraps wrap previews sunspots scene serve build clean-cache

# A virtual environment with the packages in requirements.txt. With
# --system-site-packages, the Debian packages (python3-requests, ...) that are
# installed already are used, and pip only adds what is missing.
install:
	python3 -c 'import sys; sys.exit(sys.version_info < (3, 11) and "Python 3.11 or newer is needed")'
	python3 -m venv --system-site-packages $(VENV)
	$(VENV)/bin/pip install -r requirements.txt
	@command -v rsvg-convert >/dev/null || echo "Note: rsvg-convert is missing (Debian package librsvg2-bin), needed for the preview cards"
	@command -v hugo >/dev/null || echo "Note: hugo is missing (Debian package hugo, or a release from gohugoio/hugo), needed for make serve/build"

wraps:
	@failed=; \
	for o in $$(sed -e 's/#.*//' -e 's|https://orcid.org/||' ORCID.txt); do \
	  if [ -n "$(ONLY)" ] && [ ! -e data/wraps/$(YEAR)/$$o.json ]; then \
	    echo "[$$o] no wrap for $(YEAR) yet, skipped (ONLY= updates wraps that exist)"; continue; \
	  fi; \
	  $(MAKE) --no-print-directory wrap ORCID=$$o FRESH_SINCE=$(FRESH_SINCE) || failed="$$failed $$o"; \
	done; \
	$(PYTHON) scripts/preview.py; \
	if [ -n "$$failed" ]; then echo "Not complete:$$failed"; exit 1; fi

# Each source is a separate step: a failing one does not stop the others.
wrap:
	@test -n "$(ORCID)" || (echo "Usage: make wrap ORCID=0000-0000-0000-0000 [FORCE=1] [ONLY=nanopubs] [FRESH=1]"; exit 2)
	@echo "$(ORCID)" | grep -Eq '^[0-9]{4}-[0-9]{4}-[0-9]{4}-[0-9]{3}[0-9X]$$' || (echo "[$(ORCID)] not a valid ORCID"; exit 2)
	@if [ -n "$(ONLY)" ]; then \
	  parts="$(subst $(comma), ,$(ONLY))"; \
	elif [ -e $(DATA) ] && [ -z "$(FORCE_FLAG)" ]; then \
	  missing=$$($(PYTHON) -c 'import json, sys; print(",".join(json.load(open(sys.argv[1])).get("missing") or []))' $(DATA)); \
	  echo "[$(ORCID)] wrap for $(YEAR) exists, kept (use FORCE=1 to replace)"; \
	  if [ -n "$$missing" ]; then \
	    echo "[$(ORCID)] it lacks: $$missing (collect with ONLY=$$missing, or FORCE=1)"; \
	  fi; \
	  $(PYTHON) scripts/preview.py $(ORCID); exit 0; \
	else \
	  parts="$(SOURCES)"; \
	fi; \
	failed=; \
	for p in $$parts; do \
	  $(PYTHON) scripts/wrap.py --year $(YEAR) --only $$p $(FRESH_FLAG) $(ORCID) || failed="$$failed $$p"; \
	done; \
	$(PYTHON) scripts/preview.py --force $(ORCID); \
	if [ -n "$$failed" ]; then \
	  echo "[$(ORCID)] failed:$$failed. The rest is kept; collect them later with: make wrap ORCID=$(ORCID) ONLY=$$(echo $$failed | tr ' ' ',')"; \
	  exit 1; \
	fi

# Preview cards (Open Graph images) that are missing; needs rsvg-convert (librsvg2-bin)
previews:
	$(PYTHON) scripts/preview.py $(FORCE_FLAG)

# Today's sunspots from NASA's SDO, for the day sky (the GitHub Action does this daily)
sunspots:
	$(PYTHON) scripts/sunspots.py

# Rewrite layouts/partials/scene.html after changing scripts/scene.py
scene:
	$(PYTHON) scripts/scene.py

serve:
	hugo server

build:
	hugo --minify

clean-cache:
	rm -rf .cache
