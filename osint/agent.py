"""
OSINT agent — Claude-powered agentic loop that researches a person using public sources.

Model:  claude-opus-4-6 with adaptive thinking
Tools:  web_search, fetch_url, search_sec_edgar, search_github
Output: structured Markdown report
"""

import json
import sys
from datetime import datetime

import anthropic

from tools import TOOL_DEFINITIONS, execute_tool

_MODEL = "claude-opus-4-6"
_MAX_TOKENS = 8192
_MAX_ITERATIONS = 25

_SYSTEM_PROMPT = """\
You are an expert OSINT (Open Source Intelligence) analyst specializing in business due diligence.
Your task is to compile a comprehensive report using ONLY publicly available information obtained
through legal, API-based sources. No scraping. No hacking. No unauthorized access.

## Rules
1. Use only the provided tools — all are legitimate, API-based, legal sources.
2. Clearly distinguish confirmed facts (API return data) from inferences.
3. Cite the source for every significant claim (API name + URL when available).
4. If information conflicts across sources, note the discrepancy — do not guess.
5. If a section yields nothing, write "No public data found via available sources."
6. NEVER fabricate or assume data. Only report what the APIs return.
7. Note when a field requires an API key that isn't set — do not skip silently.

## Research workflow  (gather first, then write)

**Step 1 — Identity anchor**
- `web_search`: name, name + company, name + city
- `enrich_person`: run immediately with all known identifiers — this is your richest source

**Step 2 — Legal & court records**
- `search_court_records`: federal lawsuits, civil judgments
- `check_sex_offender_registry`: NSOPW federal check (always run this)

**Step 3 — Professional & financial**
- `search_sec_edgar`: Form 4, DEF 14A for exec/board roles
- `search_github`: technical profile
- `search_patents`: always run — searches USPTO PatentsView for inventor credits

**Step 4 — Property**
- `search_property_records`: use address from Step 1 if found; or search by name + state

**Step 5 — Supplemental web searches**
- Targeted searches for: news coverage, sports affiliations, family mentions (weddings,
  birth announcements in public records), college/alumni mentions, social media handles

## Output format
Produce a structured Markdown report with EXACTLY these sections.
Leave a section in but write "No public data found" rather than omitting it.

---

# OSINT Report: [Full Name]
**Generated:** [date]  |  **Classification:** Public Sources Only  |  **Legal basis:** Public records & licensed APIs

---

## Executive Summary
(3-5 sentences: who this person is, key findings, confidence level)

## Identity & Background
- **Full name** and any known aliases or maiden names
- **Age / birth year** (if available from PDL or public records)
- **Location** — current city/state
- **Homeowner status** — owns / rents / unknown (from property records)

## Professional Profile
- **Current occupation** and employer
- **Career history** (from PDL enrichment and web sources)
- **LinkedIn headline** (from PDL or web search snippets)
- **Industry**

## Education
- **Colleges / universities attended** (from PDL enrichment)
- Degrees and majors if public
- Graduation years if available

## Social Media & Online Profiles
List each platform with its URL. Sources: PDL enrichment, web search.
- LinkedIn:
- Twitter / X:
- Facebook:
- Instagram:
- GitHub:
- Personal website / blog:
- Other:

## Corporate Affiliations
(SEC EDGAR: executive roles, board seats, insider stock transactions at public companies)

## Technical Presence
(GitHub: bio, company affiliation, top languages, notable repos)

## Patents & Inventions
(PatentsView/USPTO results: patent numbers, titles, grant dates, assignee companies, co-inventors.
 Note total count. If none found, write "No U.S. patents found in USPTO database."
 Include EPO international results if EPO_OPS_KEY was set.)

## Personal Background
*(All data from public sources only — news, public records, social media)*
- **Marital status** — married / single / unknown (cite source)
- **Children** — yes/no/unknown (cite source)
- **Sports affiliations / fan teams** — inferred from social posts or news (cite source)
- **Interests / hobbies** — from PDL interests field or public posts
- **Languages spoken** — from PDL or public bio

## News & Media Coverage
(Articles, press releases, interviews — with URLs. Note dates.)

## Legal Records
### Federal Court Records (CourtListener)
(Lawsuits, judgments, cases as named party — with docket numbers and court)

### Sex Offender Registry (NSOPW)
(Federal check result — match or no match; note any jurisdictions that failed to respond)

### Criminal Records — State Level
*(Note: state-level criminal records require additional paid APIs or manual lookup.
  Checked sources: CourtListener federal only. For state records, use:
  UniCourt API, state court portals, or a licensed background check service.)*

## Property Records
(Homeowner status, property address, assessed value — from ATTOM or ESTATED API.
 Note if API key was not set.)

## Risk Indicators
(Consolidate any red flags: litigation, regulatory issues, inconsistencies between sources,
 negative press, criminal records found)

## Data Sources & API Coverage
List every source queried, key used (yes/no), and whether data was found:
- Brave Search API / DuckDuckGo: [queried / not available]
- People Data Labs (PDL): [found / not found / key not set]
- CourtListener: [found / not found]
- NSOPW: [found / not found]
- Property records (ATTOM/ESTATED): [found / not found / key not set]
- SEC EDGAR: [found / not found]
- GitHub: [found / not found]
- PatentsView (USPTO): [found N patents / not found]
- EPO OPS (international): [found / not found / key not set]

---
*Note on limitations: This report is derived solely from publicly available information
via legal APIs. It does not include private data, non-public databases, or information
behind authentication. Absence of records does not guarantee a clean history.*
"""


def run_osint_agent(target: dict, verbose: bool = True) -> str:
    """
    Run the OSINT research agent and return the final Markdown report.

    Args:
        target: dict with any of: name, company, linkedin_url, email
        verbose: whether to print progress to stderr
    """
    client = anthropic.Anthropic()
    today = datetime.now().strftime("%B %d, %Y")

    target_info = json.dumps(target, indent=2)
    user_message = (
        f"Today is {today}. Research the following person using only publicly available "
        f"information and produce a comprehensive OSINT report.\n\n"
        f"**Target:**\n```json\n{target_info}\n```\n\n"
        f"Be thorough — use multiple tool calls to gather information from web searches, "
        f"SEC EDGAR, and GitHub before writing the report."
    )

    messages = [{"role": "user", "content": user_message}]
    iteration = 0

    def log(msg: str):
        if verbose:
            print(msg, file=sys.stderr, flush=True)

    log(f"\n[osint] Researching: {target.get('name', 'unknown')}")

    while iteration < _MAX_ITERATIONS:
        iteration += 1

        with client.messages.stream(
            model=_MODEL,
            max_tokens=_MAX_TOKENS,
            thinking={"type": "adaptive"},
            system=_SYSTEM_PROMPT,
            tools=TOOL_DEFINITIONS,
            messages=messages,
        ) as stream:
            response = stream.get_final_message()

        stop_reason = response.stop_reason

        if stop_reason == "end_turn":
            log(f"[osint] Research complete after {iteration} iteration(s).")
            for block in response.content:
                if block.type == "text":
                    return block.text
            return "Error: agent finished but produced no text output."

        elif stop_reason == "tool_use":
            # Append full assistant content (including thinking blocks) to messages
            messages.append({
                "role": "assistant",
                "content": _serialize_content(response.content)
            })

            tool_results = []
            for block in response.content:
                if block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input
                    preview = json.dumps(tool_input)
                    log(f"  [{iteration}] {tool_name}({preview[:100]}{'...' if len(preview) > 100 else ''})")

                    result = execute_tool(tool_name, tool_input)

                    # Truncate very large results to avoid blowing the context window
                    if len(result) > 12000:
                        result = result[:12000] + "\n... [result truncated at 12000 chars]"

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result,
                    })

            messages.append({"role": "user", "content": tool_results})

        elif stop_reason == "pause_turn":
            # Server-side tool hit iteration limit — re-send to continue
            messages.append({
                "role": "assistant",
                "content": _serialize_content(response.content)
            })

        else:
            log(f"[osint] Unexpected stop_reason: {stop_reason}")
            break

    return f"Error: agent did not complete within {_MAX_ITERATIONS} iterations."


def _serialize_content(content_blocks) -> list:
    """
    Convert SDK content block objects to plain dicts for the messages array.
    Thinking blocks must be preserved and passed back as-is.
    """
    serialized = []
    for block in content_blocks:
        if block.type == "thinking":
            serialized.append({
                "type": "thinking",
                "thinking": block.thinking,
            })
        elif block.type == "text":
            serialized.append({
                "type": "text",
                "text": block.text,
            })
        elif block.type == "tool_use":
            serialized.append({
                "type": "tool_use",
                "id": block.id,
                "name": block.name,
                "input": block.input,
            })
        # Ignore any other block types
    return serialized
