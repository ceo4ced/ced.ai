"""
Person enrichment via People Data Labs (PDL) Person Enrich API.

Returns: education history (colleges), employment/occupation, social media
profile links (LinkedIn, Twitter, Facebook, GitHub), location, age range,
interests, and inferred demographics.

API key:  https://www.peopledatalabs.com  (free tier: 100 records)
Env var:  PDL_API_KEY

Docs: https://docs.peopledatalabs.com/docs/person-enrichment-api
"""

import json
import os
import requests

_PDL_ENDPOINT = "https://api.peopledatalabs.com/v5/person/enrich"
_TIMEOUT = 20


def enrich_person(
    name: str,
    email: str = None,
    company: str = None,
    location: str = None,
    linkedin_url: str = None,
) -> str:
    """
    Enrich a person using PDL. Returns education, occupation, social profiles,
    location, interests, and inferred personal attributes.
    """
    api_key = os.environ.get("PDL_API_KEY")
    if not api_key:
        return (
            "PDL_API_KEY not set. Sign up free at https://www.peopledatalabs.com "
            "to get 100 free enrichment credits. Then: export PDL_API_KEY=your_key"
        )

    # Build the params — PDL matches on any combination of identifiers
    params = {"pretty": True, "min_likelihood": 4}  # 0-10 confidence threshold

    # PDL accepts these as top-level params for person matching
    data_payload = {"params": {}}

    if linkedin_url:
        params["profile"] = linkedin_url
    if email:
        params["email"] = email
    if name:
        params["name"] = name
    if company:
        params["company"] = company
    if location:
        params["location"] = location

    headers = {
        "Content-Type": "application/json",
        "X-Api-Key": api_key,
    }

    try:
        resp = requests.get(_PDL_ENDPOINT, params=params, headers=headers, timeout=_TIMEOUT)
    except requests.exceptions.RequestException as exc:
        return f"PDL request error: {exc}"

    if resp.status_code == 404:
        return json.dumps({
            "status": "not_found",
            "note": f"PDL found no record matching '{name}'. Try adding email or company."
        })

    if resp.status_code == 401:
        return "PDL_API_KEY is invalid or expired."

    if resp.status_code == 402:
        return "PDL free credits exhausted. Upgrade at https://www.peopledatalabs.com"

    try:
        data = resp.json()
    except ValueError:
        return f"PDL returned non-JSON response (HTTP {resp.status_code})."

    if not data.get("status") == 200:
        return json.dumps({"status": data.get("status"), "error": data.get("error", {})})

    person = data.get("data", {})

    # Extract the fields we care about
    education = [
        {
            "school": e.get("school", {}).get("name"),
            "degree": e.get("degrees", [None])[0] if e.get("degrees") else None,
            "major": e.get("majors", [None])[0] if e.get("majors") else None,
            "start_year": e.get("start_date", "")[:4] if e.get("start_date") else None,
            "end_year": e.get("end_date", "")[:4] if e.get("end_date") else None,
        }
        for e in person.get("education", [])
    ]

    employment = [
        {
            "company": j.get("company", {}).get("name") if j.get("company") else j.get("org"),
            "title": j.get("title"),
            "start_year": j.get("start_date", "")[:4] if j.get("start_date") else None,
            "end_year": j.get("end_date", "")[:4] if j.get("end_date") else None,
            "current": j.get("is_primary", False),
        }
        for j in person.get("experience", [])
    ]

    # Social profiles — PDL returns these as a list of {network, url} dicts
    profiles = {}
    for p in person.get("profiles", []):
        network = p.get("network", "").lower()
        url = p.get("url") or p.get("username")
        if network and url:
            profiles[network] = url

    result = {
        "full_name": person.get("full_name"),
        "first_name": person.get("first_name"),
        "last_name": person.get("last_name"),
        "gender": person.get("gender"),
        "birth_year": person.get("birth_year"),
        "age_range": f"{person.get('min_age', '?')}-{person.get('max_age', '?')}" if person.get("min_age") else None,
        "location": {
            "city": person.get("location_locality"),
            "region": person.get("location_region"),
            "country": person.get("location_country"),
            "metro_area": person.get("location_metro"),
        },
        "occupation": person.get("job_title"),
        "current_employer": person.get("job_company_name"),
        "industry": person.get("industry"),
        "inferred_salary": person.get("inferred_salary"),
        "education": education,
        "employment_history": employment,
        "social_profiles": profiles,
        "phone_numbers": person.get("phone_numbers", []),
        "emails": person.get("emails", []),
        "interests": person.get("interests", []),
        "skills": person.get("skills", [])[:15] if person.get("skills") else [],
        "languages": person.get("languages", []),
        "likelihood_score": data.get("likelihood"),
    }

    return json.dumps({"status": "found", "data": result}, indent=2)
