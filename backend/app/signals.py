"""Load the mock signal fixtures, honoring which signals are toggled on.

Each fixture is independently toggleable so the demo can show segments
appearing and disappearing. The pile is always loaded (it is the user's
standing interest graph, not a daily signal).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from .schemas import Signals

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _load(name: str) -> Any:
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_pile() -> List[Dict[str, Any]]:
    return _load("pile.json")


def load_active_signals(signals: Signals) -> Dict[str, Any]:
    """Return only the signal payloads whose toggle is on.

    A signal that is toggled off is simply absent from the returned dict, which
    is exactly what the planner reads to decide a segment must be omitted.
    """
    active: Dict[str, Any] = {}
    if signals.calendar:
        active["calendar"] = _load("calendar.json")
    if signals.weather:
        active["weather"] = _load("weather.json")
    if signals.health:
        active["health"] = _load("health.json")
    return active
