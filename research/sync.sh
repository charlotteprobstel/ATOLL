#!/bin/bash
# Daily sync: fetch newly indexed papers, then rebuild the Research Atlas data
# (src/_data/researchAtlas.json) and the standalone research/dashboard.html.
# Run by launchd (see com.atoll.research-sync.plist); safe to run by hand too.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p logs
echo "=== $(date '+%Y-%m-%d %H:%M:%S') ==="
# Use the local virtualenv if there is one (python3 -m venv .venv && .venv/bin/pip install -r requirements.txt).
if [ -x .venv/bin/python ]; then PY=.venv/bin/python; else PY=python3; fi
# Once a week (Mondays) do a full refresh so citation counts stay current.
if [ "$(date +%u)" = "1" ]; then FLAG="--full"; else FLAG=""; fi
$PY -W ignore scraper/main.py $FLAG
$PY -W ignore scraper/build_dashboard.py
