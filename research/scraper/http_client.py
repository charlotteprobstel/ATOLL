"""Shared HTTP helper: one session, retries with exponential backoff."""
import time

import requests

SESSION = requests.Session()
SESSION.headers["User-Agent"] = "ovarian-ai-literature-scraper/2.0 (research dashboard)"

RETRY_STATUS = {429, 500, 502, 503, 504}


def get_json(url, params, retries=5, timeout=60):
    """GET a JSON endpoint, retrying on rate limits, server errors and network errors."""
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=timeout)
            if r.status_code not in RETRY_STATUS:
                r.raise_for_status()
                return r.json()
            wait = float(r.headers.get("Retry-After", 2 ** attempt))
        except (requests.ConnectionError, requests.Timeout):
            wait = 2 ** attempt
        if attempt == retries - 1:
            break
        time.sleep(wait)
    raise RuntimeError(f"Giving up on {url} after {retries} attempts")
