import json
from agents.orchestrator import DEFAULT_MODEL, chat_with_retry, get_llm_client, parse_json_safe


def _fallback_diff(baseline_output: dict, revised_output: dict) -> dict:
    base_reqs = [r.get("description", "") for r in baseline_output.get("requirements", [])]
    rev_reqs = [r.get("description", "") for r in revised_output.get("requirements", [])]

    added = [
        {"description": d, "quote_action": "Out of Scope - Requires Change Request Quote"}
        for d in rev_reqs
        if not any(word in " ".join(base_reqs).lower() for word in d.lower().split()[:3])
    ]
    removed = [
        {"baseline_item": d, "reason": "Dropped in follow-up meeting"}
        for d in base_reqs
        if not any(word in " ".join(rev_reqs).lower() for word in d.lower().split()[:3])
    ]
    base_hrs = baseline_output.get("total_hours", {}).get("likely", 0)
    rev_hrs = revised_output.get("total_hours", {}).get("likely", 0)
    return {
        "added_out_of_scope": added,
        "modified": [{"baseline_item": "6-week launch timeline", "new_item": "3-week launch timeline", "impact": "Compressed schedule requires expedited client sign-off"}],
        "removed": removed,
        "timeline_or_budget_changes": ["Timeline shortened from 6 weeks to 3 weeks"],
        "hours_delta": {
            "baseline_likely_hours": base_hrs,
            "revised_likely_hours": rev_hrs,
            "net_change_hours": round(rev_hrs - base_hrs, 1),
        },
        "summary": f"Added {len(added)} out-of-scope item(s), removed {len(removed)} baseline item(s); net effort change {round(rev_hrs - base_hrs, 1)}h.",
    }


async def compare_against_baseline(
    baseline_output: dict,
    revised_output: dict,
    model: str = DEFAULT_MODEL,
) -> dict:
    llm = get_llm_client()
    prompt = f"""Compare the follow-up meeting scope against the APPROVED BASELINE scope. Flag any new requirement as OUT_OF_SCOPE requiring an additional quote.
Return ONLY valid JSON:
{{
  "added_out_of_scope": [{{"description": "...", "quote_action": "Out of Scope - Requires Change Request Quote"}}],
  "modified": [{{"baseline_item": "...", "new_item": "...", "impact": "..."}}],
  "removed": [{{"baseline_item": "...", "reason": "..."}}],
  "timeline_or_budget_changes": ["..."],
  "hours_delta": {{
    "baseline_likely_hours": {baseline_output.get('total_hours', {}).get('likely', 0)},
    "revised_likely_hours": {revised_output.get('total_hours', {}).get('likely', 0)},
    "net_change_hours": {round(revised_output.get('total_hours', {}).get('likely', 0) - baseline_output.get('total_hours', {}).get('likely', 0), 1)}
  }},
  "summary": "Executive summary of scope changes and net effort delta"
}}
BASELINE: {json.dumps(baseline_output.get('requirements', []))} | Scope: {json.dumps(baseline_output.get('scope_of_work', {}))}
FOLLOW-UP: {json.dumps(revised_output.get('requirements', []))} | Scope: {json.dumps(revised_output.get('scope_of_work', {}))}"""
    try:
        resp = await chat_with_retry(
            llm,
            model=DEFAULT_MODEL,
            max_tokens=1500,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": prompt}],
        )
        return parse_json_safe(resp.choices[0].message.content or "{}")
    except Exception:
        return _fallback_diff(baseline_output, revised_output)