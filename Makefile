# Open Science Wrapped
#
#   make wraps                       make the missing wraps for every ORCID in ORCID.txt
#   make wrap ORCID=0000-0000-0000-0000   make the wrap of one ORCID
#   add FORCE=1 to replace wraps that already exist, YEAR=2025 for another year
#   make serve / make build          preview / build the Hugo site

YEAR ?= 2026
FORCE ?=
PYTHON ?= python3
FORCE_FLAG = $(if $(filter 1 yes true,$(FORCE)),--force,)

.PHONY: wraps wrap serve build clean-cache

wraps:
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) --file ORCID.txt

wrap:
	@test -n "$(ORCID)" || (echo "Usage: make wrap ORCID=0000-0000-0000-0000 [FORCE=1]"; exit 2)
	$(PYTHON) scripts/wrap.py --year $(YEAR) $(FORCE_FLAG) $(ORCID)

serve:
	hugo server

build:
	hugo --minify

clean-cache:
	rm -rf .cache
