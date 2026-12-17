# DS5110 Final Project, Track 4: Reviews
#
# Data targets:
#   make data       download both Boston snapshots into data/raw/ and verify SHA-256
#   make fetch      download only (primary URL first, then the GitHub release asset fallback)
#   make verify     check every file in data/raw/ against MANIFEST.sha256
#   make manifest   (re)write MANIFEST.sha256 from the files currently in data/raw/
#   make counts     print actual row counts for the downloaded files
#   make audit      verify snapshots, rebuild SQLite and audit data
#   make results    compute metrics and figures into results/ and reports/figures/
#   make report     render reports/final_report.md and build reports/final_report.pdf
#   make website    draw the website figure from reports/eda_summary.json
#   make all        data, audit, tests, EDA, results and report from scratch
#
# Snapshots (Inside Airbnb, Boston):
#   build = 2026-06-15  (develop the analysis)
#   test  = 2026-09-19  (check whether the finding still holds)
# Files are downloaded from the Inside Airbnb portal: <BASE_URL>/data/<file> for the CSV files
# and <BASE_URL>/visualisations/neighbourhoods.geojson. The base URLs can be overridden on the
# command line or in data/sources.mk.
#
# Fallback: if a portal download fails (or no base URL is set), the file is fetched from the
# GitHub release $(RELEASE_TAG) of $(RELEASE_REPO), where each asset is named
# <snapshot>-<file>, e.g. build-listings.csv.gz or test-reviews.csv.gz.

SHELL := /bin/bash
.SHELLFLAGS := -euo pipefail -c

PYTHON   ?= python3
RAW_DIR  := data/raw
MANIFEST := MANIFEST.sha256
SNAPSHOTS := build test
FILES    := listings.csv.gz reviews.csv.gz calendar.csv.gz neighbourhoods.geojson

PORTAL_URL     ?= https://data.insideairbnb.com/united-states/ma/boston
BUILD_DATE     ?= 2026-06-15
TEST_DATE      ?= 2026-09-19
BUILD_BASE_URL ?= $(PORTAL_URL)/$(BUILD_DATE)
TEST_BASE_URL  ?= $(PORTAL_URL)/$(TEST_DATE)
RELEASE_REPO   ?= rohannes220/Airbnb_Project
RELEASE_TAG    ?= v0.1-proposal
RELEASE_BASE_URL ?= https://github.com/$(RELEASE_REPO)/releases/download/$(RELEASE_TAG)

-include data/sources.mk

# sha256sum on Linux, shasum on macOS.
SHA256 := $(shell command -v sha256sum >/dev/null 2>&1 && echo sha256sum || echo "shasum -a 256")
CURL   := curl --fail --location --silent --show-error --retry 3 --connect-timeout 20

.PHONY: help check-python install data fetch verify manifest counts audit test eda results report website all clean-data

help:
	@sed -n '3,13p' Makefile | sed 's/^# //'

check-python:
	@$(PYTHON) -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 13) else "ERROR: Python 3.13.x is required; found " + sys.version.split()[0])'

install: check-python
	$(PYTHON) -m pip install -r requirements.txt

data: fetch verify
	@echo "data: all snapshot files downloaded and verified."

fetch:
	@failed=0; \
	for snap in $(SNAPSHOTS); do \
	  case "$$snap" in build) base="$(BUILD_BASE_URL)";; test) base="$(TEST_BASE_URL)";; esac; \
	  mkdir -p "$(RAW_DIR)/$$snap"; \
	  for f in $(FILES); do \
	    dest="$(RAW_DIR)/$$snap/$$f"; \
	    if [ -s "$$dest" ] && grep -F "  $$dest" "$(MANIFEST)" | $(SHA256) -c - >/dev/null 2>&1; then echo "skip   $$dest (checksum verified)"; continue; fi; \
	    ok=0; sub=data; [ "$$f" = neighbourhoods.geojson ] && sub=visualisations; \
	    if [ -n "$$base" ]; then \
	      echo "fetch  $$dest <- $$base/$$sub/$$f"; \
	      if $(CURL) -o "$$dest.part" "$$base/$$sub/$$f"; then ok=1; else echo "       portal download failed"; fi; \
	    else \
	      echo "fetch  $$dest: no primary URL set for the '$$snap' snapshot"; \
	    fi; \
	    if [ $$ok -eq 0 ]; then \
	      echo "       fallback <- $(RELEASE_BASE_URL)/$$snap-$$f"; \
	      if $(CURL) -o "$$dest.part" "$(RELEASE_BASE_URL)/$$snap-$$f"; then ok=1; else echo "       fallback download failed"; fi; \
	    fi; \
	    if [ $$ok -eq 1 ]; then mv "$$dest.part" "$$dest"; else rm -f "$$dest.part"; failed=1; fi; \
	  done; \
	done; \
	if [ $$failed -ne 0 ]; then \
	  echo "ERROR: some files could not be downloaded from the portal or from release $(RELEASE_TAG)." >&2; \
	  exit 1; \
	fi

verify:
	@entries=$$(grep -cv -e '^#' -e '^[[:space:]]*$$' $(MANIFEST) || true); \
	if [ "$$entries" -eq 0 ]; then \
	  echo "ERROR: $(MANIFEST) has no checksum entries yet. Place the frozen files in $(RAW_DIR)/, run" >&2; \
	  echo "       'make manifest', review the result and commit it." >&2; \
	  exit 1; \
	fi; \
	for snap in $(SNAPSHOTS); do for f in $(FILES); do \
	  if ! grep -q "  $(RAW_DIR)/$$snap/$$f$$" $(MANIFEST); then \
	    echo "ERROR: $(MANIFEST) has no entry for $(RAW_DIR)/$$snap/$$f" >&2; exit 1; \
	  fi; \
	done; done; \
	grep -v -e '^#' -e '^[[:space:]]*$$' $(MANIFEST) | $(SHA256) -c -

manifest:
	@for snap in $(SNAPSHOTS); do for f in $(FILES); do \
	  if [ ! -s "$(RAW_DIR)/$$snap/$$f" ]; then echo "ERROR: missing $(RAW_DIR)/$$snap/$$f" >&2; exit 1; fi; \
	done; done; \
	{ \
	  echo "# SHA-256 checksums of the frozen Inside Airbnb snapshots in $(RAW_DIR)/."; \
	  echo "# Generated by 'make manifest' from the downloaded files. Verify with 'make verify'."; \
	  for snap in $(SNAPSHOTS); do for f in $(FILES); do $(SHA256) "$(RAW_DIR)/$$snap/$$f"; done; done; \
	} > $(MANIFEST); \
	cat $(MANIFEST)

counts:
	@$(PYTHON) -c 'import sys, json, pandas as pd; [print(p + ": " + format(len(json.load(open(p))["features"]) if p.endswith(".geojson") else len(pd.read_csv(p, low_memory=False)), ",") + " rows") for p in sys.argv[1:]]' \
	  $(foreach s,$(SNAPSHOTS),$(foreach f,$(FILES),$(RAW_DIR)/$(s)/$(f)))

audit: verify
	$(PYTHON) -m src.load
	$(PYTHON) -m src.validate
	$(PYTHON) -m src.quality

test:
	$(PYTHON) -m pytest -q

eda: verify
	LOW_RATING=4.5 $(PYTHON) -m src.eda > /dev/null

results: verify
	LOW_RATING=4.5 OPENBLAS_NUM_THREADS=1 $(PYTHON) -m src.results

report: results/metrics.json reports/eda_summary.json reports/final_report.template.md
	$(PYTHON) -m src.report

results/metrics.json: src/results.py src/baseline.py src/config.py
	$(MAKE) results

all: data audit test eda results report

clean-data:
	rm -rf $(addprefix $(RAW_DIR)/,$(SNAPSHOTS)) $(RAW_DIR)/*/*.part

website: reports/eda_summary.json
	$(PYTHON) -m src.website
