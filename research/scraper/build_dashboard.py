#!/usr/bin/env python3
"""Build the Research Atlas data from research/data/papers.csv.

  python build_dashboard.py                    # writes src/_data/researchAtlas.json (the site page)
                                               # and research/dashboard.html (standalone copy)
  python build_dashboard.py --fragment PATH    # also writes a body-only copy for publishing
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

from tagging import FALLBACK, TAXONOMY

HERE = Path(__file__).resolve().parent          # research/scraper
ROOT = HERE.parent                              # research
REPO = ROOT.parent
TEMPLATE = HERE / "dashboard_template.html"
SITE_DATA = REPO / "src" / "_data" / "researchAtlas.json"
TYPE_CODE = {"Original research": 0, "Original research (preprint)": 1,
             "Conference paper / abstract": 2, "Review": 3,
             "Systematic review / meta-analysis": 4}  # anything else -> 5 (other)


def split(v):
    return [x for x in (v or "").split("; ") if x]


def num(v, cast=float):
    try:
        return cast(float(v)) if v not in ("", None) else None
    except ValueError:
        return None


def build_data():
    rows = list(csv.DictReader((ROOT / "data" / "papers.csv").open(encoding="utf-8")))
    info = json.loads((ROOT / "data" / "run_info.json").read_text())

    dims = {"task": list(TAXONOMY["task"]), "modality": list(TAXONOMY["modality"]),
            "method": list(TAXONOMY["method"]) + [FALLBACK["method"][0]],
            "dataset": list(TAXONOMY["dataset"]), "design": list(TAXONOMY["study_design"])}
    dims["country"] = [c for c, _ in Counter(c for r in rows for c in split(r["countries"])).most_common()]
    dims["journal"] = [j for j, _ in Counter(r["journal"] for r in rows if r["journal"]).most_common()]
    index = {d: {v: i for i, v in enumerate(vals)} for d, vals in dims.items()}

    def ids(dim, value):
        return [index[dim][v] for v in split(value) if v in index[dim]]

    papers = []
    for r in rows:
        cites = num(r["citations_openalex"], int)
        if cites is None:
            cites = num(r["citations_europepmc"], int)
        fwci = num(r["fwci"])
        papers.append([
            r["title"], num(r["year"], int), TYPE_CODE.get(r["paper_type"], 5),
            index["journal"].get(r["journal"], -1),
            f"https://doi.org/{r['doi']}" if r["doi"] else r["link"],
            ids("country", r["countries"]), ids("task", r["task"]), ids("modality", r["modality"]),
            ids("method", r["method"]), ids("dataset", r["dataset"]), ids("design", r["study_design"]),
            num(r["auc_max"]), cites, round(fwci, 2) if fwci is not None else None,
            1 if r["is_retracted"] == "True" else 0,
            1 if r["ovarian_focus"] == "True" else 0,
            1 if r["found_via"] == "OpenAlex" else 0,
        ])
    papers = [p for p in papers if p[1]]
    return {"updated": info["generated"][:10], "query": info["query"],
            "openalex_query": info.get("openalex_query", ""), "dict": dims, "papers": papers}


def render(data):
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = TEMPLATE.read_text(encoding="utf-8")
    return (html.replace("__ATLAS_DATA__", payload).replace("__UPDATED__", data["updated"]),
            len(data["papers"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fragment", help="also write a body-only copy (no <html>/<head>) here")
    args = ap.parse_args()
    data = build_data()
    fragment, n = render(data)
    standalone = ('<!doctype html>\n<html lang="en">\n<meta charset="utf-8">\n'
                  '<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">\n'
                  + fragment + "\n</html>\n")
    (ROOT / "dashboard.html").write_text(standalone, encoding="utf-8")
    if args.fragment:
        Path(args.fragment).write_text(fragment, encoding="utf-8")
    if SITE_DATA.parent.is_dir():
        SITE_DATA.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"site data written to {SITE_DATA.relative_to(REPO)}")
    print(f"dashboard.html built with {n} papers")


if __name__ == "__main__":
    main()
