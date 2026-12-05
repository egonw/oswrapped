# Open Science Wrapped
#
#   make wraps                       make the missing wraps for every ORCID in ORCID.txt
#   make wrap ORCID=0000-0000-0000-0000   make the wrap of one ORCID
#   add FORCE=1 to replace wraps that already exist, YEAR=2025 for another year
#   make previews                    make the missing preview cards for social media
#   make serve / make build          preview / build the Hugo site

YEAR ?= 2026
FORCE ?=
PYTHON ?= python3
FORCE_FLAG = $(if $(filter 1 yes true,$(FORCE)),--force,)

.PHONY: wraps wrap previews serve build clean-cache

wraps:
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) --file ORCID.txt
	$(PYTHON) scripts/preview.py $(FORCE_FLAG)

wrap:
	@test -n "$(ORCID)" || (echo "Usage: make wrap ORCID=0000-0000-0000-0000 [FORCE=1]"; exit 2)
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) $(ORCID)
	$(PYTHON) scripts/preview.py $(FORCE_FLAG) $(ORCID)

# Preview cards (Open Graph images) that are missing; needs rsvg-convert (librsvg2-bin)
previews:
	$(PYTHON) scripts/preview.py $(FORCE_FLAG)

serve:
	hugo server

build:
	hugo --minify

clean-cache:
	rm -rf .cache
