"""
matcher/match.py — Hybrid matching engine for GrantHunter.

Flow:
1. Semantic search (ChromaDB) for top candidates
2. Rule-based hard filter (eligibility check)
3. Ollama re-ranks and explains why each is a match
"""

import json
import requests

from matcher.store   import search_scholarships
from matcher.profile import profile_to_query

OLLAMA_URL    = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "llama3"

SYSTEM_PROMPT = """You are a scholarship eligibility expert.

Given a student profile and a list of scholarship candidates, your job is to:
1. Confirm which scholarships the student is genuinely eligible for
2. For each eligible scholarship, write ONE sentence explaining why it's a good match
3. Rate match strength: "Strong", "Moderate", or "Partial"

Respond ONLY with valid JSON array in this exact format:
[
  {
    "id": "scholarship id",
    "eligible": true or false,
    "match_strength": "Strong" | "Moderate" | "Partial",
    "reason": "one sentence explanation"
  }
]

Be conservative — only mark eligible=true if the student clearly meets the criteria.
No preamble. No markdown. Just the JSON array.
"""


def _hard_filter(results: list, profile: dict) -> list:
    """
    Rule-based pre-filter to eliminate obviously ineligible scholarships.
    Returns filtered list of (doc, score).
    """
    filtered = []
    user_income     = float(profile.get("income", 9999999))
    user_percentage = float(profile.get("percentage", 0))
    user_category   = profile.get("category", "General").lower()
    user_state      = profile.get("state", "").lower()

    for doc, score in results:
        meta = doc.metadata

        # Income filter
        max_income = float(meta.get("max_income", 9999999))
        if user_income > max_income:
            continue

        # Percentage filter
        min_pct = float(meta.get("min_percentage", 0))
        if user_percentage < min_pct:
            continue

        # Category filter
        sch_category = meta.get("category", "all").lower()
        if sch_category not in ("all", "any", "") and user_category not in sch_category:
            continue

        # State filter
        sch_state = meta.get("state", "all india").lower()
        if sch_state not in ("all india", "all", "any", "") and user_state not in sch_state:
            continue

        filtered.append((doc, score))

    return filtered


def _call_ollama(model: str, profile: dict, candidates: list) -> list:
    """Ask Ollama to re-rank and explain matches."""
    candidate_block = "\n\n".join([
        f"ID: {doc.metadata.get('id', i)}\n"
        f"Title: {doc.metadata.get('title', '')}\n"
        f"Details: {doc.page_content[:400]}"
        for i, (doc, _) in enumerate(candidates)
    ])

    profile_block = (
        f"Course: {profile.get('course', 'N/A')}\n"
        f"Category: {profile.get('category', 'N/A')}\n"
        f"State: {profile.get('state', 'N/A')}\n"
        f"Family Income: ₹{profile.get('income', 'N/A')}/year\n"
        f"Academic Percentage: {profile.get('percentage', 'N/A')}%"
    )

    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user",   "content": f"STUDENT PROFILE:\n{profile_block}\n\nSCHOLARSHIP CANDIDATES:\n{candidate_block}"},
        ],
        "stream": False,
    }

    try:
        resp = requests.post(OLLAMA_URL, json=payload, timeout=90)
        resp.raise_for_status()
        raw = resp.json().get("message", {}).get("content", "").strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        return json.loads(raw.strip())
    except Exception:
        return []


def find_matches(profile: dict, model: str = DEFAULT_MODEL, top_k: int = 15) -> list:
    """
    Full matching pipeline. Returns list of enriched scholarship dicts.
    """
    query   = profile_to_query(profile)
    results = search_scholarships(query, top_k=top_k * 2)

    if not results:
        return []

    # Step 1: Hard filter
    filtered = _hard_filter(results, profile)
    if not filtered:
        return []

    # Limit to top_k for LLM processing
    filtered = filtered[:top_k]

    # Step 2: LLM re-ranking (optional — degrades gracefully if Ollama is down)
    llm_results = {}
    try:
        llm_output = _call_ollama(model, profile, filtered)
        for item in llm_output:
            llm_results[item.get("id")] = item
    except Exception:
        pass  # Fall back to rule-based only

    # Step 3: Build final result list
    matches = []
    for doc, score in filtered:
        meta   = doc.metadata
        sid    = meta.get("id", "")
        llm    = llm_results.get(sid, {})

        # Skip if LLM explicitly marked ineligible
        if llm and not llm.get("eligible", True):
            continue

        matches.append({
            "id":             sid,
            "title":          meta.get("title", "Unknown"),
            "amount":         meta.get("amount", "N/A"),
            "deadline":       meta.get("deadline", "N/A"),
            "url":            meta.get("url", "#"),
            "source_type":    meta.get("source_type", ""),
            "state":          meta.get("state", "All India"),
            "category":       meta.get("category", "All"),
            "score":          round(score, 3),
            "match_strength": llm.get("match_strength", "Moderate"),
            "reason":         llm.get("reason", "Matches your profile criteria."),
            "description":    doc.page_content[:300],
        })

    # Sort: Strong first, then by score
    strength_order = {"Strong": 0, "Moderate": 1, "Partial": 2}
    matches.sort(key=lambda x: (strength_order.get(x["match_strength"], 1), -x["score"]))
    return matches
