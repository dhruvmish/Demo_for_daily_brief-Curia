"""Pydantic models shared across the pipeline: request, plan, response."""
from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Segment vocabulary
# ---------------------------------------------------------------------------


class SegmentType(str, Enum):
    opener = "opener"
    on_your_plate = "on_your_plate"
    from_your_pile = "from_your_pile"
    todays_tie_in = "todays_tie_in"
    health_note = "health_note"


SEGMENT_ORDER = [
    SegmentType.opener,
    SegmentType.on_your_plate,
    SegmentType.from_your_pile,
    SegmentType.todays_tie_in,
    SegmentType.health_note,
]


# ---------------------------------------------------------------------------
# Request
# ---------------------------------------------------------------------------


class Signals(BaseModel):
    calendar: bool = True
    weather: bool = True
    health: bool = False


class DailyBriefRequest(BaseModel):
    host: str = "Arjun"
    signals: Signals = Field(default_factory=Signals)


# ---------------------------------------------------------------------------
# Planner output
# ---------------------------------------------------------------------------


class SegmentInputs(BaseModel):
    pile_item_ids: List[str] = Field(default_factory=list)
    calendar_event_ids: List[str] = Field(default_factory=list)


class PlannedSegment(BaseModel):
    type: SegmentType
    include: bool = True
    reason: str = ""
    inputs: SegmentInputs = Field(default_factory=SegmentInputs)


class Plan(BaseModel):
    segments: List[PlannedSegment] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Final response
# ---------------------------------------------------------------------------


class ScriptedSegment(BaseModel):
    type: SegmentType
    reason: str
    script: str
    inputs: SegmentInputs = Field(default_factory=SegmentInputs)


class DailyBriefResponse(BaseModel):
    audio_url: str
    duration_estimate_sec: int
    host: str
    speaker: str
    mock_mode: Dict[str, bool]
    plan: List[ScriptedSegment]
