"""Per-segment narration script generation.

For each included segment we write the spoken script from that segment's
resolved inputs. With a Gemini key this is one LLM call per segment; without
one, deterministic templates keep the demo fully working. Either way the text
is run through a dash-stripper, because the reviewer flagged em/en dashes as an
LLM tell, and is clamped under Sarvam's per-request character limit.
"""
from __future__ import annotations

from datetime import date
from typing import Any, Dict, List, Optional

from .config import get_settings
from .schemas import Plan, PlannedSegment, ScriptedSegment, SegmentType

# Stay well under Sarvam's 2500-char/request limit (bulbul:v3) with headroom.
MAX_SCRIPT_CHARS = 2000


def _strip_dashes(text: str) -> str:
    """Replace em/en dashes (and the dash-with-spaces idiom) with commas."""
    text = text.replace(" — ", ", ").replace(" – ", ", ")
    text = text.replace("—", ", ").replace("–", ", ")
    return text


def _clamp(text: str) -> str:
    text = text.strip()
    if len(text) <= MAX_SCRIPT_CHARS:
        return text
    # Trim on a sentence boundary where possible.
    cut = text[:MAX_SCRIPT_CHARS]
    last = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: last + 1] if last > 200 else cut).strip()


def _finalize(text: str) -> str:
    return _clamp(_strip_dashes(text))


def _today_phrase() -> str:
    return date.today().strftime("%A, %B %-d")


# ---------------------------------------------------------------------------
# Input resolution
# ---------------------------------------------------------------------------


def _resolve(seg: PlannedSegment, pile, calendar):
    pile_by_id = {it["id"]: it for it in pile}
    cal_by_id = {e["id"]: e for e in calendar}
    items = [pile_by_id[i] for i in seg.inputs.pile_item_ids if i in pile_by_id]
    events = [cal_by_id[i] for i in seg.inputs.calendar_event_ids if i in cal_by_id]
    return items, events


# ---------------------------------------------------------------------------
# Templated scripts (mock mode + fallback)
# ---------------------------------------------------------------------------


def _template_script(
    seg: PlannedSegment,
    host: str,
    pile: List[Dict[str, Any]],
    signals: Dict[str, Any],
) -> str:
    items, events = _resolve(seg, pile, signals.get("calendar") or [])
    weather = signals.get("weather") or {}
    health = signals.get("health") or {}
    today = _today_phrase()

    if seg.type == SegmentType.opener:
        line = f"Good morning, it's {today}. This is your Curia brief, with {host}."
        if weather:
            line += (
                f" Right now it's about {weather.get('temp_c')} degrees and"
                f" {str(weather.get('condition', '')).lower()},"
                f" heading for a high of {weather.get('high_c')}."
            )
        line += " Here is what today looks like."
        return line

    if seg.type == SegmentType.on_your_plate:
        parts = ["On your plate today."]
        for e in events:
            parts.append(f"At {e['start']}, {e['title']}.")
        if weather and weather.get("rain_chance", 0) >= 40:
            parts.append(
                f"There's around a {weather['rain_chance']} percent chance of rain,"
                " so it's worth grabbing a layer and something to keep the rain off."
            )
        return " ".join(parts)

    if seg.type == SegmentType.from_your_pile:
        parts = ["From your pile."]
        for it in items:
            parts.append(
                f"You saved {it['title']} from {it['source']}. {it['summary']}"
            )
        return " ".join(parts)

    if seg.type == SegmentType.todays_tie_in:
        ev = events[0] if events else None
        head = "Here's today's tie-in."
        if ev:
            head += f" You have {ev['title']} at {ev['start']}, and your pile has been on the same wavelength."
        body = []
        for it in items:
            body.append(f"{it['title']}: {it['summary']}")
        tail = "A handy bit of context before you walk in."
        return " ".join([head] + body + [tail])

    if seg.type == SegmentType.health_note:
        sleep = health.get("sleep_hours")
        steps = health.get("steps_yesterday")
        note = "A gentle health note."
        if sleep:
            note += f" You got around {sleep} hours of sleep, so be kind to yourself if the morning starts slow."
        if steps:
            note += f" You moved a fair bit yesterday with about {steps:,} steps, nice work keeping that up."
        note += " No pressure today, just listen to what your body is asking for."
        return note

    return f"This is your {seg.type.value.replace('_', ' ')} segment."


# ---------------------------------------------------------------------------
# Gemini-backed scripts
# ---------------------------------------------------------------------------

_SCRIPT_PROMPT = """You write one segment of Curia's Daily Brief, a short morning \
audio show read aloud by a host named %(host)s. Write ONLY the narration for the \
"%(seg_type)s" segment. This text is spoken by a text-to-speech engine, never shown \
on screen.

Hard constraints:
- Conversational, warm, spoken-aloud tone. Contractions are good.
- Under 1500 characters.
- Do NOT use em-dashes or en-dashes. Use commas or short sentences instead.
- Output the narration text only. No headings, no stage directions, no markdown.
%(extra)s

Why this segment was chosen: %(reason)s

Today is %(today)s.

Data for this segment (JSON):
%(data)s
"""

_EXTRA_BY_TYPE = {
    SegmentType.opener: "- Open with the date and a one-line vibe for the day. Keep it to two or three sentences.",
    SegmentType.on_your_plate: "- Walk through the calendar events naturally. If rain is likely, add a brief outfit or layers nudge.",
    SegmentType.from_your_pile: "- Surface the saved items conversationally, like a friend reminding you what caught your eye.",
    SegmentType.todays_tie_in: "- Give a roughly 60-second primer that connects the calendar event to the saved pile items, so the listener walks in with context.",
    SegmentType.health_note: "- Keep it soft and supportive. No medical claims, no diagnoses, no numeric targets. Just gentle encouragement.",
}


def _gemini_script(
    seg: PlannedSegment,
    host: str,
    pile: List[Dict[str, Any]],
    signals: Dict[str, Any],
) -> str:
    from google import genai
    from google.genai import types

    settings = get_settings()
    client = genai.Client(api_key=settings.gemini_api_key)

    items, events = _resolve(seg, pile, signals.get("calendar") or [])
    data = {
        "pile_items": items,
        "calendar_events": events,
        "weather": signals.get("weather"),
        "health": signals.get("health"),
    }
    prompt = _SCRIPT_PROMPT % {
        "host": host,
        "seg_type": seg.type.value,
        "extra": _EXTRA_BY_TYPE.get(seg.type, ""),
        "reason": seg.reason,
        "today": _today_phrase(),
        "data": __import__("json").dumps(data, indent=2),
    }
    resp = client.models.generate_content(
        model=settings.gemini_model,
        contents=prompt,
        config=types.GenerateContentConfig(temperature=0.8),
    )
    text = (resp.text or "").strip()
    if not text:
        raise ValueError("empty script from Gemini")
    return text


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def generate_scripts(
    plan: Plan,
    pile: List[Dict[str, Any]],
    signals: Dict[str, Any],
    host: str,
) -> List[ScriptedSegment]:
    settings = get_settings()
    out: List[ScriptedSegment] = []
    for seg in plan.segments:
        if not seg.include:
            continue
        if settings.gemini_enabled:
            try:
                text = _gemini_script(seg, host, pile, signals)
            except Exception as exc:  # noqa: BLE001
                print(f"[scripts] Gemini failed for {seg.type.value} ({exc!r}); template.")
                text = _template_script(seg, host, pile, signals)
        else:
            text = _template_script(seg, host, pile, signals)
        out.append(
            ScriptedSegment(
                type=seg.type,
                reason=seg.reason,
                script=_finalize(text),
                inputs=seg.inputs,
            )
        )
    return out
