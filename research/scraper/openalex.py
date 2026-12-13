"""OpenAlex enrichment by DOI: institutions, country codes, normalised citations, topics.

Set OPENALEX_API_KEY to use your own daily quota; without it requests share a
small anonymous budget (enough for a few thousand DOIs per day).
"""
import datetime as dt
import os
import re

from europepmc import AI_TERMS
from http_client import get_json

URL = "https://api.openalex.org/works"

# ---------------------------------------------------------------------------------------
# Search: finds papers Europe PMC doesn't index (IEEE/ACM/SPIE, conference abstracts such
# as ISMRM or ESMO, arXiv, journals outside PubMed, dissertations).
# ---------------------------------------------------------------------------------------
SEARCH_OVARIAN = [
    "ovarian cancer", "ovarian carcinoma", "ovarian neoplasm", "ovarian tumor", "ovarian tumour",
    "ovarian malignancy", "ovarian lesion", "ovarian mass", "epithelial ovarian",
    "high-grade serous", "adnexal mass", "adnexal lesion", "adnexal tumor", "adnexal tumour",
    "borderline ovarian", "ovarian teratoma",
]
SEARCH_AI = [t.rstrip("*") for t in AI_TERMS]
SEARCH_FIELDS = ("id,doi,title,type,publication_year,publication_date,language,ids,"
                 "primary_location,authorships,abstract_inverted_index,cited_by_count,fwci,"
                 "citation_normalized_percentile,primary_topic,open_access,is_retracted")
PAGE = 200  # OpenAlex maximum; ranges with more results are split by date

# OpenAlex search is looser than Europe PMC's, so each hit must also pass these checks
# on its own title + abstract.
_OV_RX = re.compile(
    r"\bovar\w*\W+(?:[\w-]+\W+){0,3}?(?:cancer|carcinoma|tumou?r|neoplasm|malignan|lesion|"
    r"mass(?:es)?\b|teratoma)|\badnexal\W+(?:[\w-]+\W+){0,2}?(?:mass|lesion|tumou?r)|"
    r"high-grade serous|\bhgsoc\b|epithelial ovarian|borderline ovarian", re.IGNORECASE)
_AI_RX = re.compile("|".join(re.escape(t.rstrip("*")) for t in AI_TERMS), re.IGNORECASE)


def search_query():
    def any_of(terms):
        return " OR ".join(f'"{t}"' for t in terms)
    return f"({any_of(SEARCH_OVARIAN)}) AND ({any_of(SEARCH_AI)})"


def search(since=None):
    """All works matching search_query() published on/after `since` (ISO date)."""
    q = search_query()
    key = os.environ.get("OPENALEX_API_KEY")
    out = {}

    def fetch(a, b):
        params = {"filter": f"title_and_abstract.search:{q},from_publication_date:{a},"
                            f"to_publication_date:{b}", "select": SEARCH_FIELDS, "per-page": PAGE}
        if key:
            params["api_key"] = key
        data = get_json(URL, params)
        count, results = data["meta"]["count"], data.get("results", [])
        if count > len(results) and a < b:  # too many for one page: split the date range
            mid = a + (b - a) / 2
            fetch(a, mid)
            fetch(mid + dt.timedelta(days=1), b)
            return
        if count > len(results):
            print(f"  OpenAlex: {count - len(results)} results on {a} not fetched (page limit)")
        for w in results:
            out[w["id"]] = w
        print(f"  OpenAlex search: {len(out)} works")

    start = dt.date.fromisoformat(since) if since else dt.date(1950, 1, 1)
    fetch(start, dt.date.today() + dt.timedelta(days=365))  # includes future issue dates
    return out


def abstract_text(w):
    inv = w.get("abstract_inverted_index") or {}
    pos = {i: word for word, idx in inv.items() for i in idx}
    return " ".join(pos[i] for i in sorted(pos))


def _clean(s):
    return re.sub(r"<[^>]+>", "", s or "").strip()


NOT_PAPERS = {"dataset", "paratext", "peer-review", "grant", "standard", "other", "supplementary-materials"}
DATA_DEPOSITS = {"Zenodo (CERN European Organization for Nuclear Research)", "Figshare"}
_JUNK_TITLE = re.compile(r"^(title index|author index|subject index|selected articles|cme test|"
                         r"table of contents|contents|abstracts?|posters?|poster session|index)\b",
                         re.IGNORECASE)


def ovarian_focus(title, abstract):
    """True when ovarian cancer is a subject of the paper, not a passing mention:
    an ovarian-cancer term in the title, or at least two in the abstract."""
    return bool(_OV_RX.search(title or "")) or len(_OV_RX.findall(abstract or "")) >= 2


def is_relevant(w):
    """OpenAlex hits must be papers, ovarian-focused, and mention an AI/ML method."""
    title = _clean(w.get("title"))
    venue = ((w.get("primary_location") or {}).get("source") or {}).get("display_name")
    if w.get("type") in NOT_PAPERS or venue in DATA_DEPOSITS or not title or _JUNK_TITLE.match(title):
        return False
    abstract = abstract_text(w)
    return ovarian_focus(title, abstract) and bool(_AI_RX.search(f"{title} {abstract}"))


def to_record(w):
    """Convert an OpenAlex work into the Europe PMC record shape used by main.build()."""
    loc = w.get("primary_location") or {}
    src = loc.get("source") or {}
    pmid = ((w.get("ids") or {}).get("pmid") or "").rstrip("/").rsplit("/", 1)[-1] or None
    authors = []
    for a in w.get("authorships") or []:
        au = a.get("author") or {}
        orcid = (au.get("orcid") or "").rsplit("/", 1)[-1]
        authors.append({
            "fullName": au.get("display_name"),
            "authorId": {"type": "ORCID", "value": orcid} if orcid else None,
            "authorAffiliationDetailsList": {"authorAffiliation": [
                {"affiliation": s} for s in a.get("raw_affiliation_strings") or []]},
        })
    wtype = w.get("type") or "article"
    preprint = wtype == "preprint" or src.get("type") == "repository"
    return {
        "source": "OA", "id": w["id"].rsplit("/", 1)[-1],
        "title": _clean(w.get("title")), "abstractText": abstract_text(w),
        "doi": norm_doi(w.get("doi")) or None, "pmid": pmid,
        "pubYear": str(w.get("publication_year") or ""),
        "firstPublicationDate": w.get("publication_date"),
        "journalInfo": {"journal": {"title": src.get("display_name"), "issn": src.get("issn_l")}},
        "authorList": {"author": authors},
        "authorString": ", ".join(a["fullName"] for a in authors if a["fullName"]),
        "pubTypeList": {"pubType": ["preprint" if preprint else
                                    {"article": "research-article"}.get(wtype, wtype.replace("-", " "))]},
        "isOpenAccess": "Y" if (w.get("open_access") or {}).get("is_oa") else "N",
        "citedByCount": w.get("cited_by_count"),
        "language": w.get("language"),
        "_is_preprint": preprint,
        "_openalex": w,
        "_url": w.get("doi") or loc.get("landing_page_url") or w["id"],
    }


# ---------------------------------------------------------------------------------------
# Enrichment of Europe PMC records by DOI
# ---------------------------------------------------------------------------------------
FIELDS = ("id,doi,type,cited_by_count,fwci,citation_normalized_percentile,"
          "primary_topic,authorships,open_access,is_retracted")
BATCH = 50


def norm_doi(doi):
    return (doi or "").lower().replace("https://doi.org/", "").strip()


def lookup(dois, cache):
    """Fetch DOIs missing from `cache` (dict doi -> work) and add them in place.
    DOIs OpenAlex doesn't know are cached as {"_missing": True} to avoid re-asking."""
    todo = sorted({norm_doi(d) for d in dois if d} - set(cache))
    todo = [d for d in todo if "|" not in d and "," not in d]  # would break the filter syntax
    key = os.environ.get("OPENALEX_API_KEY")
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        params = {"filter": "doi:" + "|".join(chunk), "select": FIELDS, "per-page": BATCH}
        if key:
            params["api_key"] = key
        data = get_json(URL, params)
        found = {norm_doi(w.get("doi")): w for w in data.get("results", [])}
        for d in chunk:
            cache[d] = found.get(d, {"_missing": True})
        print(f"  OpenAlex: {min(i + BATCH, len(todo))}/{len(todo)} new DOIs")
    return cache


def summarise(work):
    """Flatten the parts of an OpenAlex work the dashboard needs."""
    if not work or work.get("_missing"):
        return {}
    authorships = work.get("authorships") or []
    institutions = []
    for a in authorships:
        for inst in a.get("institutions") or []:
            institutions.append({"name": inst.get("display_name"), "ror": inst.get("ror"),
                                 "country_code": inst.get("country_code"),
                                 "type": inst.get("type")})
    countries = sorted({c for a in authorships for c in (a.get("countries") or [])})
    first = authorships[0].get("countries") if authorships else []
    topic = work.get("primary_topic") or {}
    pct = work.get("citation_normalized_percentile") or {}
    return {
        "openalex_id": work.get("id"),
        "citations": work.get("cited_by_count"),
        "fwci": work.get("fwci"),
        "citation_percentile": pct.get("value"),
        "top_10_percent": pct.get("is_in_top_10_percent"),
        "topic": topic.get("display_name"),
        "subfield": (topic.get("subfield") or {}).get("display_name"),
        "oa_status": (work.get("open_access") or {}).get("oa_status"),
        "is_retracted": work.get("is_retracted"),
        "country_codes": countries,
        "first_author_country_code": first[0] if first else None,
        "institutions": institutions,
    }
