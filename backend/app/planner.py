"""The segment planner: the showpiece.

One Gemini call looks at the available signals plus the recent pile and decides
which segments to include and why. The same rule-based logic that we fall back
to on parse failure is also what runs in mock mode (no GEMINI_API_KEY), so the
demo is fully functional without keys and the LLM is a drop-in upgrade.

The contract the planner must honor:
  - opener        -> always included
  - on_your_plate -> only if a calendar signal exists
  - from_your_pile-> only if the pile is non-empty
  - todays_tie_in -> only if a calendar event's topic overlaps a pile topic
  - health_note   -> only if a health signal exists
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Tuple

from .config import get_settings
from .schemas import (
    PlannedSegment,
    Plan,
    SEGMENT_ORDER,
    SegmentInputs,
    SegmentType,
)

_ORDER_INDEX = {t: i for i, t in enumerate(SEGMENT_ORDER)}


def _sorted(plan: Plan) -> Plan:
    """Canonical segment order regardless of how planner/LLM emitted them."""
    plan.segments.sort(key=lambda s: _ORDER_INDEX.get(s.type, 99))
    return plan


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------


def _norm(topic: str) -> str:
    return re.sub(r"\s+", " ", topic or "").strip().lower()


def topic_overlap(
    pile: List[Dict[str, Any]], calendar: List[Dict[str, Any]]
) -> Tuple[List[str], List[str]]:
    """Return (matching pile ids, matching calendar ids) where topics align."""
    pile_by_topic: Dict[str, List[str]] = {}
    for item in pile:
        pile_by_topic.setdefault(_norm(item.get("topic", "")), []).append(item["id"])

    matched_pile: List[str] = []
    matched_cal: List[str] = []
    for event in calendar:
        topic = _norm(event.get("topic", ""))
        if topic and topic in pile_by_topic:
            matched_cal.append(event["id"])
            for pid in pile_by_topic[topic]:
                if pid not in matched_pile:
                    matched_pile.append(pid)
    return matched_pile, matched_cal


# ---------------------------------------------------------------------------
# Deterministic rule-based plan (mock mode + safe fallback)
# ---------------------------------------------------------------------------


def default_plan(pile: List[Dict[str, Any]], signals: Dict[str, Any]) -> Plan:
    calendar = signals.get("calendar") or []
    weather = signals.get("weather")
    health = signals.get("health")

    segments: List[PlannedSegment] = []

    # Opener: always present.
    vibe = "a quick look at your day" if not weather else "weather-aware"
    segments.append(
        PlannedSegment(
            type=SegmentType.opener,
            include=True,
            reason="The opener always anchors the brief with the date and a one-line vibe.",
        )
    )

    # On your plate: only with a calendar signal.
    if calendar:
        segments.append(
            PlannedSegment(
                type=SegmentType.on_your_plate,
                include=True,
                reason="A calendar signal is present, so we digest today's events"
                + (" and add a weather-based nudge." if weather else "."),
                inputs=SegmentInputs(calendar_event_ids=[e["id"] for e in calendar]),
            )
        )

    # Today's tie-in: only when a calendar topic overlaps a pile topic.
    matched_pile, matched_cal = topic_overlap(pile, calendar)
    if matched_pile and matched_cal:
        segments.append(
            PlannedSegment(
                type=SegmentType.todays_tie_in,
                include=True,
                reason="A calendar event topic matches something in the pile, so we"
                " generate a short primer from those saved items.",
                inputs=SegmentInputs(
                    pile_item_ids=matched_pile, calendar_event_ids=matched_cal
                ),
            )
        )

    # From your pile: only if the pile is non-empty. Prefer items not already
    # spent on the tie-in so the brief does not repeat itself.
    if pile:
        fresh = [it["id"] for it in pile if it["id"] not in matched_pile]
        chosen = (fresh or [it["id"] for it in pile])[:2]
        segments.append(
            PlannedSegment(
                type=SegmentType.from_your_pile,
                include=True,
                reason="The pile has fresh saves, so we surface one or two items"
                " related to what you have been reading.",
                inputs=SegmentInputs(pile_item_ids=chosen),
            )
        )

    # Health note: only with a health signal.
    if health:
        segments.append(
            PlannedSegment(
                type=SegmentType.health_note,
                include=True,
                reason="A health signal is present, so we add a soft, non-medical note.",
            )
        )

    return Plan(segments=segments)


# ---------------------------------------------------------------------------
# Gemini-backed plan
# ---------------------------------------------------------------------------

_PLANNER_PROMPT = """You are the segment planner for Curia's Daily Brief, a short \
morning audio show. Given the signals available today and the user's saved-link \
"pile", decide which segments to include and why.

Segment types and their rules (obey strictly):
- "opener": ALWAYS include. Date and a one-line vibe.
- "on_your_plate": include ONLY if a calendar signal is present. Digest of events.
- "from_your_pile": include ONLY if the pile is non-empty. Surface 1 to 2 items.
- "todays_tie_in": include ONLY if a calendar event's topic overlaps a pile item's \
topic. This is the differentiator: a short primer built from the matching pile items.
- "health_note": include ONLY if a health signal is present. Soft and non-medical.

If a segment's required signal is missing, OMIT it (do not emit it with include:false \
padding; just leave it out). Order segments: opener, on_your_plate, from_your_pile, \
todays_tie_in, health_note.

For each included segment provide:
- "type": one of the five types above
- "include": true
- "reason": ONE sentence explaining why this segment was chosen (this is shown to a \
human reviewer, so make the reasoning concrete and specific to the data).
- "inputs": object with "pile_item_ids" (list of pile item id strings used) and \
"calendar_event_ids" (list of calendar event id strings used). Use [] when not applicable.

Return STRICT JSON only, no markdown fences, no commentary:
{"segments": [ ... ]}

AVAILABLE SIGNALS (a key being absent means that signal is OFF today):
%(signals)s

THE PILE:
%(pile)s
"""


def _strip_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        # Drop the opening fence line (``` or ```json) and any trailing fence.
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text)
    return text.strip()


def _gemini_plan(pile: List[Dict[str, Any]], signals: Dict[str, Any]) -> Plan:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)
    prompt = _PLANNER_PROMPT % {
        "signals": json.dumps(signals, indent=2),
        "pile": json.dumps(pile, indent=2),
    }
    resp = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    raw = _strip_fences(resp.text or "")
    data = json.loads(raw)
    plan = Plan.model_validate(data)
    if not plan.segments:
        raise ValueError("planner returned an empty plan")
    return _sorted(plan)


def build_plan(pile: List[Dict[str, Any]], signals: Dict[str, Any]) -> Plan:
    """Build the segment plan, parsing the LLM defensively with a safe fallback."""
    settings = get_settings()
    if not settings.gemini_enabled:
        return _sorted(default_plan(pile, signals))
    try:
        return _gemini_plan(pile, signals)
    except Exception as exc:  # noqa: BLE001 - any failure must degrade gracefully
        print(f"[planner] Gemini plan failed ({exc!r}); using rule-based fallback.")
        return _sorted(default_plan(pile, signals))
