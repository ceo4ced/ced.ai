"""
SEC EDGAR tool — searches public filings via EDGAR's free REST API.

No API key required. EDGAR requires a descriptive User-Agent per their policy:
https://www.sec.gov/os/accessing-edgar-data
"""

import json
import requests
from urllib.parse import quote

_EDGAR_SEARCH_URL = "https://efts.sec.gov/LATEST/search-index"
_EDGAR_COMPANY_URL = "https://www.sec.gov/cgi-bin/browse-edgar"
_HEADERS = {
    "User-Agent": "ced.ai OSINT Research contact@ced.ai",
    "Accept-Encoding": "gzip, deflate",
    "Host": "efts.sec.gov",
}
_TIMEOUT = 15


def search_sec_edgar(query: str, form_types: list = None) -> str:
    """
    Search SEC EDGAR full-text search for filings mentioning the given name.
    Returns up to 10 matching filing summaries as JSON.
    """
    if not query or not query.strip():
        return "Error: query cannot be empty."

    params = {
        "q": f'"{query}"',
        "dateRange": "custom",
        "startdt": "2010-01-01",
        "enddt": "2026-12-31",
    }
    if form_types:
        params["forms"] = ",".join(form_types)

    try:
        resp = requests.get(
            _EDGAR_SEARCH_URL,
            params=params,
            headers=_EDGAR_SEARCH_URL_HEADERS(),
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return f"SEC EDGAR request error: {exc}"
    except ValueError:
        return "SEC EDGAR returned non-JSON response."

    hits = data.get("hits", {}).get("hits", [])
    if not hits:
        return json.dumps({
            "query": query,
            "results": [],
            "note": f"No SEC filings found mentioning '{query}'."
        }, indent=2)

    results = []
    for hit in hits[:10]:
        src = hit.get("_source", {})
        cik = src.get("file_num", src.get("entity_id", ""))
        results.append({
            "form_type": src.get("form_type"),
            "entity_name": src.get("entity_name"),
            "filed_at": src.get("file_date"),
            "period": src.get("period_of_report"),
            "description": src.get("period_of_report"),
            "filing_url": (
                f"https://www.sec.gov/Archives/edgar/data/"
                f"{src.get('entity_id', '')}/{src.get('file_num', '')}"
                if src.get("entity_id") else None
            ),
            "edgar_search_url": (
                f"https://www.sec.gov/cgi-bin/browse-edgar"
                f"?action=getcompany&company={quote(src.get('entity_name', ''))}"
                f"&type={quote(src.get('form_type', ''))}&dateb=&owner=include&count=10"
            ),
        })

    return json.dumps({"query": query, "total_found": len(hits), "results": results}, indent=2)


def _EDGAR_SEARCH_URL_HEADERS():
    """Return headers with the correct Host for the EFTS endpoint."""
    return {
        "User-Agent": "ced.ai OSINT Research contact@ced.ai",
        "Accept-Encoding": "gzip, deflate",
    }
