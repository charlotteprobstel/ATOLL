# Research

The literature pipeline behind the site's **Research Atlas** page (`atlas.html`). It searches Europe PMC and OpenAlex for papers applying machine learning and AI to ovarian cancer, tags them, and writes the dataset the dashboard renders.

```
research/
  scraper/
    main.py               fetch, de-duplicate, enrich and tag papers → data/*.csv
    europepmc.py          Europe PMC search client
    openalex.py           OpenAlex search + enrichment client
    http_client.py        shared HTTP session with retries
    tagging.py            keyword taxonomy (task, data type, method, dataset, design), AUC extraction
    countries.py          affiliation → country lookup
    build_dashboard.py    data/papers.csv → src/_data/researchAtlas.json (+ standalone dashboard.html)
    dashboard_template.html  template for the standalone dashboard.html
  data/                   tidy output tables (papers, paper_tags, authors, institutions, run_info)
    raw/                  download cache (git-ignored)
  sync.sh                 daily job: incremental fetch, then rebuild the dashboard data
  com.atoll.research-sync.plist  launchd schedule for sync.sh (07:30 daily)
  requirements.txt
```

## Setup

```bash
cd research
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

## Running

```bash
./sync.sh                                   # what the daily job runs (full refresh on Mondays)
.venv/bin/python scraper/main.py --full     # re-download everything
.venv/bin/python scraper/main.py --retag    # rebuild tables from the cache, no network
.venv/bin/python scraper/build_dashboard.py # rebuild dashboard data from the existing CSVs
```

`build_dashboard.py` writes `src/_data/researchAtlas.json`; commit it to publish the update to the site. It also writes `research/dashboard.html`, a standalone copy you can open in any browser (git-ignored).

## Scheduling

```bash
cp com.atoll.research-sync.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.atoll.research-sync.plist
```

Logs go to `research/logs/sync.log`.
