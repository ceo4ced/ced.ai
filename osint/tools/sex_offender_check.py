"""
National Sex Offender Public Website (NSOPW) API.

Searches the federal NSOPW system, which aggregates sex offender registries
from all 50 states, D.C., U.S. territories, and tribal jurisdictions.

API:    https://www.nsopw.gov/en-US/Home/Terms (federal government, public)
Key:    None required — this is a free government API.
Docs:   https://www.nsopw.gov/api

IMPORTANT: This data is provided by state/territory registries. Absence of
a result does NOT guarantee the person has no record — registration requirements
vary by state and offense type. Always verify through the appropriate state
registry for definitive results.
"""

import json
import requests

_NSOPW_ENDPOINT = "https://www.nsopw.gov/api/2.1/search/community"
_TIMEOUT = 20


def check_sex_offender_registry(
    first_name: str,
    last_name: str,
    state: str = None,
    city: str = None,
    zip_code: str = None,
) -> str:
    """
    Search the NSOPW federal sex offender registry.

    Args:
        first_name: First name of the person.
        last_name:  Last name of the person.
        state:      Optional 2-letter state abbreviation to search (e.g., 'TX').
                    Searches all jurisdictions if omitted.
        city:       Optional city name.
        zip_code:   Optional ZIP code.
    """
    if not first_name or not last_name:
        return "Error: both first_name and last_name are required."

    params = {
        "firstName": first_name.strip(),
        "lastName": last_name.strip(),
        "format": "json",
    }
    if state:
        params["jurisdictions"] = state.upper()
    if city:
        params["city"] = city.strip()
    if zip_code:
        params["zip"] = zip_code.strip()

    headers = {
        "User-Agent": "ced.ai OSINT Research contact@ced.ai",
        "Accept": "application/json",
    }

    try:
        resp = requests.get(_NSOPW_ENDPOINT, params=params, headers=headers, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.Timeout:
        return "Error: NSOPW request timed out."
    except requests.exceptions.RequestException as exc:
        return f"NSOPW request error: {exc}"
    except ValueError:
        return "NSOPW returned non-JSON response."

    # NSOPW response structure: { "jurisdictionFailed": [], "results": { "stateCode": [...] } }
    results_by_state = data.get("results", {})
    failed = data.get("jurisdictionFailed", [])

    if not results_by_state:
        return json.dumps({
            "query": {"first_name": first_name, "last_name": last_name, "state": state},
            "matches": [],
            "jurisdictions_searched": data.get("jurisdictionCount", "unknown"),
            "jurisdictions_failed": failed,
            "note": (
                "No matches found in the NSOPW registry. "
                "Jurisdictions that failed to respond may not have been checked."
                if not failed else
                f"No matches found. Note: {len(failed)} jurisdiction(s) failed to respond."
            ),
        }, indent=2)

    # Flatten matches across all states
    matches = []
    for state_code, offenders in results_by_state.items():
        for offender in (offenders if isinstance(offenders, list) else []):
            matches.append({
                "jurisdiction": state_code,
                "offender_id": offender.get("offenderId"),
                "first_name": offender.get("firstName"),
                "last_name": offender.get("lastName"),
                "dob": offender.get("dob"),
                "address": offender.get("primaryAddress"),
                "registry_url": offender.get("registrantUrl"),
            })

    return json.dumps({
        "query": {"first_name": first_name, "last_name": last_name, "state": state},
        "matches_found": len(matches),
        "matches": matches,
        "jurisdictions_failed": failed,
        "note": (
            f"Found {len(matches)} potential match(es). Verify through the linked state registry."
            if matches else "No matches found."
        ),
    }, indent=2)
