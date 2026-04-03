"""
Web search tool.

Primary:  Brave Search API  (set BRAVE_API_KEY — 2,000 free queries/month)
          https://brave.com/search/api/

Fallback: DuckDuckGo search library (no key — gray-area HTML, use only when
          Brave key is not set and you accept the trade-off)
"""

import json
import os
import requests

_BRAVE_ENDPOINT = "https://api.search.brave.com/res/v1/web/search"
_TIMEOUT = 15


def web_search(query: str, num_results: int = 10) -> str:
    """Search the web and return JSON results."""
    num_results = max(1, min(num_results, 20))

    brave_key = os.environ.get("BRAVE_API_KEY")
    if brave_key:
        return _brave_search(query, num_results, brave_key)
    else:
        return _ddg_fallback(query, num_results)


# ---------------------------------------------------------------------------
# Brave Search API  (preferred — proper REST API, ToS-compliant)
# ---------------------------------------------------------------------------

def _brave_search(query: str, num_results: int, api_key: str) -> str:
    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "gzip",
        "X-Subscription-Token": api_key,
    }
    params = {
        "q": query,
        "count": num_results,
        "safesearch": "off",
        "text_decorations": False,
    }

    try:
        resp = requests.get(_BRAVE_ENDPOINT, headers=headers, params=params, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return f"Brave Search error: {exc}"

    web_results = data.get("web", {}).get("results", [])
    if not web_results:
        return json.dumps({"query": query, "source": "brave", "results": [],
                           "note": "No results found."})

    results = [
        {
            "title": r.get("title", ""),
            "url": r.get("url", ""),
            "snippet": r.get("description", ""),
        }
        for r in web_results
    ]

    return json.dumps({"query": query, "source": "brave", "results": results}, indent=2)


# ---------------------------------------------------------------------------
# DuckDuckGo fallback  (used only when BRAVE_API_KEY is not set)
# ---------------------------------------------------------------------------

def _ddg_fallback(query: str, num_results: int) -> str:
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        return (
            "Web search unavailable. Set BRAVE_API_KEY for the Brave Search API, "
            "or run: pip install duckduckgo-search"
        )

    try:
        raw = list(DDGS().text(query, max_results=num_results))
    except Exception as exc:
        return f"Search error: {exc}"

    if not raw:
        return json.dumps({"query": query, "source": "duckduckgo", "results": [],
                           "note": "No results found."})

    results = [
        {"title": r.get("title", ""), "url": r.get("href", ""), "snippet": r.get("body", "")}
        for r in raw
    ]

    return json.dumps({"query": query, "source": "duckduckgo (fallback)", "results": results},
                      indent=2)
