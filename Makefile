# Open Science Wrapped
#
#   make wraps                       make the missing wraps for every ORCID in ORCID.txt
#   make wrap ORCID=0000-0000-0000-0000   make the wrap of one ORCID
#   add FORCE=1 to replace wraps that already exist, YEAR=2025 for another year
#   make wrap ORCID=... ONLY=nanopubs  collect only that part of an existing wrap again
#   make previews                    make the missing preview cards for social media
#   make sunspots                    update the sunspots of the day sky from NASA's SDO
#   make serve / make build          preview / build the Hugo site

YEAR ?= 2026
FORCE ?=
ONLY ?=
PYTHON ?= python3
FORCE_FLAG = $(if $(filter 1 yes true,$(FORCE)),--force,)

.PHONY: wraps wrap previews sunspots scene serve build clean-cache

wraps:
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) --file ORCID.txt
	$(PYTHON) scripts/preview.py $(FORCE_FLAG)

wrap:
	@test -n "$(ORCID)" || (echo "Usage: make wrap ORCID=0000-0000-0000-0000 [FORCE=1] [ONLY=nanopubs]"; exit 2)
ifneq ($(ONLY),)
	$(PYTHON) scripts/wrap.py --year $(YEAR) --only $(ONLY) $(ORCID)
	$(PYTHON) scripts/preview.py --force $(ORCID)
else
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) $(ORCID)
	$(PYTHON) scripts/preview.py $(FORCE_FLAG) $(ORCID)
endif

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
