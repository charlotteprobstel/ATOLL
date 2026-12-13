"""Europe PMC search: query construction, cursor pagination and de-duplication."""
import re

from http_client import get_json

URL = "https://www.ebi.ac.uk/europepmc/webservices/rest/search"

# Searched in title + abstract only (TITLE_ABS); the default full-text search
# matched papers that merely mention ovarian cancer in passing.
OVARIAN_TERMS = [
    "ovarian cancer*", "ovarian carcinoma*", "ovarian neoplasm*", "ovarian tumor*",
    "ovarian tumour*", "ovarian malignan*", "epithelial ovarian", "high-grade serous",
    "adnexal mass*", "ovarian mass*", "adnexal lesion*", "adnexal tumor*", "adnexal tumour*",
    "ovarian lesion*", "borderline ovarian", "ovarian teratoma*",
]
# Phrases matched with up to 3 words in between, e.g. "ovarian sex cord-stromal tumors".
OVARIAN_NEAR = [
    "ovarian cancer", "ovarian tumor", "ovarian tumors", "ovarian tumour", "ovarian tumours",
    "ovarian neoplasm", "ovarian neoplasms", "ovarian carcinoma", "ovarian lesion",
    "ovarian lesions", "ovarian mass", "ovarian masses",
]
AI_TERMS = [
    "machine learning", "deep learning", "artificial intelligence", "neural network*",
    "radiomic*", "random forest*", "support vector", "convolutional", "transformer*",
    "xgboost", "gradient boosting", "large language model*", "foundation model*",
    "computer vision", "natural language processing",
]


def build_query(indexed_since=None):
    def any_of(terms):
        return " OR ".join(f'TITLE_ABS:"{t}"' for t in terms)

    near = " OR ".join(f'TITLE_ABS:"{t}"~3' for t in OVARIAN_NEAR)
    q = f"({any_of(OVARIAN_TERMS)} OR {near}) AND ({any_of(AI_TERMS)})"
    if indexed_since:  # FIRST_IDATE = date first indexed, so late-indexed papers are caught
        q += f" AND FIRST_IDATE:[{indexed_since} TO 3000-12-31]"
    return q


def fetch_all(query, page_size=1000):
    """Fetch every result for `query` using cursorMark pagination."""
    params = {"query": query, "format": "json", "resultType": "core",
              "pageSize": page_size, "cursorMark": "*"}
    results, hit_count = [], None
    while True:
        data = get_json(URL, params)
        hit_count = data.get("hitCount", hit_count)
        page = data.get("resultList", {}).get("result", [])
        results.extend(page)
        print(f"  Europe PMC: {len(results)}/{hit_count}")
        nxt = data.get("nextCursorMark")
        if not page or not nxt or nxt == params["cursorMark"]:
            break
        params["cursorMark"] = nxt
    return results, hit_count


def record_key(p):
    return f"{p.get('source')}:{p.get('id')}"


# Prefer peer-reviewed records over preprints when the same paper appears twice.
# "OA" = found only through the OpenAlex search.
SOURCE_RANK = {"MED": 0, "PMC": 1, "OA": 6, "PPR": 9}


def _rank(p):
    if p.get("source") == "OA" and p.get("_is_preprint"):
        return 10
    return SOURCE_RANK.get(p.get("source"), 5)


def _norm_title(t):
    return re.sub(r"[^a-z0-9]", "", (t or "").lower())


def deduplicate(records):
    """Collapse duplicates (same DOI, PMID or title), keeping the best-ranked source."""
    ordered = sorted(records, key=_rank)
    seen, kept = set(), []
    for p in ordered:
        keys = {f"doi:{p['doi'].lower()}" if p.get("doi") else None,
                f"pmid:{p['pmid']}" if p.get("pmid") else None}
        title = _norm_title(p.get("title"))
        if len(title) > 30:
            keys.add(f"title:{title}")
        if len(title) > 70:  # preprint/journal versions often differ only at the end
            keys.add(f"title70:{title[:70]}")
        keys.discard(None)
        if keys & seen:
            continue
        seen |= keys
        kept.append(p)
    return kept
