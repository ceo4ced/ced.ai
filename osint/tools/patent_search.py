"""
Patent search via PatentsView API (USPTO) and optionally EPO OPS.

PatentsView is the official USPTO open data API — no API key required.
Searches U.S. utility, design, and plant patents by inventor name.

API:   https://search.patentsview.org/api/v1/
Key:   None required
Docs:  https://patentsview.org/apis/purpose

For international patents (EP, WO, PCT), the EPO Open Patent Services (OPS) API
is available free after registration:
  https://developers.epo.org
  Env var: EPO_OPS_KEY  (base64-encoded "consumer_key:consumer_secret")
"""

import json
import os
import requests

_PATENTSVIEW_BASE = "https://search.patentsview.org/api/v1"
_EPO_TOKEN_URL = "https://ops.epo.org/3.2/auth/accesstoken"
_EPO_SEARCH_URL = "https://ops.epo.org/3.2/rest-services/published-data/search"
_TIMEOUT = 20


def search_patents(
    first_name: str,
    last_name: str,
    company: str = None,
    max_results: int = 20,
) -> str:
    """
    Search for patents where this person is listed as an inventor.

    Queries PatentsView (USPTO) — free, no API key needed.
    If EPO_OPS_KEY is set, also searches international patents.

    Args:
        first_name:  Inventor first name.
        last_name:   Inventor last name.
        company:     Optional assignee/company to narrow results.
        max_results: Max patents to return (default 20, max 100).
    """
    if not first_name or not last_name:
        return "Error: both first_name and last_name are required."

    max_results = max(1, min(max_results, 100))
    results = {}

    # --- USPTO via PatentsView ---
    us_patents = _search_patentsview(first_name, last_name, company, max_results)
    results["uspto_us_patents"] = us_patents

    # --- EPO OPS (international) if key is set ---
    epo_key = os.environ.get("EPO_OPS_KEY")
    if epo_key:
        intl_patents = _search_epo(first_name, last_name, epo_key)
        results["epo_international_patents"] = intl_patents
    else:
        results["epo_international_patents"] = {
            "note": (
                "EPO international patent search skipped — EPO_OPS_KEY not set. "
                "Register free at https://developers.epo.org to enable."
            )
        }

    return json.dumps(
        {
            "query": {"first_name": first_name, "last_name": last_name, "company": company},
            "results": results,
        },
        indent=2,
    )


# ---------------------------------------------------------------------------
# PatentsView (USPTO) — no auth required
# ---------------------------------------------------------------------------

def _search_patentsview(
    first_name: str, last_name: str, company: str, max_results: int
) -> dict:
    """Search PatentsView for U.S. patents by inventor name."""

    # Build the query — AND conditions on inventor name
    query_conditions = [
        {"inventor_last_name": last_name.lower()},
        {"inventor_first_name": first_name.lower()},
    ]
    if company:
        query_conditions.append({"assignee_organization": company.lower()})

    payload = {
        "q": {"_and": query_conditions},
        "f": [
            "patent_id",
            "patent_title",
            "patent_abstract",
            "patent_date",
            "patent_type",
            "patent_num_claims",
            "assignee_organization",
            "assignee_country",
            "inventor_first_name",
            "inventor_last_name",
            "inventor_city",
            "inventor_state",
            "inventor_country",
            "uspc_sequence",
            "uspc_mainclass_id",
            "uspc_subclass_id",
        ],
        "s": [{"patent_date": "desc"}],
        "o": {"per_page": max_results, "matched_subentities_only": True},
    }

    try:
        resp = requests.post(
            f"{_PATENTSVIEW_BASE}/patent/",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return {"error": f"PatentsView request failed: {exc}"}

    patents_raw = data.get("patents") or []
    total = data.get("total_patent_count", 0)

    if not patents_raw:
        return {
            "total_found": 0,
            "patents": [],
            "note": f"No U.S. patents found for inventor '{first_name} {last_name}'.",
        }

    patents = []
    for p in patents_raw:
        # Collect all matching inventors from the nested list
        inventors = [
            f"{inv.get('inventor_first_name', '')} {inv.get('inventor_last_name', '')}".strip()
            for inv in (p.get("inventors") or [])
        ]
        assignees = list({
            a.get("assignee_organization")
            for a in (p.get("assignees") or [])
            if a.get("assignee_organization")
        })
        uspc_classes = list({
            f"{u.get('uspc_mainclass_id')}/{u.get('uspc_subclass_id')}"
            for u in (p.get("uspcs") or [])
            if u.get("uspc_mainclass_id")
        })

        abstract = p.get("patent_abstract", "")
        if abstract and len(abstract) > 400:
            abstract = abstract[:400] + "..."

        patents.append({
            "patent_number": p.get("patent_id"),
            "title": p.get("patent_title"),
            "grant_date": p.get("patent_date"),
            "patent_type": p.get("patent_type"),
            "abstract": abstract,
            "assignees": assignees,
            "co_inventors": inventors,
            "uspc_classifications": uspc_classes,
            "num_claims": p.get("patent_num_claims"),
            "patent_url": f"https://patents.google.com/patent/US{p.get('patent_id')}",
            "uspto_url": f"https://patft.uspto.gov/netacgi/nph-Parser?patentnumber={p.get('patent_id')}",
        })

    return {
        "total_found": total,
        "returned": len(patents),
        "patents": patents,
    }


# ---------------------------------------------------------------------------
# EPO Open Patent Services — requires free registration
# ---------------------------------------------------------------------------

def _get_epo_token(encoded_key: str) -> str | None:
    """Exchange EPO credentials for a bearer token."""
    try:
        resp = requests.post(
            _EPO_TOKEN_URL,
            data={"grant_type": "client_credentials"},
            headers={"Authorization": f"Basic {encoded_key}",
                     "Content-Type": "application/x-www-form-urlencoded"},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        return resp.json().get("access_token")
    except requests.exceptions.RequestException:
        return None


def _search_epo(first_name: str, last_name: str, encoded_key: str) -> dict:
    """Search EPO OPS for international patents by inventor name."""
    token = _get_epo_token(encoded_key)
    if not token:
        return {"error": "EPO authentication failed — check EPO_OPS_KEY value."}

    # CQL query for inventor name
    cql_query = f'in="{last_name} {first_name}"'
    params = {
        "q": cql_query,
        "Range": "1-25",
    }
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "X-OPS-Range": "1-25",
    }

    try:
        resp = requests.get(
            _EPO_SEARCH_URL,
            params=params,
            headers=headers,
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return {"error": f"EPO OPS request failed: {exc}"}

    ops = data.get("ops:world-patent-data", {})
    search_result = ops.get("ops:biblio-search", {})
    total = search_result.get("@total-result-count", "0")
    entries = search_result.get("ops:search-result", {}).get("ops:publication-reference", [])

    if isinstance(entries, dict):
        entries = [entries]  # Single result — normalize to list

    patents = []
    for entry in entries[:25]:
        doc_id = entry.get("document-id", {})
        patents.append({
            "country": doc_id.get("country", {}).get("$"),
            "doc_number": doc_id.get("doc-number", {}).get("$"),
            "kind": doc_id.get("kind", {}).get("$"),
            "date": doc_id.get("date", {}).get("$"),
            "espacenet_url": (
                f"https://worldwide.espacenet.com/patent/search?q="
                f"{doc_id.get('country', {}).get('$', '')}"
                f"{doc_id.get('doc-number', {}).get('$', '')}"
            ),
        })

    return {
        "total_found": int(total),
        "returned": len(patents),
        "patents": patents,
    }
