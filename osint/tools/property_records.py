"""
Property records via ATTOM Data API.

Returns: homeowner status, property address, assessed value, ownership history,
mortgage data, and property characteristics.

API:     https://api.attomdata.com  (commercial — requires subscription)
Trial:   https://api.developer.attomdata.com  (free trial available)
Env var: ATTOM_API_KEY

Alternative free options:
  - ESTATED API: https://estated.com  (100 free calls/month, ESTATED_API_KEY)
  - County assessor websites (no unified API — state/county specific)

NOTE: Property records are public record in the U.S. This lookup is legal.
The ATTOM API aggregates county assessor data that is freely available
from government sources.
"""

import json
import os
import requests
from urllib.parse import quote

_ATTOM_BASE = "https://api.attomdata.com/propertyapi/v1.0.0"
_ESTATED_BASE = "https://apis.estated.com"
_TIMEOUT = 20


def search_property_records(
    name: str = None,
    address: str = None,
    city: str = None,
    state: str = None,
    zip_code: str = None,
) -> str:
    """
    Search property records for homeownership data.

    Provide at least one of: name, address.
    For name-based search, adding state or city narrows results significantly.

    Args:
        name:     Owner name (person's full name).
        address:  Street address (if known from other research).
        city:     City name.
        state:    2-letter state abbreviation (e.g., 'TX').
        zip_code: ZIP code.
    """
    attom_key = os.environ.get("ATTOM_API_KEY")
    estated_key = os.environ.get("ESTATED_API_KEY")

    if attom_key:
        return _attom_search(name, address, city, state, zip_code, attom_key)
    elif estated_key:
        return _estated_search(address, city, state, zip_code, estated_key)
    else:
        return json.dumps({
            "status": "no_api_key",
            "note": (
                "Property records require a paid API key. Options:\n"
                "  1. ATTOM Data API (most comprehensive): https://api.developer.attomdata.com\n"
                "     Set: export ATTOM_API_KEY=your_key\n"
                "  2. ESTATED API (100 free/month): https://estated.com\n"
                "     Set: export ESTATED_API_KEY=your_key\n"
                "  3. Manual search: https://www.propertyshark.com or county assessor website."
            ),
        }, indent=2)


def _attom_search(
    name: str, address: str, city: str, state: str, zip_code: str, api_key: str
) -> str:
    """Search ATTOM for property records by owner name or address."""
    headers = {
        "apikey": api_key,
        "Accept": "application/json",
    }

    # ATTOM supports address-based lookup and owner-name search
    if address and (city or zip_code):
        # Address-based lookup — most accurate
        params = {
            "address1": address,
            "address2": f"{city or ''} {state or ''} {zip_code or ''}".strip(),
        }
        endpoint = f"{_ATTOM_BASE}/property/detail"
    elif name:
        # Owner name search
        params = {
            "ownerName": name,
            "pageSize": 10,
        }
        if state:
            params["state"] = state
        if city:
            params["city"] = city
        if zip_code:
            params["postalCode"] = zip_code
        endpoint = f"{_ATTOM_BASE}/property/address"
    else:
        return "Error: provide at least a name or an address."

    try:
        resp = requests.get(endpoint, params=params, headers=headers, timeout=_TIMEOUT)
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return f"ATTOM API error: {exc}"

    properties = data.get("property", [])
    if not properties:
        return json.dumps({
            "query": {"name": name, "address": address, "city": city, "state": state},
            "results": [],
            "note": "No property records found.",
        }, indent=2)

    results = []
    for prop in properties[:10]:
        summary = prop.get("summary", {})
        address_info = prop.get("address", {})
        assessment = prop.get("assessment", {})
        owner = prop.get("owner", {})
        sale = prop.get("sale", {})

        results.append({
            "address": {
                "line1": address_info.get("line1"),
                "city": address_info.get("locality"),
                "state": address_info.get("countrySubd"),
                "zip": address_info.get("postal1"),
            },
            "owner_names": [
                owner.get("owner1", {}).get("fullname"),
                owner.get("owner2", {}).get("fullname"),
            ],
            "property_type": summary.get("proptype"),
            "year_built": summary.get("yearbuilt"),
            "bedrooms": summary.get("bedsSum"),
            "bathrooms": summary.get("bathsFullCalc"),
            "sq_ft": summary.get("sqft"),
            "lot_size_acres": summary.get("lotSizeAcres"),
            "assessed_value": assessment.get("assessed", {}).get("assdTtlValue"),
            "market_value": assessment.get("market", {}).get("mktTtlValue"),
            "last_sale_date": sale.get("saleTransDate"),
            "last_sale_price": sale.get("amount", {}).get("saleAmt"),
            "homeowner": True,  # If found in property records, they own/owned it
        })

    return json.dumps({"query": {"name": name}, "results": results}, indent=2)


def _estated_search(
    address: str, city: str, state: str, zip_code: str, api_key: str
) -> str:
    """Search ESTATED for property records by address."""
    if not address:
        return (
            "ESTATED requires a street address. "
            "Obtain the address from other OSINT sources first, then call this tool again."
        )

    street = address
    full_address = f"{street}, {city or ''}, {state or ''} {zip_code or ''}".strip().strip(",")

    try:
        resp = requests.get(
            f"{_ESTATED_BASE}/v4/property/json",
            params={"token": api_key, "street_address": street,
                    "city": city or "", "state": state or "",
                    "zip_code": zip_code or ""},
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
    except requests.exceptions.RequestException as exc:
        return f"ESTATED API error: {exc}"

    prop = data.get("data", {})
    if not prop:
        return json.dumps({"status": "not_found", "address": full_address}, indent=2)

    owner = prop.get("owner", {})
    parcel = prop.get("parcel", {})
    structure = prop.get("structure", {})
    assessment = prop.get("assessments", [{}])[0] if prop.get("assessments") else {}
    sale = prop.get("deeds", [{}])[0] if prop.get("deeds") else {}

    result = {
        "address": full_address,
        "owner_name": owner.get("name"),
        "mailing_address": owner.get("mailing_address", {}).get("formatted_street_address"),
        "homeowner": bool(owner.get("name")),
        "property_type": parcel.get("land_use_description"),
        "year_built": structure.get("year_built"),
        "bedrooms": structure.get("bedrooms_count"),
        "bathrooms": structure.get("full_bath_count"),
        "sq_ft": structure.get("total_area_sq_ft"),
        "lot_sq_ft": parcel.get("lot_size_sq_ft"),
        "assessed_land_value": assessment.get("land_value"),
        "assessed_improvement_value": assessment.get("improvement_value"),
        "last_sale_date": sale.get("document_date"),
        "last_sale_price": sale.get("sale_price"),
    }

    return json.dumps({"status": "found", "data": result}, indent=2)
