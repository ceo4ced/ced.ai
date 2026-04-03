"""
Web search tool using DuckDuckGo (no API key required).
"""

import json


def web_search(query: str, num_results: int = 10) -> str:
    """Search the web via DuckDuckGo and return results as JSON."""
    try:
        from duckduckgo_search import DDGS
    except ImportError:
        return "Error: duckduckgo-search not installed. Run: pip install duckduckgo-search"

    num_results = max(1, min(num_results, 20))

    try:
        raw = list(DDGS().text(query, max_results=num_results))
    except Exception as exc:
        return f"Search error: {exc}"

    if not raw:
        return json.dumps({"query": query, "results": [], "note": "No results found."})

    results = [
        {
            "title": r.get("title", ""),
            "url": r.get("href", ""),
            "snippet": r.get("body", ""),
        }
        for r in raw
    ]

    return json.dumps({"query": query, "results": results}, indent=2)
