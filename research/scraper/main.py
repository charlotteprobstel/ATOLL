#!/usr/bin/env python3
"""Collect and structure the literature on AI / ML for ovarian cancer.

Pipeline
  1. Europe PMC search (title + abstract only), all pages via cursorMark.
  1b. OpenAlex search for papers Europe PMC doesn't index (engineering venues,
      conference abstracts, arXiv, non-PubMed journals), relevance-checked.
  2. Raw JSON cached in data/raw/ so tables can be rebuilt without re-downloading.
  3. De-duplication (DOI / PMID / title; journal version preferred over preprint).
  4. OpenAlex enrichment by DOI (institutions + country codes, FWCI, topics).
  5. Rule-based tags (task, modality, method, dataset, study design), AUC and
     sample-size extraction, paper-type classification.
  6. Dashboard-ready tidy tables in data/.

Usage
  python main.py               # incremental: only papers indexed since the last run
  python main.py --full        # re-download everything (also refreshes citation counts)
  python main.py --retag       # rebuild tables from the cache only (no network)
  python main.py --no-openalex # skip OpenAlex enrichment

Outputs (data/)
  papers.csv        one row per paper, multi-valued fields joined with "; "
  paper_tags.csv    long format: paper_id, dimension, value  (task, modality, method,
                    dataset, study_design, country, funder, keyword, mesh)
  authors.csv       one row per author per paper, with affiliation and country
  institutions.csv  one row per (paper, institution) from OpenAlex
  run_info.json     query, counts and timestamp of the last run
"""
import argparse
import csv
import datetime as dt
import hashlib
import json
from collections import Counter
from pathlib import Path

import europepmc
import openalex
from countries import CODE_TO_NAME, country_of
from tagging import TAXONOMY, auc_values, is_retracted, paper_type, sample_size, tag_text

DATA = Path(__file__).resolve().parent.parent / "data"  # research/data
RAW = DATA / "raw"
EPMC_CACHE = RAW / "europepmc.jsonl"
OA_CACHE = RAW / "openalex.jsonl"
OA_SEARCH_CACHE = RAW / "openalex_search.jsonl"
STATE = RAW / "state.json"
OVERLAP_DAYS = 7  # re-check a week back on incremental runs to absorb indexing lag
OA_LOOKBACK_DAYS = 120  # OpenAlex incremental runs re-search recent publication dates


# --- cache helpers ---------------------------------------------------------------------

def load_jsonl(path, key):
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return {key(r): r for r in map(json.loads, f) if r}


def save_jsonl(path, records):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    tmp.replace(path)


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


# --- field helpers ---------------------------------------------------------------------

def nested_list(p, outer, inner):
    items = (p.get(outer) or {}).get(inner, [])
    return items if isinstance(items, list) else [items]


def joined(values):
    return "; ".join(dict.fromkeys(v for v in values if v))  # de-dup, keep order


def funders(p):
    return [g.get("agency", "").strip() for g in nested_list(p, "grantsList", "grant")]


def authors(p):
    out = []
    for i, a in enumerate(nested_list(p, "authorList", "author"), start=1):
        affs = [x.get("affiliation", "") for x in
                nested_list(a, "authorAffiliationDetailsList", "authorAffiliation")]
        aid = a.get("authorId") or {}
        out.append({"position": i, "name": a.get("fullName") or a.get("collectiveName"),
                    "orcid": aid.get("value") if aid.get("type") == "ORCID" else None,
                    "affiliation": " | ".join(affs),
                    "countries": sorted({c for c in map(country_of, affs) if c})})
    return out


def journal(p):
    j = p.get("journalInfo") or {}
    jj = j.get("journal") or {}
    title = jj.get("title") or p.get("journalTitle")
    if not title and p.get("source") == "PPR":
        title = (p.get("bookOrReportDetails") or {}).get("publisher") or "Preprint server"
    return title, jj.get("isoabbreviation"), jj.get("issn") or jj.get("essn")


# --- build tables ----------------------------------------------------------------------

def build(records, oa_cache):
    papers, tags, author_rows, inst_rows = [], [], [], []
    for p in records:
        pid = europepmc.record_key(p)
        kw = [k for k in nested_list(p, "keywordList", "keyword") if isinstance(k, str)]
        mesh = [m.get("descriptorName") or "" for m in nested_list(p, "meshHeadingList", "meshHeading")]
        ptypes = joined(nested_list(p, "pubTypeList", "pubType"))
        abstract = p.get("abstractText") or ""
        text = " ".join([p.get("title") or "", abstract, " ".join(kw), " ".join(mesh)])
        t = tag_text(text)
        aucs = auc_values(abstract)
        auth = authors(p)
        oa = openalex.summarise(p.get("_openalex") or oa_cache.get(openalex.norm_doi(p.get("doi"))))

        # Countries: OpenAlex institution codes when available, else parsed affiliations.
        epmc_countries = sorted({c for a in auth for c in a["countries"]})
        oa_countries = sorted({CODE_TO_NAME.get(c, c) for c in oa.get("country_codes", [])})
        countries = oa_countries or epmc_countries
        first_country = (CODE_TO_NAME.get(oa.get("first_author_country_code"),
                                          oa.get("first_author_country_code"))
                         or (auth[0]["countries"][0] if auth and auth[0]["countries"] else None))

        first_pub = p.get("firstPublicationDate") or ""
        jtitle, jabbrev, issn = journal(p)
        row = {
            "paper_id": pid,
            "title": p.get("title"),
            "year": int(first_pub[:4]) if first_pub[:4].isdigit() else p.get("pubYear"),
            "first_published": first_pub,
            "issue_year": p.get("pubYear"),
            "journal": jtitle, "journal_abbrev": jabbrev, "issn": issn,
            "doi": p.get("doi"), "pmid": p.get("pmid"), "pmcid": p.get("pmcid"),
            "link": p.get("_url") or f"https://europepmc.org/article/{p.get('source')}/{p.get('id')}",
            "found_via": "OpenAlex" if p.get("source") == "OA" else "Europe PMC",
            "ovarian_focus": openalex.ovarian_focus(p.get("title"), abstract),
            "paper_type": paper_type(ptypes, p.get("title")),
            "is_preprint": p.get("source") == "PPR" or bool(p.get("_is_preprint")),
            "is_open_access": p.get("isOpenAccess") == "Y",
            "license": p.get("license"),
            "language": p.get("language"),
            "n_authors": len(auth),
            "first_author": auth[0]["name"] if auth else None,
            "last_author": auth[-1]["name"] if auth else None,
            "authors": p.get("authorString"),
            "first_author_country": first_country,
            "countries": joined(countries),
            "n_countries": len(countries),
            "international_collab": len(countries) > 1,
            **{dim: joined(t[dim]) for dim in TAXONOMY},
            "auc_values": joined(map(str, aucs)),
            "auc_max": max(aucs) if aucs else None,
            "sample_size_max": sample_size(abstract),
            "citations_europepmc": p.get("citedByCount"),
            "citations_openalex": oa.get("citations"),
            "fwci": oa.get("fwci"),
            "citation_percentile": oa.get("citation_percentile"),
            "top_10_percent_cited": oa.get("top_10_percent"),
            "openalex_topic": oa.get("topic"),
            "openalex_subfield": oa.get("subfield"),
            "oa_status": oa.get("oa_status"),
            "is_retracted": bool(oa.get("is_retracted")) or is_retracted(ptypes, p.get("title")),
            "openalex_id": oa.get("openalex_id"),
            "funders": joined(funders(p)),
            "keywords": joined(kw),
            "mesh_terms": joined(mesh),
            "pub_types": ptypes,
            "has_pdf": p.get("hasPDF") == "Y",
            "abstract": abstract,
        }
        papers.append(row)

        long = [(dim, v) for dim in TAXONOMY for v in t[dim]]
        long += [("country", c) for c in countries]
        long += [("funder", f) for f in dict.fromkeys(funders(p)) if f]
        long += [("keyword", k.strip().lower()) for k in dict.fromkeys(kw) if k.strip()]
        long += [("mesh", m) for m in dict.fromkeys(mesh) if m]
        tags += [{"paper_id": pid, "year": row["year"], "dimension": d, "value": v} for d, v in long]

        for a in auth:
            author_rows.append({"paper_id": pid, "year": row["year"], "position": a["position"],
                                "is_first": a["position"] == 1, "is_last": a["position"] == len(auth),
                                "name": a["name"], "orcid": a["orcid"],
                                "country": joined(a["countries"]), "affiliation": a["affiliation"]})
        for inst in {i["name"]: i for i in oa.get("institutions", []) if i["name"]}.values():
            inst_rows.append({"paper_id": pid, "year": row["year"], "institution": inst["name"],
                              "country": CODE_TO_NAME.get(inst["country_code"], inst["country_code"]),
                              "type": inst["type"], "ror": inst["ror"]})

    papers.sort(key=lambda r: (r["first_published"] or ""), reverse=True)
    return papers, tags, author_rows, inst_rows


def write_csv(path, rows):
    if not rows:
        return
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


# --- main ------------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--full", action="store_true", help="re-download everything")
    ap.add_argument("--retag", action="store_true", help="rebuild tables from cache, no network")
    ap.add_argument("--no-openalex", action="store_true", help="skip OpenAlex enrichment")
    args = ap.parse_args()

    state = load_state()
    base_query = europepmc.build_query()
    oa_query = openalex.search_query()
    qhash = hashlib.sha1((base_query + oa_query).encode()).hexdigest()[:12]
    cache = load_jsonl(EPMC_CACHE, europepmc.record_key)
    oa_cache = load_jsonl(OA_CACHE, lambda r: r["_doi"])
    oa_search = load_jsonl(OA_SEARCH_CACHE, lambda r: r["id"])
    hit_count = state.get("hit_count")

    if not args.retag:
        full = args.full or not cache or state.get("query_hash") != qhash
        if full:
            print("Full download from Europe PMC" + (" (query changed)" if cache and not args.full
                                                     and state.get("query_hash") != qhash else ""))
            records, hit_count = europepmc.fetch_all(base_query)
            cache = {europepmc.record_key(p): p for p in records}
        else:
            since = (dt.date.fromisoformat(state["last_run"][:10])
                     - dt.timedelta(days=OVERLAP_DAYS)).isoformat()
            print(f"Incremental update: papers indexed since {since}")
            records, _ = europepmc.fetch_all(europepmc.build_query(indexed_since=since))
            new = sum(europepmc.record_key(p) not in cache for p in records)
            cache.update({europepmc.record_key(p): p for p in records})
            hit_count = len(cache)
            print(f"  {len(records)} returned, {new} new")
        save_jsonl(EPMC_CACHE, cache.values())

        if not args.no_openalex:
            try:
                if full:
                    print("OpenAlex search (full)")
                    oa_search = openalex.search()
                else:
                    since = (dt.date.today() - dt.timedelta(days=OA_LOOKBACK_DAYS)).isoformat()
                    print(f"OpenAlex search: works published since {since}")
                    oa_search.update(openalex.search(since))
                save_jsonl(OA_SEARCH_CACHE, oa_search.values())
            except RuntimeError as e:
                print(f"  OpenAlex search stopped early, keeping previous results: {e}")
            dois = [p.get("doi") for p in cache.values()]
            if args.full:
                oa_cache = {}
            try:
                openalex.lookup(dois, oa_cache)
            except RuntimeError as e:  # keep going with whatever was fetched
                print(f"  OpenAlex lookup stopped early: {e}")
            save_jsonl(OA_CACHE, ({**w, "_doi": d} for d, w in oa_cache.items()))

        state.update({"last_run": dt.datetime.now().isoformat(timespec="seconds"),
                      "query_hash": qhash, "hit_count": hit_count})
        STATE.write_text(json.dumps(state, indent=2))

    if not cache:
        raise SystemExit("No cached data; run without --retag first.")

    oa_records = [openalex.to_record(w) for w in oa_search.values() if openalex.is_relevant(w)]
    records = europepmc.deduplicate(list(cache.values()) + oa_records)
    papers, tags, author_rows, inst_rows = build(records, oa_cache)

    DATA.mkdir(exist_ok=True)
    write_csv(DATA / "papers.csv", papers)
    write_csv(DATA / "paper_tags.csv", tags)
    write_csv(DATA / "authors.csv", author_rows)
    write_csv(DATA / "institutions.csv", inst_rows)

    types = Counter(p["paper_type"] for p in papers)
    info = {"generated": dt.datetime.now().isoformat(timespec="seconds"),
            "query": base_query, "openalex_query": oa_query,
            "records_cached": len(cache), "openalex_search_hits": len(oa_search),
            "openalex_relevant": len(oa_records), "papers_after_dedup": len(papers),
            "found_via": dict(Counter(p["found_via"] for p in papers)),
            "ovarian_focus": sum(p["ovarian_focus"] for p in papers),
            "with_openalex": sum(bool(p["openalex_id"]) for p in papers),
            "paper_types": dict(types.most_common()),
            "years": dict(sorted(Counter(p["year"] for p in papers).items()))}
    (DATA / "run_info.json").write_text(json.dumps(info, indent=2))

    print(f"\n{len(cache)} Europe PMC + {len(oa_records)} relevant OpenAlex records"
          f" -> {len(papers)} unique papers {info['found_via']}")
    print(f"OpenAlex matched: {info['with_openalex']}")
    print("Paper types:", dict(types.most_common()))
    print(f"Tables written to {DATA}/")


if __name__ == "__main__":
    main()
