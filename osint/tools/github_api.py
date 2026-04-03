"""
GitHub tool — searches public profiles via GitHub's unauthenticated REST API.

Rate limit: 10 requests/min unauthenticated. Set GITHUB_TOKEN env var for 60/min.
"""

import json
import os
import requests
from urllib.parse import quote

_GITHUB_API = "https://api.github.com"
_TIMEOUT = 12


def _headers() -> dict:
    h = {
        "Accept": "application/vnd.github.v3+json",
        "User-Agent": "ced.ai-OSINT/1.0",
    }
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        h["Authorization"] = f"Bearer {token}"
    return h


def search_github(query: str) -> str:
    """
    Search GitHub for public user profiles matching the query.
    Returns top 3 matches with profile details and recent repos.
    """
    if not query or not query.strip():
        return "Error: query cannot be empty."

    # Search users
    search_url = f"{_GITHUB_API}/search/users?q={quote(query)}&type=user&per_page=5"
    try:
        resp = requests.get(search_url, headers=_headers(), timeout=_TIMEOUT)
        resp.raise_for_status()
        search_data = resp.json()
    except requests.exceptions.RequestException as exc:
        return f"GitHub search error: {exc}"

    users = search_data.get("items", [])[:3]
    if not users:
        return json.dumps({
            "query": query,
            "results": [],
            "note": f"No GitHub profiles found for '{query}'."
        }, indent=2)

    results = []
    for user in users:
        username = user.get("login", "")
        profile = _get_profile(username)
        repos = _get_repos(username)

        languages = {}
        for repo in repos:
            lang = repo.get("language")
            if lang:
                languages[lang] = languages.get(lang, 0) + 1

        results.append({
            "username": username,
            "profile_url": f"https://github.com/{username}",
            "name": profile.get("name"),
            "bio": profile.get("bio"),
            "company": profile.get("company"),
            "location": profile.get("location"),
            "public_email": profile.get("email"),
            "blog": profile.get("blog"),
            "public_repos": profile.get("public_repos"),
            "followers": profile.get("followers"),
            "following": profile.get("following"),
            "account_created": profile.get("created_at", "")[:10] if profile.get("created_at") else None,
            "top_languages": sorted(languages, key=languages.get, reverse=True)[:5],
            "recent_repos": [
                {
                    "name": r.get("name"),
                    "description": r.get("description"),
                    "language": r.get("language"),
                    "stars": r.get("stargazers_count"),
                    "forks": r.get("forks_count"),
                    "url": r.get("html_url"),
                    "updated": r.get("updated_at", "")[:10] if r.get("updated_at") else None,
                }
                for r in repos[:5]
            ],
        })

    return json.dumps({"query": query, "results": results}, indent=2)


def _get_profile(username: str) -> dict:
    try:
        resp = requests.get(
            f"{_GITHUB_API}/users/{quote(username)}",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        return resp.json() if resp.ok else {}
    except requests.exceptions.RequestException:
        return {}


def _get_repos(username: str) -> list:
    try:
        resp = requests.get(
            f"{_GITHUB_API}/users/{quote(username)}/repos?sort=updated&per_page=10",
            headers=_headers(),
            timeout=_TIMEOUT,
        )
        return resp.json() if resp.ok and isinstance(resp.json(), list) else []
    except requests.exceptions.RequestException:
        return []
