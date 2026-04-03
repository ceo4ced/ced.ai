"""
URL fetcher — retrieves a webpage and extracts readable text using BeautifulSoup.
"""

import requests
from bs4 import BeautifulSoup

_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (compatible; OSINT-Research/1.0; +https://ced.ai)"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.5",
}

_MAX_CHARS = 6000
_TIMEOUT = 15


def fetch_url(url: str) -> str:
    """Fetch a URL and return extracted plain text (truncated to _MAX_CHARS)."""
    if not url.startswith(("http://", "https://")):
        return f"Error: invalid URL '{url}' — must start with http:// or https://"

    try:
        resp = requests.get(url, headers=_HEADERS, timeout=_TIMEOUT, allow_redirects=True)
        resp.raise_for_status()
    except requests.exceptions.Timeout:
        return f"Error: request timed out for {url}"
    except requests.exceptions.HTTPError as exc:
        return f"Error: HTTP {exc.response.status_code} for {url}"
    except requests.exceptions.RequestException as exc:
        return f"Error fetching {url}: {exc}"

    content_type = resp.headers.get("content-type", "")
    if "text/html" not in content_type and "application/xhtml" not in content_type:
        # Return raw text for plain-text responses (e.g., SEC filing text)
        text = resp.text[:_MAX_CHARS]
        if len(resp.text) > _MAX_CHARS:
            text += "\n... [truncated]"
        return text

    try:
        soup = BeautifulSoup(resp.text, "lxml")
    except Exception:
        soup = BeautifulSoup(resp.text, "html.parser")

    # Remove noise elements
    for tag in soup(["script", "style", "nav", "footer", "header", "aside",
                     "noscript", "iframe", "form", "button"]):
        tag.decompose()

    # Extract meaningful text
    text = soup.get_text(separator="\n", strip=True)

    # Collapse excessive blank lines
    lines = [line for line in text.splitlines() if line.strip()]
    text = "\n".join(lines)

    if len(text) > _MAX_CHARS:
        text = text[:_MAX_CHARS] + "\n... [truncated]"

    return f"[Source: {url}]\n\n{text}" if text else f"No readable text found at {url}"
