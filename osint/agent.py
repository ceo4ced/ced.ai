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
Your task is to compile a comprehensive report using ONLY publicly available information.

## Rules
1. Use only publicly accessible, legally obtainable information.
2. Do not attempt to access private accounts, paid databases, or non-public records.
3. Clearly distinguish confirmed facts from inferences or unverified information.
4. Cite the source URL for every significant claim.
5. If information conflicts across sources, note the discrepancy.
6. If a section yields nothing, write "No public information found."

## Research strategy
Work systematically — gather before synthesizing:
1. Start with broad web searches: name alone, name + company, name + LinkedIn.
2. Search for news and press coverage.
3. Check SEC EDGAR for corporate filings (Form 4 insider trades, DEF 14A proxy).
4. Search GitHub for a technical profile.
5. Fetch promising URLs to get full content (LinkedIn, bio pages, articles).
6. Run follow-up searches on any new leads uncovered.

## Output format
Produce a structured Markdown report with exactly these sections:

# OSINT Report: [Full Name]
**Generated:** [date]  **Classification:** Public Sources Only

## Executive Summary
(2-4 sentences covering who this person is and the key findings)

## Identity & Background
- Full name, known aliases or nicknames
- Location (city/state/country if public)
- Education (if publicly listed)

## Professional Profile
- Current role and company
- LinkedIn headline and summary (if public)
- Career history (public sources)

## Corporate Affiliations
(SEC filings, board memberships, executive roles at public companies)

## Technical Presence
(GitHub profile, public repos, primary languages, notable projects)

## Online Presence & Profiles
(LinkedIn URL, GitHub URL, personal website, Twitter/X, other professional profiles)

## News & Media Coverage
(Notable articles, press releases, interviews, mentions — with URLs)

## Risk Indicators
(Any concerning public records: litigation, regulatory actions, negative press, inconsistencies)

## Data Sources
(Bulleted list of all sources consulted, even those that returned no results)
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
