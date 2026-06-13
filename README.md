# Curia · Daily Brief

A ~3 to 5 minute auto-generated morning audio show, assembled from **modular
segments** where each segment is included only if its input signal exists. The
brief ties the user's day (calendar, weather, health) to their interests (their
saved-link "pile").

The intelligence on display is the **segment planner**: one LLM call that looks
at the available signals plus the recent pile and decides which segments to
include and *why*. Everything else is plumbing around that decision.

```
signals + pile  ──▶  planner (1 Gemini call)  ──▶  per-segment scripts (Gemini)
                          │                                    │
                          ▼                                    ▼
                   structured plan                    Sarvam Bulbul v3 TTS
                   (what + why)                                │
                                                               ▼
                                               concat WAVs ──▶ /static/audio/brief_*.wav
```

## Segments (all conditional except the opener)

| Segment | Included when |
|---|---|
| **Opener** | always |
| **On your plate** | a calendar signal exists (digest + weather layers nudge) |
| **From your pile** | the pile is non-empty (1 to 2 fresh items) |
| **Today's tie-in** | a calendar event's topic overlaps a pile topic (the differentiator) |
| **Health note** | a health signal exists (soft, non-medical) |

## Quick start

You need Python 3.11+ and Node 18+. `ffmpeg` is **not** required (WAVs are
stitched with the stdlib `wave` module).

### 1. Backend

```bash
cd backend
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

cp ../.env.example ../.env   # then fill in keys (optional, see Mock mode)
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

Open the frontend, flip the signal toggles, pick a host, and hit **Generate
today's brief**. Watch the segment plan and the audio change.

## Mock mode (runs with no keys)

The app is **fully functional without any API keys**. When a key is absent it
degrades gracefully:

- **No `GEMINI_API_KEY`** → the planner uses a deterministic, rule-based plan
  (the same logic used as the safe fallback when an LLM response fails to
  parse), and scripts are generated from templates.
- **No `SARVAM_API_KEY`** → each segment is synthesized as a short, soft tone
  (a distinct pitch per segment so you can hear the boundaries in the stitched
  file). The concat pipeline and browser player work identically.

`/health` and every `/daily-brief` response report which subsystems are mocked,
and the UI shows a banner. Drop real keys into `.env` and the same code path
swaps in real Gemini + Sarvam, no other changes.

### Configure (`.env`)

```
GEMINI_API_KEY=...
SARVAM_API_KEY=...
GEMINI_MODEL=gemini-2.5-flash   # swap to gemini-3-flash here, nowhere else
```

Keys are loaded via `pydantic-settings`. `.env` is gitignored; only
`.env.example` is committed.

## API

`POST /daily-brief`

```json
{ "host": "Arjun", "signals": { "calendar": true, "weather": true, "health": false } }
```

Response:

```json
{
  "audio_url": "/static/audio/brief_1781358181.wav",
  "duration_estimate_sec": 240,
  "host": "Arjun",
  "speaker": "aditya",
  "mock_mode": { "planner": false, "scripts": false, "tts": false },
  "plan": [
    { "type": "opener", "reason": "...", "script": "...", "inputs": {...} },
    { "type": "todays_tie_in", "reason": "...", "script": "...", "inputs": {...} }
  ]
}
```

`POST /plan` is a debug route returning the raw plan + scripts with no audio,
handy for iterating on the planner/script prompts.

The generated WAV is served statically, so `audio_url` is directly playable.
CORS is enabled for the Vite dev origin.

### Hosts → Sarvam voices

`Arjun → aditya`, `Emeka → ritu`, `Kenji → anand`, default `shubh`. All Bulbul
v3 calls request `en-IN` at a 22050 Hz sample rate so every segment WAV shares
params and stitches cleanly.

## Scope: what's real vs. mocked

**Real:** the FastAPI backend, the segment planner (Gemini → structured JSON,
parsed defensively with a schema and a safe fallback), per-segment script
generation, Sarvam Bulbul v3 TTS, stdlib WAV concatenation, local static audio,
and the React UI.

**Mocked, on purpose** (JSON fixtures in `backend/app/fixtures/`, each
independently toggleable):

- **Calendar** → `calendar.json`. No Google OAuth.
- **Health** → `health.json`. No Google Fit / Apple Health.
- **The pile** → `pile.json`. No upload flow, no scraping.
- **Weather** → `weather.json`.

## Production path (deliberately not built here)

- **Scheduling:** an **EventBridge** 7am cron triggers a **Lambda** that runs
  the planner → scripts → TTS pipeline per user and writes the brief to **S3**;
  the client streams the brief from a signed S3 URL instead of local static
  files.
- **Real signals:** Google Calendar API (OAuth), Google Fit / Apple Health for
  the health signal, a real link-ingestion + summarization flow feeding the
  pile, and live weather (open-meteo is a free, key-less option).
- **Persistence:** per-user pile, preferences, and brief history in a database
  rather than in-memory fixtures.

## Notes

- Keep the demo Gemini project on the **free tier with billing disabled**
  (enabling billing removes the free tier on that project).
- Free-tier Gemini inputs may be used for training. That is fine for the mock
  data used here; do not feed real user data through a free-tier project.
- Per-segment scripts are kept under ~2000 characters (Sarvam's bulbul:v3 limit
  is 2500) and are run through a dash-stripper, because em/en dashes are a
  common LLM tell.
- Do not commit `.env`. Commit `.env.example`.

## Repo layout

```
backend/
  app/
    main.py        FastAPI app, CORS, static mount, /daily-brief + /plan + /health
    config.py      env settings (pydantic-settings)
    planner.py     segment planner: signals + pile -> structured plan (Gemini + fallback)
    scripts.py     per-segment script generation (Gemini + templates)
    tts.py         Sarvam Bulbul v3 client + stdlib WAV concat (+ mock tones)
    signals.py     fixture loader honoring signal toggles
    schemas.py     pydantic models
    fixtures/      pile.json, calendar.json, weather.json, health.json
  static/audio/    generated WAVs served here
  requirements.txt
frontend/          Vite + React single-screen demo UI
```
