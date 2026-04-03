"""
OSINT tool registry — defines Claude tool schemas and dispatches execution.
"""

from .web_search import web_search
from .url_fetcher import fetch_url
from .sec_edgar import search_sec_edgar
from .github_api import search_github

TOOL_DEFINITIONS = [
    {
        "name": "web_search",
        "description": (
            "Search the web for publicly available information about a person or company. "
            "Use this to find news articles, press releases, LinkedIn snippets, bio pages, "
            "company websites, and other public content. Run multiple targeted queries to "
            "triangulate information (e.g., name + company, name + title, name + news)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "The search query. Be specific — include name and context. "
                        "Examples: 'John Smith CEO TechCorp', 'Jane Doe attorney LinkedIn', "
                        "'Bob Johnson engineer GitHub site:linkedin.com'"
                    )
                },
                "num_results": {
                    "type": "integer",
                    "description": "Number of results to return (1-20). Default is 10.",
                    "default": 10
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "fetch_url",
        "description": (
            "Fetch and extract readable text from a specific URL. Use this to read the "
            "full content of a webpage found via web_search — e.g., a LinkedIn public "
            "profile, a company bio page, a news article, or an SEC filing document."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "url": {
                    "type": "string",
                    "description": "The full URL to fetch (must start with http:// or https://)."
                }
            },
            "required": ["url"]
        }
    },
    {
        "name": "search_sec_edgar",
        "description": (
            "Search SEC EDGAR for public filings related to a person or company. "
            "Finds executive disclosures, insider trading (Form 4), proxy statements "
            "(DEF 14A), registration statements (S-1), and annual reports (10-K). "
            "Useful for verifying executive roles, compensation, stock ownership, and "
            "corporate affiliations at public companies."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Person's name or company name to search for in SEC filings."
                },
                "form_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional list of SEC form types to filter by. "
                        "Common values: '4' (insider transactions), 'DEF 14A' (proxy/exec comp), "
                        "'10-K' (annual report), 'S-1' (IPO registration). "
                        "Leave empty to search all forms."
                    )
                }
            },
            "required": ["query"]
        }
    },
    {
        "name": "search_github",
        "description": (
            "Search GitHub for public profiles and repositories associated with a person. "
            "Returns profile bio, company affiliation, public email, location, recent repos, "
            "primary languages, and follower count. Useful for technical professionals."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Name or likely GitHub username to search for. "
                        "Include company or location to narrow results if name is common."
                    )
                }
            },
            "required": ["query"]
        }
    }
]


def execute_tool(name: str, input_data: dict) -> str:
    """Dispatch a tool call by name and return its string result."""
    if name == "web_search":
        return web_search(
            query=input_data.get("query", ""),
            num_results=input_data.get("num_results", 10)
        )
    elif name == "fetch_url":
        return fetch_url(url=input_data.get("url", ""))
    elif name == "search_sec_edgar":
        return search_sec_edgar(
            query=input_data.get("query", ""),
            form_types=input_data.get("form_types")
        )
    elif name == "search_github":
        return search_github(query=input_data.get("query", ""))
    else:
        return f"Error: unknown tool '{name}'"
