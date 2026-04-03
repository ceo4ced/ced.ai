"""
OSINT tool registry — all tools are API-based. No scraping.

Tool summary:
  web_search            Brave Search API  (BRAVE_API_KEY required; DDG fallback)
  enrich_person         People Data Labs   (PDL_API_KEY required — free tier)
  search_court_records  CourtListener      (free, no key needed)
  check_sex_offender    NSOPW federal      (free, government API)
  search_property       ATTOM / ESTATED    (paid — ATTOM_API_KEY or ESTATED_API_KEY)
  search_sec_edgar      SEC EDGAR          (free, no key needed)
  search_github         GitHub REST API    (free; GITHUB_TOKEN raises rate limit)
  search_patents        PatentsView/USPTO  (free, no key needed; EPO_OPS_KEY for intl)
"""

from .web_search import web_search
from .person_enrichment import enrich_person
from .court_records import search_court_records
from .sex_offender_check import check_sex_offender_registry
from .property_records import search_property_records
from .sec_edgar import search_sec_edgar
from .github_api import search_github
from .patent_search import search_patents


TOOL_DEFINITIONS = [

    # ------------------------------------------------------------------
    # 1. Web search
    # ------------------------------------------------------------------
    {
        "name": "web_search",
        "description": (
            "Search the web via Brave Search API for publicly available information. "
            "Use for: news articles, press releases, LinkedIn bio snippets, company pages, "
            "social media profiles, professional bios, sports affiliations, and general background. "
            "Run multiple targeted queries — name alone, name + company, name + city, etc."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": (
                        "Search query. Be specific. Examples: "
                        "'John Smith CEO TechCorp LinkedIn', "
                        "'Jane Doe attorney Dallas news', "
                        "'Bob Johnson married kids Chicago Tribune'"
                    )
                },
                "num_results": {
                    "type": "integer",
                    "description": "Results to return (1-20). Default: 10.",
                    "default": 10
                }
            },
            "required": ["query"]
        }
    },

    # ------------------------------------------------------------------
    # 2. Person enrichment (PDL) — education, social profiles, occupation
    # ------------------------------------------------------------------
    {
        "name": "enrich_person",
        "description": (
            "Enrich a person's profile via People Data Labs (PDL). Returns: "
            "education history (colleges attended, degrees), full employment history, "
            "occupation/job title, social media profile URLs (LinkedIn, Twitter/X, "
            "Facebook, GitHub, Instagram), location, age range, inferred salary, "
            "skills, interests, and languages. "
            "Requires PDL_API_KEY (free tier: 100 credits)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Full name of the person."
                },
                "email": {
                    "type": "string",
                    "description": "Known email address (improves match accuracy)."
                },
                "company": {
                    "type": "string",
                    "description": "Current or recent employer (improves match accuracy)."
                },
                "location": {
                    "type": "string",
                    "description": "City, state, or country (improves match accuracy)."
                },
                "linkedin_url": {
                    "type": "string",
                    "description": "LinkedIn profile URL (highest confidence match)."
                }
            },
            "required": ["name"]
        }
    },

    # ------------------------------------------------------------------
    # 3. Federal court records (CourtListener — free)
    # ------------------------------------------------------------------
    {
        "name": "search_court_records",
        "description": (
            "Search federal court records via CourtListener for lawsuits, civil judgments, "
            "and criminal cases where this person appears as a named party. "
            "Covers all U.S. federal courts (district, circuit, Supreme Court) and some "
            "state appellate courts. Free API — no key required."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Full name to search for as a party in court cases."
                },
                "state": {
                    "type": "string",
                    "description": "Optional 2-letter state abbreviation to narrow results (e.g., 'TX')."
                },
                "case_type": {
                    "type": "string",
                    "enum": ["civil", "criminal"],
                    "description": "Optional filter for case type."
                }
            },
            "required": ["name"]
        }
    },

    # ------------------------------------------------------------------
    # 4. Sex offender registry (NSOPW — free, federal government)
    # ------------------------------------------------------------------
    {
        "name": "check_sex_offender_registry",
        "description": (
            "Check the National Sex Offender Public Website (NSOPW) — a free federal "
            "government API aggregating sex offender registries from all 50 states, D.C., "
            "U.S. territories, and tribal jurisdictions. Returns any registry matches "
            "including offense details and registry links."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "first_name": {
                    "type": "string",
                    "description": "First name of the person."
                },
                "last_name": {
                    "type": "string",
                    "description": "Last name of the person."
                },
                "state": {
                    "type": "string",
                    "description": "Optional 2-letter state abbreviation to limit search scope."
                },
                "city": {
                    "type": "string",
                    "description": "Optional city to narrow results."
                },
                "zip_code": {
                    "type": "string",
                    "description": "Optional ZIP code to narrow results."
                }
            },
            "required": ["first_name", "last_name"]
        }
    },

    # ------------------------------------------------------------------
    # 5. Property records (ATTOM / ESTATED — requires API key)
    # ------------------------------------------------------------------
    {
        "name": "search_property_records",
        "description": (
            "Look up property ownership records to determine homeowner status, "
            "property address, assessed value, year built, and sale history. "
            "Requires ATTOM_API_KEY (commercial) or ESTATED_API_KEY (100 free/month). "
            "For address-based search, use an address discovered from other tools first. "
            "Property records are public record — this lookup is legal."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "Owner name (person's full name) for owner-name search."
                },
                "address": {
                    "type": "string",
                    "description": "Street address (e.g., '123 Main St') — most accurate method."
                },
                "city": {
                    "type": "string",
                    "description": "City name."
                },
                "state": {
                    "type": "string",
                    "description": "2-letter state abbreviation."
                },
                "zip_code": {
                    "type": "string",
                    "description": "ZIP code."
                }
            },
            "required": []
        }
    },

    # ------------------------------------------------------------------
    # 6. SEC EDGAR — corporate filings (free)
    # ------------------------------------------------------------------
    {
        "name": "search_sec_edgar",
        "description": (
            "Search SEC EDGAR public filings for executive disclosures, insider trading "
            "(Form 4), proxy statements (DEF 14A), annual reports (10-K), and IPO filings. "
            "Verifies executive roles, compensation, stock ownership, and board memberships "
            "at U.S. publicly traded companies. Free API."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Person's name or company name to search in SEC filings."
                },
                "form_types": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": (
                        "Optional SEC form type filter. Common: '4' (insider trades), "
                        "'DEF 14A' (proxy/exec comp), '10-K' (annual), 'S-1' (IPO)."
                    )
                }
            },
            "required": ["query"]
        }
    },

    # ------------------------------------------------------------------
    # 7. GitHub — public technical profile (free)
    # ------------------------------------------------------------------
    {
        "name": "search_github",
        "description": (
            "Search GitHub for public profiles. Returns: bio, company, location, "
            "public email, blog/website, follower count, top languages, and recent "
            "public repositories. Useful for technical professionals."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Name or probable username to search. Include company or location to narrow common names."
                }
            },
            "required": ["query"]
        }
    },

    # ------------------------------------------------------------------
    # 8. Patent search — PatentsView/USPTO (free) + EPO OPS (optional)
    # ------------------------------------------------------------------
    {
        "name": "search_patents",
        "description": (
            "Search for patents where this person is listed as an inventor. "
            "Searches PatentsView (official USPTO database) — free, no API key needed. "
            "Returns: patent title, abstract, grant date, patent number, assignee company, "
            "co-inventors, and USPTO/Google Patents URLs. "
            "If EPO_OPS_KEY is set, also searches international patents (EP, PCT, WO)."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "first_name": {
                    "type": "string",
                    "description": "Inventor's first name."
                },
                "last_name": {
                    "type": "string",
                    "description": "Inventor's last name."
                },
                "company": {
                    "type": "string",
                    "description": "Optional assignee/company name to narrow results (useful for common names)."
                },
                "max_results": {
                    "type": "integer",
                    "description": "Max patents to return (default 20, max 100).",
                    "default": 20
                }
            },
            "required": ["first_name", "last_name"]
        }
    },
]


# ------------------------------------------------------------------
# Tool dispatcher
# ------------------------------------------------------------------

def execute_tool(name: str, input_data: dict) -> str:
    """Dispatch a tool call and return its string result."""
    dispatch = {
        "web_search": lambda d: web_search(
            query=d.get("query", ""),
            num_results=d.get("num_results", 10),
        ),
        "enrich_person": lambda d: enrich_person(
            name=d.get("name", ""),
            email=d.get("email"),
            company=d.get("company"),
            location=d.get("location"),
            linkedin_url=d.get("linkedin_url"),
        ),
        "search_court_records": lambda d: search_court_records(
            name=d.get("name", ""),
            state=d.get("state"),
            case_type=d.get("case_type"),
        ),
        "check_sex_offender_registry": lambda d: check_sex_offender_registry(
            first_name=d.get("first_name", ""),
            last_name=d.get("last_name", ""),
            state=d.get("state"),
            city=d.get("city"),
            zip_code=d.get("zip_code"),
        ),
        "search_property_records": lambda d: search_property_records(
            name=d.get("name"),
            address=d.get("address"),
            city=d.get("city"),
            state=d.get("state"),
            zip_code=d.get("zip_code"),
        ),
        "search_sec_edgar": lambda d: search_sec_edgar(
            query=d.get("query", ""),
            form_types=d.get("form_types"),
        ),
        "search_github": lambda d: search_github(
            query=d.get("query", ""),
        ),
        "search_patents": lambda d: search_patents(
            first_name=d.get("first_name", ""),
            last_name=d.get("last_name", ""),
            company=d.get("company"),
            max_results=d.get("max_results", 20),
        ),
    }

    handler = dispatch.get(name)
    if not handler:
        return f"Error: unknown tool '{name}'"

    try:
        return handler(input_data)
    except Exception as exc:
        return f"Tool '{name}' raised an exception: {exc}"
