"""FastAPI app: CORS, static audio mount, and the /daily-brief pipeline route."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .planner import build_plan
from .schemas import (
    DailyBriefRequest,
    DailyBriefResponse,
    ScriptedSegment,
)
from .scripts import generate_scripts
from .signals import load_active_signals, load_pile
from .tts import AUDIO_DIR, speaker_for_host, synthesize_brief

settings = get_settings()
app = FastAPI(title="Curia Daily Brief")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

AUDIO_DIR.mkdir(parents=True, exist_ok=True)
app.mount(
    "/static",
    StaticFiles(directory=str(Path(__file__).parent.parent / "static")),
    name="static",
)


def _mock_mode() -> dict:
    return {
        "planner": not settings.gemini_enabled,
        "scripts": not settings.gemini_enabled,
        "tts": not settings.sarvam_enabled,
    }


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "mock_mode": _mock_mode()}


@app.post("/plan")
def debug_plan(req: DailyBriefRequest) -> dict:
    """Debug route: planner + scripts, no audio. Handy for iterating on prompts."""
    pile = load_pile()
    signals = load_active_signals(req.signals)
    plan = build_plan(pile, signals)
    scripted = generate_scripts(plan, pile, signals, req.host)
    return {
        "mock_mode": _mock_mode(),
        "raw_plan": plan.model_dump(mode="json"),
        "scripts": [s.model_dump(mode="json") for s in scripted],
    }


@app.post("/daily-brief", response_model=DailyBriefResponse)
def daily_brief(req: DailyBriefRequest) -> DailyBriefResponse:
    pile = load_pile()
    signals = load_active_signals(req.signals)

    plan = build_plan(pile, signals)
    scripted: list[ScriptedSegment] = generate_scripts(plan, pile, signals, req.host)
    audio_url, duration = synthesize_brief(scripted, req.host)

    return DailyBriefResponse(
        audio_url=audio_url,
        duration_estimate_sec=duration,
        host=req.host,
        speaker=speaker_for_host(req.host),
        mock_mode=_mock_mode(),
        plan=scripted,
    )
