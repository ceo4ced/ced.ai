"""
Federal court records via CourtListener REST API.

Searches federal court dockets for civil cases, lawsuits, and judgments
where the person appears as a party.

API:     https://www.courtlistener.com/api/rest/v4/
Key:     Free for public use. Register for higher rate limits (5,000 req/day).
Env var: COURT_LISTENER_TOKEN  (optional — omit for anonymous access)

Covers:  All federal district courts, circuit courts, Supreme Court.
         Some state appellate courts.
         Does NOT cover: most state trial courts (county/municipal).

For state-level criminal/civil records, see paid APIs:
  - UniCourt: https://unicourt.com/api  (commercial)
  - PACER:    https://pacer.uscourts.gov  ($0.10/page, federal only)
"""

import json
import os
import requests
from urllib.parse import quote

_BASE = "https://www.courtlistener.com/api/rest/v4"
_TIMEOUT = 20


def _headers() -> dict:
    h = {
        "User-Agent": "ced.ai OSINT Research contact@ced.ai",
        "Accept": "application/json",
    }
    token = os.environ.get("COURT_LISTENER_TOKEN")
    if token:
        h["Authorization"] = f"Token {token}"
    return h


def search_court_records(name: str, state: str = None, case_type: str = None) -> str:
    """
    Search CourtListener for federal court cases involving the given name.

    Args:
        name:      Full name of the person to search for.
        state:     Optional 2-letter state abbreviation to narrow results.
        case_type: Optional filter: 'civil', 'criminal', or None for all.
    """
    if not name or not name.strip():
        return "Error: name cannot be empty."

    results = {}

    # --- Search 1: Dockets (party appearances) ---
    docket_results = _search_dockets(name, state)
    if docket_results:
        results["dockets"] = docket_results

    # --- Search 2: Full-text opinion search ---
    opinion_results = _search_opinions(name)
    if opinion_results:
        results["opinions_mentioning"] = opinion_results

    if not results:
        return json.dumps({
            "query": name,
            "results": {},
            "note": (
                f"No federal court records found for '{name}'. "
                "Note: this only covers federal courts and select state appellate courts."
            )
        }, indent=2)

    return json.dumps({"query": name, "results": results}, indent=2)


def _search_dockets(name: str, state: str = None) -> list:
    """Search for dockets where this person appears as a party."""
    params = {
        "party_name": name,
        "order_by": "-date_filed",
        "page_size": 15,
    }
    if state:
        # Filter by court — CourtListener court slugs are like "dcd", "ca9", etc.
        # State filtering is approximate via court name
        params["court__jurisdiction"] = "FD"  # Federal District

    try:
        resp = requests.get(
            f"{_BASE}/dockets/",
            params=params,
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return [{"error": f"Docket search failed: {exc}"}]

    cases = data.get("results", [])
    if not cases:
        return []

    return [
        {
            "case_name": c.get("case_name"),
            "docket_number": c.get("docket_number"),
            "court": c.get("court"),
            "date_filed": c.get("date_filed"),
            "date_terminated": c.get("date_terminated"),
            "nature_of_suit": c.get("nature_of_suit"),
            "cause": c.get("cause"),
            "pacer_case_id": c.get("pacer_case_id"),
            "court_listener_url": f"https://www.courtlistener.com/docket/{c.get('id')}/",
        }
        for c in cases
    ]


def _search_opinions(name: str) -> list:
    """Search CourtListener opinions (written decisions) mentioning this person."""
    params = {
        "q": f'"{name}"',
        "type": "o",  # opinions
        "order_by": "score desc",
        "stat_Precedential": True,
        "page_size": 5,
    }

    try:
        resp = requests.get(
            f"{_BASE}/search/",
            params=params,
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException:
        return []

    results = data.get("results", [])
    if not results:
        return []

    return [
        {
            "case_name": r.get("caseName"),
            "court": r.get("court"),
            "date_filed": r.get("dateFiled"),
            "citation": r.get("citation", [None])[0] if r.get("citation") else None,
            "snippet": r.get("snippet", "").replace("<em>", "").replace("</em>", ""),
            "url": f"https://www.courtlistener.com{r.get('absolute_url', '')}",
        }
        for r in results[:5]
    ]
