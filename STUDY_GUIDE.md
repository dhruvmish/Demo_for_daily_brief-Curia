# Curia · Daily Brief — Complete Study Guide

> Read this end to end once, slowly. By the end you will be able to walk a
> recruiter through the whole feature, explain every file, defend every design
> decision, and answer the follow-up questions they are likely to throw at you.
>
> The guide is deliberately written in plain language. Where a technical word
> shows up for the first time, it is explained right there, and again in the
> Glossary at the bottom.

---

## 0. How to use this document

- **Sections 1–6** give you the story and the mental model. This is what you
  *say out loud* to the recruiter.
- **Section 7** is the line-by-line code walkthrough. This is what you study so
  that when they point at a file you can explain it.
- **Sections 8–10** are the "thinking like a product engineer" parts: diagrams,
  why each decision was made, and how it slots into the real product.
- **Section 11** is the mock interview: every question they can ask, with a
  strong answer you can deliver in your own words.
- **Section 12** is the click-by-click demo script.

Do not memorize sentences word for word. Understand the *why* so you can answer
in your own voice. Recruiters can tell the difference instantly.

---

## 1. The 30-second pitch (anchor everything to this)

> "Curia turns the links you save into AI-narrated audio shows. I built the
> **Daily Brief**: one short morning show, around three to five minutes, that is
> assembled from modular segments. Each segment only appears if the data it
> needs exists. The clever part is the **segment planner**: a single AI call
> that looks at your day, your calendar, weather, health, and the links you have
> been saving, and decides which segments to include and *why*. Then each chosen
> segment gets its own narration script written by AI, gets turned into speech,
> and all the pieces are stitched into one audio file you press play on."

If you can say that naturally and then point at the screen, you have already won
half the conversation.

---

## 2. What problem does this actually solve?

People save links they never read. They also wake up and check five different
apps: calendar, weather, a health tracker, their reading list. The Daily Brief
**collapses all of that into one thing you listen to while making coffee**, and
it connects the two halves of your life that normally never talk to each other:

- **Your day** (calendar, weather, health) — time-sensitive, changes daily.
- **Your interests** (the pile of saved links) — slow-moving, who you are.

The standout moment is when those two overlap. If you have a 2pm meeting tagged
"RNA biology" *and* you have been saving RNA articles, the brief generates a
60-second primer from your own saved links so you walk into that meeting warmed
up. That is the **"Today's tie-in"** segment, and it is the feature's signature.

---

## 3. The big picture — one diagram

```
        ┌──────────────────────────── FRONTEND (React) ────────────────────────────┐
        │  Toggles: [Calendar] [Weather] [Health]    Host: (Kenji/Arjun/Emeka)      │
        │  [ Generate today's brief ]                                               │
        └───────────────────────────────────┬──────────────────────────────────────┘
                                             │  POST /daily-brief
                                             │  { host, signals: {calendar, weather, health} }
                                             ▼
        ┌──────────────────────────── BACKEND (FastAPI) ───────────────────────────┐
        │                                                                          │
        │   1. LOAD SIGNALS        signals.py    reads the JSON fixtures that are   │
        │      + PILE                              toggled ON  (+ always the pile)   │
        │            │                                                              │
        │            ▼                                                              │
        │   2. PLAN          planner.py    ONE Gemini call  ──►  structured plan:   │
        │      (the showpiece)             "include these segments, here is why"    │
        │            │                                                              │
        │            ▼                                                              │
        │   3. SCRIPT        scripts.py    ONE Gemini call PER chosen segment  ──►  │
        │                                  the spoken narration for that segment    │
        │            │                                                              │
        │            ▼                                                              │
        │   4. SPEAK         tts.py        ONE Sarvam call PER segment  ──►  a WAV   │
        │            │                     audio clip per segment                   │
        │            ▼                                                              │
        │   5. STITCH        tts.py        glue the clips into one brief_<time>.wav │
        │            │                     saved in static/audio/                   │
        │            ▼                                                              │
        │   6. RESPOND       main.py       return { audio_url, plan[], ... }        │
        └───────────────────────────────────┬──────────────────────────────────────┘
                                             │  JSON response
                                             ▼
        ┌──────────────────────────── FRONTEND renders ────────────────────────────┐
        │  <audio> player pointed at audio_url                                      │
        │  One card per segment showing its TYPE, the planner's REASON, the SCRIPT  │
        └──────────────────────────────────────────────────────────────────────────┘
```

Keep this diagram in your head. Every question maps to one of these six steps.

**Plain-English word bank for this diagram:**

- **Frontend** = the web page the user sees and clicks (built with React).
- **Backend** = the program running on a server that does the real work (built
  with FastAPI, in Python).
- **Endpoint** = a single URL on the backend you can send a request to.
  `/daily-brief` is our main endpoint.
- **POST request** = the frontend sending data *to* the backend and asking it to
  do something (as opposed to a GET, which just fetches).
- **JSON** = the simple text format both sides use to exchange data. Looks like
  `{ "key": "value" }`.
- **LLM / Gemini** = the AI model (Google's Gemini) that reads text and writes
  text. We use it twice: to plan, and to write scripts.
- **TTS / Sarvam** = "text to speech." Sarvam's Bulbul v3 model turns our script
  text into a human-sounding voice recording.
- **WAV** = an uncompressed audio file format (like an MP3 but raw). We use it
  because it is trivially easy to glue WAVs together.

---

## 4. Where do the "sources" come from? (this question *will* be asked)

The scripts are written from two kinds of inputs. Be crystal clear on this,
because "where does the data come from?" is the most common question.

### A. The four **signals** (about your day)

| Signal | What it is | In this demo | In production |
|---|---|---|---|
| Calendar | today's events | `fixtures/calendar.json` | Google Calendar API |
| Weather | today's forecast | `fixtures/weather.json` | open-meteo (free) or a paid API |
| Health | sleep/steps/heart rate | `fixtures/health.json` | Google Fit / Apple Health |
| Pile | your saved links | `fixtures/pile.json` | Curia's real saved-links database |

> **A fixture** is just a small file with fake-but-realistic data, used so we can
> build and demo the feature without wiring up real Google/Apple logins. Each
> fixture can be toggled on or off in the UI, which is how we show segments
> appearing and disappearing.

### B. The **pile** (about your interests)

The pile is the list of links the user saved. Each item looks like this:

```json
{
  "id": "pile_rna_isoforms",
  "title": "Why RNA isoforms are biology's hidden vocabulary",
  "url": "https://www.linkedin.com/...",
  "source": "LinkedIn",
  "topic": "RNA biology",
  "summary": "A long-form post on how a single gene encodes many RNA isoforms..."
}
```

Two fields do the heavy lifting:

- **`topic`** is how we detect overlap with calendar events. The calendar event
  "RNA biology literature review" has `topic: "RNA biology"`, and the pile item
  above has `topic: "RNA biology"`. Same topic → the tie-in fires.
- **`summary`** is what the AI actually narrates from. We do **not** re-scrape
  or re-read the original web page at brief time. The summary was (in a real
  system) produced once when the link was saved, and we reuse it. This is a
  deliberate, important decision — see Section 9.

**So when a recruiter asks "how does it get the sources for the scripts?":**
> "The scripts are written from two things: the day's signals, which in the demo
> are JSON fixtures standing in for Calendar, Weather and Health, and the user's
> pile of saved links, where each link already carries a title, source, topic and
> a one-line summary. The AI writes the narration from those summaries plus the
> signal data. It does not browse the web live at generation time, which keeps it
> fast and cheap. In production the fixtures get swapped for the real Calendar,
> Fit and weather integrations, and the pile comes from Curia's own database."

---

## 5. The two AI calls, explained simply

This is the heart of the whole thing. There are **two distinct uses of the AI**,
and confusing them is the #1 way to look like you do not understand your own
project. Keep them separate in your head.

### Call type 1 — The Planner (runs **once** per brief)

- **Input:** the toggled-on signals + the whole pile.
- **Job:** *decide* which segments to include and explain why. It does **not**
  write any narration.
- **Output:** a small, strict JSON object — a list of segments, each with a
  `type`, a one-sentence `reason`, and which pile items / calendar events it
  should use.

Think of the planner as the **editor** of the show who writes the running order
and a one-line note next to each item.

### Call type 2 — The Scriptwriter (runs **once per chosen segment**)

- **Input:** one segment's resolved data (the actual pile items and events the
  planner picked for it) + weather/health context.
- **Job:** *write* the spoken narration for that one segment.
- **Output:** plain narration text, ready to be read aloud.

Think of the scriptwriter as the **writer** who takes the editor's note and
turns it into the words the host actually says.

So a brief with 5 segments makes **1 planner call + 5 script calls + 5 speech
calls = 11 API calls total**. That is why a full real generation takes about 100
seconds. (See Section 9 for how production fixes the speed.)

---

## 6. The pipeline, stage by stage (follow the data)

Let us trace one real request with everything toggled on.

1. **Frontend sends:** `{ "host": "Arjun", "signals": { "calendar": true,
   "weather": true, "health": true } }`

2. **Load (signals.py):** the backend reads `calendar.json`, `weather.json`,
   `health.json` (all on), and always `pile.json`. It builds a dictionary like
   `{ "calendar": [...], "weather": {...}, "health": {...} }`. If a signal were
   off, its key would simply be missing from this dictionary.

3. **Plan (planner.py):** the planner sends the signals + pile to Gemini and gets
   back something like:
   ```
   opener         — always
   on_your_plate  — calendar is present
   from_your_pile — pile has items
   todays_tie_in  — "RNA biology" event matches "RNA biology" pile item
   health_note    — health is present
   ```
   Each with a one-sentence reason and a list of the IDs it should use.

4. **Script (scripts.py):** for each of those 5 segments, the backend looks up
   the actual data behind the IDs (this is called "resolving"), and asks Gemini
   to write the narration. The tie-in segment gets the RNA event + the RNA pile
   item, so its script literally references your saved RNA article.

5. **Speak (tts.py):** each script string is sent to Sarvam, which returns a
   voice recording of that segment as a WAV (delivered base64-encoded, which we
   decode back into raw audio bytes).

6. **Stitch (tts.py):** the 5 WAVs are written one after another into a single
   `brief_<timestamp>.wav` saved in `static/audio/`. Because every clip is the
   same format (mono, 16-bit, 22050 Hz), gluing them is just appending the audio
   frames in order.

7. **Respond (main.py):** the backend returns
   `{ audio_url, duration_estimate_sec, host, speaker, mock_mode, plan[] }`. The
   frontend points an `<audio>` player at `audio_url` and renders one card per
   segment.

---

## 7. Line-by-line code walkthrough

The backend has **seven** Python files. We go through each one in the order it
makes sense to learn them, not alphabetically. For each, you get: what the file
is for, then a walk through every meaningful line.

> Tip for the interview: you do not need to recite line numbers. You need to be
> able to say, for any file, "this file's job is X, and the key idea is Y."

### 7.1 `config.py` — where settings and secret keys live

**Job:** load configuration (especially the secret API keys) from a `.env` file,
and expose simple flags for "do we have a Gemini key?" and "do we have a Sarvam
key?".

```python
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
```
- `lru_cache` is a tool that **remembers** the result of a function so it only
  runs once. We use it so settings are read from disk a single time, not on
  every request.
- `Path` is Python's way of handling file paths cleanly.
- `pydantic_settings` is a small library that reads environment variables and
  `.env` files into a typed Python object. "Typed" means each setting has a
  declared type (string, etc.) and gets validated.

```python
_REPO_ROOT_ENV = Path(__file__).resolve().parent.parent.parent / ".env"
```
- This computes the absolute path to the `.env` file at the project root.
  `__file__` is "this file" (`backend/app/config.py`); going up three parents
  (`app` → `backend` → repo root) and adding `/.env` lands on the real file.
- **Why it matters / why it's here:** originally the app only looked for `.env`
  in whatever folder it was launched from. If you started the server from a
  different folder, it silently found no keys and ran in mock mode. Pinning the
  absolute path fixed that. This is a real bug I caught and fixed — good thing to
  mention as "I made it robust to where it's launched from."

```python
class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(_REPO_ROOT_ENV, ".env"), env_file_encoding="utf-8", extra="ignore"
    )
```
- `Settings` is the object that holds all config. `BaseSettings` gives it the
  superpower of auto-filling its fields from environment variables / `.env`.
- `env_file=(_REPO_ROOT_ENV, ".env")` says "look in the repo-root `.env` first,
  then a local `.env`." `extra="ignore"` means "if the `.env` has extra lines we
  do not recognize, do not crash."

```python
    gemini_api_key: str = ""
    sarvam_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    frontend_origin: str = "http://localhost:5173"
    speech_sample_rate: str = "22050"
```
- These are the actual settings, each with a default. If the `.env` provides a
  value, it overrides the default. Empty string default for the keys is what lets
  the app run keyless (mock mode).
- `gemini_model` is kept here on purpose so you can switch to `gemini-3-flash`
  by changing one line / one env var, nowhere else in the code.
- `speech_sample_rate` is `"22050"` as a **string** because Sarvam's API wants it
  as a string, not a number. (Small detail, but exactly the kind of thing an
  interviewer loves you catching.)

```python
    @property
    def gemini_enabled(self) -> bool:
        return bool(self.gemini_api_key.strip())
    @property
    def sarvam_enabled(self) -> bool:
        return bool(self.sarvam_api_key.strip())
```
- A `@property` is a method you read like a variable (`settings.gemini_enabled`).
- These return `True` only if the key is a non-empty string. `.strip()` removes
  whitespace so a key that is just spaces still counts as "not set." This single
  boolean is what every other file checks to decide real-mode vs mock-mode.

```python
@lru_cache
def get_settings() -> Settings:
    return Settings()
```
- Builds the settings object once and caches it. Everywhere else in the code
  calls `get_settings()` to get the same single instance. Reading a `.env` once
  instead of on every request is a small but proper efficiency choice.

**One-line summary to say out loud:** *"config.py loads the API keys from .env
and gives the rest of the app a simple on/off flag for whether each AI service is
available."*

---

### 7.2 `schemas.py` — the shapes of our data

**Job:** define the exact shape of every piece of data that moves through the
system, using Pydantic models. This is the project's "data dictionary."

> **What is Pydantic and why use it?** Pydantic is a library that lets you
> declare what your data should look like, and then *automatically checks it*. If
> the frontend sends a request missing a required field, or the AI returns JSON
> in the wrong shape, Pydantic catches it and gives a clear error instead of the
> bug surfacing later. It also auto-generates the API docs. Think of it as
> spell-check for data.

```python
class SegmentType(str, Enum):
    opener = "opener"
    on_your_plate = "on_your_plate"
    from_your_pile = "from_your_pile"
    todays_tie_in = "todays_tie_in"
    health_note = "health_note"
```
- An `Enum` is a fixed list of allowed values. By making the segment types an
  enum, no other part of the code can invent a typo'd segment like `"openrr"`. It
  is a closed vocabulary. Inheriting from `str` means each value is also a normal
  string, which makes it easy to put into JSON.

```python
SEGMENT_ORDER = [opener, on_your_plate, from_your_pile, todays_tie_in, health_note]
```
- The one true running order of segments. We sort the final plan by this so the
  audio always plays in a sensible order, no matter what order the AI listed them.

```python
class Signals(BaseModel):
    calendar: bool = True
    weather: bool = True
    health: bool = False
```
- The three toggles, each a true/false. Defaults match the UI's starting state.

```python
class DailyBriefRequest(BaseModel):
    host: str = "Arjun"
    signals: Signals = Field(default_factory=Signals)
```
- The shape of the incoming request: a host name and the signals object.
  `default_factory=Signals` means "if no signals are sent, build a default
  Signals object." (You use a factory rather than a plain default for objects so
  every request gets its own fresh copy.)

```python
class SegmentInputs(BaseModel):
    pile_item_ids: List[str]
    calendar_event_ids: List[str]
```
- For a given segment, *which* pile items and calendar events it should use,
  stored as lists of ID strings. The planner fills these in; the scriptwriter
  reads them.

```python
class PlannedSegment(BaseModel):
    type: SegmentType
    include: bool = True
    reason: str = ""
    inputs: SegmentInputs
```
- One entry in the plan: the segment type, whether to include it, the
  one-sentence reason, and its inputs. This is exactly the shape we ask Gemini to
  produce, which lets Pydantic validate the AI's output.

```python
class Plan(BaseModel):
    segments: List[PlannedSegment]
```
- The whole plan is just a list of `PlannedSegment`s.

```python
class ScriptedSegment(BaseModel):
    type: SegmentType
    reason: str
    script: str
    inputs: SegmentInputs
```
- A segment after its narration has been written: same as a planned segment but
  now carrying the actual `script` text. This is what the frontend renders as a
  card and what TTS reads.

```python
class DailyBriefResponse(BaseModel):
    audio_url: str
    duration_estimate_sec: int
    host: str
    speaker: str
    mock_mode: Dict[str, bool]
    plan: List[ScriptedSegment]
```
- The final response shape: where the audio is, how long it is, who hosted, which
  Sarvam voice was used, which subsystems were mocked, and the full plan with
  scripts. `mock_mode` is what powers the yellow "running in mock mode" banner.

**One-line summary:** *"schemas.py defines and validates the shape of every
object: the request, the plan the AI produces, and the final response."*

---

### 7.3 `signals.py` — loading the day's data

**Job:** read the JSON fixtures, but only the ones that are toggled on.

```python
FIXTURES_DIR = Path(__file__).parent / "fixtures"

def _load(name: str) -> Any:
    with open(FIXTURES_DIR / name, "r", encoding="utf-8") as fh:
        return json.load(fh)
```
- `_load` opens a fixture file and parses its JSON into Python objects (lists and
  dictionaries). The leading underscore is a Python convention meaning "internal
  helper, not meant to be called from outside this file."

```python
def load_pile() -> List[Dict[str, Any]]:
    return _load("pile.json")
```
- The pile is **always** loaded. It is not a daily signal you toggle, it is the
  user's standing interests, so there is no toggle for it.

```python
def load_active_signals(signals: Signals) -> Dict[str, Any]:
    active: Dict[str, Any] = {}
    if signals.calendar:
        active["calendar"] = _load("calendar.json")
    if signals.weather:
        active["weather"] = _load("weather.json")
    if signals.health:
        active["health"] = _load("health.json")
    return active
```
- This is the key idea: **a toggled-off signal is simply absent from the returned
  dictionary.** We do not load it and mark it false; we just leave it out. That
  is deliberate, because the planner's rule is literally "if the calendar key is
  missing, do not make the calendar segment." Absence *is* the signal. This keeps
  the whole conditional-segment logic clean.

**One-line summary:** *"signals.py loads the fixtures for the toggles that are on.
A signal that's off is just missing from the data, which is exactly how the
planner knows to skip its segment."*

---

### 7.4 `planner.py` — THE SHOWPIECE

**Job:** decide which segments to include and why. This is the file to know cold.
Spend the most time here.

It has two paths that produce the same shape of output:
1. **`_gemini_plan`** — the real AI planner (used when a Gemini key exists).
2. **`default_plan`** — a hand-written rule-based planner that does the same job
   with plain `if` statements. This is used in two situations: when there is no
   Gemini key (mock mode), and as a **safety net** if the AI's response is
   broken. Having the same logic in code form is what makes the demo work keyless
   *and* makes the AI path safe to fail.

#### The helpers

```python
def _norm(topic: str) -> str:
    return re.sub(r"\s+", " ", topic or "").strip().lower()
```
- Normalizes a topic string so comparisons are fair: collapses repeated spaces,
  trims the ends, lowercases everything. So "RNA  Biology " and "rna biology"
  become the same string and will match. `topic or ""` guards against a missing
  topic being `None`.

```python
def topic_overlap(pile, calendar) -> (matched_pile_ids, matched_cal_ids):
    pile_by_topic = {}
    for item in pile:
        pile_by_topic.setdefault(_norm(item["topic"]), []).append(item["id"])
    matched_pile, matched_cal = [], []
    for event in calendar:
        topic = _norm(event["topic"])
        if topic and topic in pile_by_topic:
            matched_cal.append(event["id"])
            for pid in pile_by_topic[topic]:
                if pid not in matched_pile:
                    matched_pile.append(pid)
    return matched_pile, matched_cal
```
- This is the engine behind the tie-in. **Step 1:** build a lookup table mapping
  each topic to the pile items that have it (`pile_by_topic`). **Step 2:** for
  each calendar event, if its topic exists in that table, record both the event
  and the matching pile items. It returns the two lists of IDs that overlap.
- `setdefault(key, [])` means "get the list for this topic, creating an empty one
  if it does not exist yet, then append to it." It is a tidy way to group items.
- The `if pid not in matched_pile` check avoids listing the same pile item twice
  if two events share a topic.
- **Why a lookup table instead of comparing every event to every pile item?**
  Comparing every-to-every is O(events × pile). Bucketing by topic first makes it
  O(events + pile). With four items it does not matter, but it shows you reach
  for the efficient pattern by default. Mention this if asked about efficiency.

#### The rule-based plan (`default_plan`)

```python
calendar = signals.get("calendar") or []
weather  = signals.get("weather")
health   = signals.get("health")
```
- Pull each signal out of the dictionary. `.get("calendar")` returns `None` if
  the key is missing (signal off). `or []` turns a missing calendar into an empty
  list so the later loops do not crash.

```python
# Opener: always present.
segments.append(PlannedSegment(type=opener, include=True, reason="..."))
```
- The opener is unconditional. Every brief starts with it.

```python
if calendar:
    segments.append(PlannedSegment(type=on_your_plate, ...,
        reason="A calendar signal is present, so we digest today's events"
               + (" and add a weather-based nudge." if weather else "."),
        inputs=SegmentInputs(calendar_event_ids=[e["id"] for e in calendar])))
```
- "On your plate" only exists if there is a calendar. Notice the reason text
  changes depending on whether weather is also on. The `inputs` records every
  calendar event ID so the scriptwriter can later look them up.
- `[e["id"] for e in calendar]` is a **list comprehension** — a compact way to
  say "make a list of every event's id."

```python
matched_pile, matched_cal = topic_overlap(pile, calendar)
if matched_pile and matched_cal:
    segments.append(PlannedSegment(type=todays_tie_in, ...,
        inputs=SegmentInputs(pile_item_ids=matched_pile,
                             calendar_event_ids=matched_cal)))
```
- The tie-in only fires when **both** lists are non-empty, i.e. there is a real
  overlap. Its inputs carry exactly the overlapping pile items and events.

```python
if pile:
    fresh = [it["id"] for it in pile if it["id"] not in matched_pile]
    chosen = (fresh or [it["id"] for it in pile])[:2]
    segments.append(PlannedSegment(type=from_your_pile, ...,
        inputs=SegmentInputs(pile_item_ids=chosen)))
```
- "From your pile" surfaces 1–2 items, but it deliberately **prefers items not
  already used by the tie-in**, so the brief does not repeat the same article
  twice. `fresh` is the pile minus whatever the tie-in took. If everything got
  taken, `fresh or [...]` falls back to the whole pile. `[:2]` keeps at most two.

```python
if health:
    segments.append(PlannedSegment(type=health_note, ..., reason="..."))
```
- Health note only with a health signal.

```python
return Plan(segments=segments)
```
- Hand back the assembled plan. (`build_plan` then sorts it into canonical order.)

#### The Gemini plan (`_gemini_plan`)

```python
_PLANNER_PROMPT = """You are the segment planner ... Return STRICT JSON only ...
AVAILABLE SIGNALS ... %(signals)s ... THE PILE: %(pile)s"""
```
- This is the **prompt**: the instructions we give the AI. Read it in full once.
  It spells out each segment's rule, demands strict JSON with no markdown, and
  then injects the actual signals and pile as JSON text. The `%(signals)s` and
  `%(pile)s` are placeholders filled in below.
- Two prompt-engineering choices to call out: (1) we explicitly tell it to
  **omit** a segment when its signal is missing rather than include it with a
  false flag, and (2) we tell it the `reason` is shown to a human, so it writes
  concrete reasons. That is why the reasons read well in the UI.

```python
def _strip_fences(text):
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\n", "", text)
        text = re.sub(r"\n```\s*$", "", text)
    return text.strip()
```
- LLMs love to wrap JSON in markdown code fences (the triple backticks) even when
  told not to. This strips them if present so `json.loads` does not choke. This is
  **defensive parsing** — assume the AI will occasionally misbehave and handle it.

```python
client = genai.Client(api_key=settings.gemini_api_key)
prompt = _PLANNER_PROMPT % {"signals": json.dumps(signals, indent=2),
                            "pile":    json.dumps(pile, indent=2)}
resp = client.models.generate_content(
    model=settings.gemini_model,
    contents=prompt,
    config=types.GenerateContentConfig(response_mime_type="application/json"),
)
```
- Build the AI client with our key, fill the prompt with the real data
  (`json.dumps` turns Python objects into JSON text), and call the model.
- `response_mime_type="application/json"` asks Gemini to return JSON, which makes
  the output far more reliable. This is a "belt and suspenders" approach: we ask
  for JSON *and* we strip fences *and* we validate, so three things would all have
  to fail for us to break.
- `from google import genai` is imported **inside** the function, not at the top
  of the file. That is on purpose: in mock mode we never call this function, so we
  never even need the library imported. It keeps the keyless path lightweight.

```python
raw = _strip_fences(resp.text or "")
data = json.loads(raw)
plan = Plan.model_validate(data)
if not plan.segments:
    raise ValueError("planner returned an empty plan")
return _sorted(plan)
```
- Clean the text, parse it into Python (`json.loads`), then **validate it against
  our Pydantic `Plan` schema** (`model_validate`). If the AI returned something
  the wrong shape, this raises an error. An empty plan is also treated as an
  error. Finally sort into canonical order.

#### The public entry point (`build_plan`)

```python
def build_plan(pile, signals):
    settings = get_settings()
    if not settings.gemini_enabled:
        return _sorted(default_plan(pile, signals))   # mock mode
    try:
        return _gemini_plan(pile, signals)            # real AI
    except Exception as exc:
        print(f"[planner] Gemini plan failed ({exc!r}); using rule-based fallback.")
        return _sorted(default_plan(pile, signals))   # safety net
```
- This is the decision point and it tells the whole story in seven lines: **no
  key → rules; key → try the AI; AI fails for any reason → fall back to the
  rules.** The user always gets a working brief. This graceful degradation is one
  of your strongest talking points.

**One-line summary:** *"planner.py is the brain. One Gemini call decides which
segments to include and why, with a hand-written rule-based planner as both the
keyless demo mode and the safety net if the AI output is ever malformed."*

---

### 7.5 `scripts.py` — writing the narration

**Job:** for each chosen segment, write the spoken script. Like the planner, it
has a Gemini path and a templated path, plus text clean-up.

```python
MAX_SCRIPT_CHARS = 2000
```
- A safety limit. Sarvam accepts up to 2500 characters per request; we cap at
  2000 to leave headroom. Going over would fail the TTS call.

```python
def _strip_dashes(text):
    text = text.replace(" — ", ", ").replace(" – ", ", ")
    text = text.replace("—", ", ").replace("–", ", ")
    return text
```
- Replaces em-dashes (—) and en-dashes (–) with commas. The brief reviewer
  flagged dash overuse as a tell-tale sign of AI writing. We instruct the model to
  avoid them in the prompt **and** scrub them here as a guarantee. Defense in
  depth again: never trust the model to follow an instruction perfectly.

```python
def _clamp(text):
    text = text.strip()
    if len(text) <= MAX_SCRIPT_CHARS:
        return text
    cut = text[:MAX_SCRIPT_CHARS]
    last = max(cut.rfind(". "), cut.rfind("! "), cut.rfind("? "))
    return (cut[: last + 1] if last > 200 else cut).strip()
```
- If a script is too long, cut it down, but cut at the **end of a sentence** if
  possible (find the last `. `, `! ` or `? `) so we never chop a word in half.
  The `last > 200` guard avoids cutting absurdly early.

```python
def _finalize(text):
    return _clamp(_strip_dashes(text))
```
- Every script, AI or template, passes through both clean-ups before use.

```python
def _today_phrase():
    return date.today().strftime("%A, %B %-d")
```
- Produces "Saturday, June 13" for the narration. Computed fresh each run so the
  brief always says the right date.

```python
def _resolve(seg, pile, calendar):
    pile_by_id = {it["id"]: it for it in pile}
    cal_by_id  = {e["id"]: e for e in calendar}
    items  = [pile_by_id[i] for i in seg.inputs.pile_item_ids if i in pile_by_id]
    events = [cal_by_id[i]  for i in seg.inputs.calendar_event_ids if i in cal_by_id]
    return items, events
```
- **"Resolving"** means turning the IDs the planner chose back into the full data
  objects. The planner said "use pile item `pile_rna_isoforms`"; this looks that
  ID up and hands back the whole item (title, summary, etc.) for the scriptwriter.
  The `if i in pile_by_id` guard quietly ignores any ID that does not exist, so a
  hallucinated ID from the AI cannot crash us.

#### Templated scripts (`_template_script`)

This is a big `if/elif` over the segment type that builds a sensible script using
plain string formatting. For example the opener:

```python
line = f"Good morning, it's {today}. This is your Curia brief, with {host}."
if weather:
    line += f" Right now it's about {weather['temp_c']} degrees and {condition}, ..."
line += " Here is what today looks like."
```
- These are f-strings: text with `{variables}` slotted in. The templates are good
  enough to demo the whole flow without any AI, and they are the fallback if the
  AI call fails for a specific segment. Each segment type has its own template
  block following the same pattern. The health template is carefully worded to be
  soft and non-medical.

#### Gemini scripts (`_gemini_script`)

```python
_SCRIPT_PROMPT = """You write one segment ... spoken by a text-to-speech engine ...
Hard constraints: conversational ... under 1500 characters ... no em-dashes ...
%(extra)s ... Why this segment was chosen: %(reason)s ... Data: %(data)s"""
```
- The script prompt. It tells the model this text will be **spoken aloud, not
  read**, which changes the writing style (contractions, short sentences). It
  passes along the planner's `reason` so the writer knows the intent, and it
  injects the resolved data as JSON.

```python
_EXTRA_BY_TYPE = { opener: "...", on_your_plate: "...", todays_tie_in:
  "Give a roughly 60-second primer that connects the calendar event to the saved
   pile items ...", health_note: "Keep it soft ... no medical claims ...", ... }
```
- Per-segment extra instructions. This is how each segment gets its own
  personality from one shared prompt template. The health one explicitly forbids
  medical claims; the tie-in one asks for a ~60-second primer.

```python
items, events = _resolve(seg, pile, signals.get("calendar") or [])
data = {"pile_items": items, "calendar_events": events,
        "weather": signals.get("weather"), "health": signals.get("health")}
...
resp = client.models.generate_content(model=..., contents=prompt,
        config=types.GenerateContentConfig(temperature=0.8))
```
- Resolve the IDs to real data, bundle it, and call Gemini. `temperature=0.8` is
  a creativity dial: higher means more varied, natural-sounding prose. We use a
  higher value for scripts (we want warmth) than for the planner (where we leave
  it default because we want consistent, reliable structure). Good thing to
  mention: **temperature is matched to the job — low for structure, high for
  voice.**

#### The public entry point (`generate_scripts`)

```python
for seg in plan.segments:
    if not seg.include:
        continue
    if settings.gemini_enabled:
        try:
            text = _gemini_script(seg, host, pile, signals)
        except Exception:
            text = _template_script(seg, host, pile, signals)   # per-segment fallback
    else:
        text = _template_script(seg, host, pile, signals)
    out.append(ScriptedSegment(type=seg.type, reason=seg.reason,
                               script=_finalize(text), inputs=seg.inputs))
```
- Loop over the planned segments, skip any marked not-included, write each script
  (AI with a template fallback, or template directly in mock mode), clean it, and
  collect the results. Note the fallback is **per segment**: if the AI fails on
  just the health note, only that one segment uses a template; the others still
  use the AI.

**One-line summary:** *"scripts.py writes the narration for each segment, matching
the AI's creativity to the task, and guarantees the text is dash-free and within
the length limit. Templates keep it working without a key or if a call fails."*

---

### 7.6 `tts.py` — turning text into audio and stitching it together

**Job:** send each script to Sarvam to get a voice clip, then glue the clips into
one file. Includes a mock tone generator so the audio pipeline works keyless.

```python
SAMPLE_RATE = 22050
CHANNELS = 1            # mono
SAMPWIDTH = 2           # 16-bit (2 bytes per sample)
```
- The fixed audio format for every clip. **This consistency is the whole trick
  behind stitching without special tools** — if every clip is the same format,
  joining them is just appending their audio data. (Explained more below.)

```python
HOST_TO_SPEAKER = {"Arjun": "aditya", "Emeka": "ritu", "Kenji": "anand"}
DEFAULT_SPEAKER = "shubh"
```
- Maps Curia's host personas to actual Sarvam voice names. If an unknown host is
  passed, we default to `shubh`. `speaker_for_host()` just does this lookup.

```python
_MOCK_FREQ = {opener: 330.0, on_your_plate: 392.0, from_your_pile: 440.0,
              todays_tie_in: 494.0, health_note: 294.0}
```
- In mock mode each segment is a tone at a different pitch (these are musical
  notes), so you can actually *hear* the segment boundaries in the stitched file.
  A nice touch that proves the stitching works even without real speech.

#### Mock synthesis (`_mock_wav_bytes`)

```python
seconds = max(1.5, min(8.0, len(text) / 28.0))
n = int(seconds * SAMPLE_RATE)
amp = 0.18 * 32767
samples = array("h")
fade = int(0.02 * SAMPLE_RATE)
for i in range(n):
    env = 1.0
    if i < fade: env = i / fade
    elif i > n - fade: env = (n - i) / fade
    samples.append(int(amp * env * math.sin(2*math.pi*freq*i/SAMPLE_RATE)))
```
- Generates a sine-wave tone. **Audio is just a long list of numbers** (samples)
  describing the speaker cone's position thousands of times a second.
  `math.sin(...)` produces the wave; `freq` sets the pitch; `amp` sets the volume
  (kept low at 18%). The `env` (envelope) fades the tone in and out over 20ms at
  each end so there is no audible "click" where clips join. `array("h")` is an
  efficient array of 16-bit integers. You do not need to defend the math; just say
  "in mock mode I synthesize a soft tone per segment so the audio pipeline is fully
  testable without keys."

```python
with wave.open(buf, "wb") as w:
    w.setnchannels(CHANNELS); w.setsampwidth(SAMPWIDTH); w.setframerate(SAMPLE_RATE)
    w.writeframes(samples.tobytes())
```
- Wrap those numbers in a proper WAV file (in memory, `buf`), setting the format
  to match our standard. `wave` is part of Python's standard library, so no extra
  install.

#### Sarvam synthesis (`_sarvam_wav_bytes`)

```python
resp = requests.post("https://api.sarvam.ai/text-to-speech",
    headers={"api-subscription-key": settings.sarvam_api_key},
    json={"text": text, "target_language_code": "en-IN", "model": "bulbul:v3",
          "speaker": speaker, "pace": 1.0, "speech_sample_rate": str(SAMPLE_RATE)},
    timeout=60)
resp.raise_for_status()
audios = resp.json().get("audios") or []
if not audios: raise ValueError("Sarvam returned no audio")
return base64.b64decode(audios[0])
```
- A standard web request to Sarvam. The key goes in the `api-subscription-key`
  header. We ask for Indian English (`en-IN`), the Bulbul v3 model, our chosen
  voice, normal pace, and crucially **the same 22050 sample rate** so the clip
  matches every other clip.
- `raise_for_status()` turns any HTTP error (bad key, server error) into a Python
  exception, which our caller catches and falls back to a tone.
- **`base64`:** Sarvam returns the audio as a base64 string. Base64 is a way to
  represent raw binary (the audio bytes) using only safe text characters, so it
  can travel inside a JSON response. `base64.b64decode` turns that text back into
  the real audio bytes. (If asked "why base64?": "JSON can only carry text, so
  binary audio is base64-encoded for transport and I decode it back.")

#### Concatenation (`_concat_wavs`) — the stitching

```python
with wave.open(str(out_path), "wb") as out:
    out.setnchannels(CHANNELS); out.setsampwidth(SAMPWIDTH); out.setframerate(SAMPLE_RATE)
    for raw in chunks:
        with wave.open(io.BytesIO(raw), "rb") as w:
            params = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if params != (CHANNELS, SAMPWIDTH, SAMPLE_RATE):
                raw = _resample_to_standard(raw)         # safety net
                ... read frames, write to out ...
            else:
                frames = w.readframes(w.getnframes())
                total_frames += w.getnframes()
                out.writeframes(frames)
return round(total_frames / SAMPLE_RATE)
```
- Open one output WAV, then for each clip read its raw audio frames and write them
  straight into the output, one after another. Because all clips share the format,
  this is literally appending. We also tally `total_frames` and divide by the
  sample rate to get the duration in seconds (since sample rate = samples per
  second).
- The `if params != ...` branch is a safety net: if a clip somehow came back in a
  different format, `_resample_to_standard` converts it before appending so the
  output never gets corrupted. We always request 22050, so this rarely runs.

> **Why not use ffmpeg or pydub?** Those are powerful audio tools but they are a
> heavy external dependency (ffmpeg must be installed on the machine). Because we
> control the format of every clip, the standard-library `wave` module is enough,
> and the project installs and runs anywhere with zero extra system software.
> This is a deliberate simplicity decision — say it exactly like that.

#### The public entry point (`synthesize_brief`)

```python
for seg in segments:
    if settings.sarvam_enabled:
        try:
            chunks.append(_sarvam_wav_bytes(seg.script, speaker)); continue
        except Exception:
            print("... Sarvam failed ... mock tone.")
    chunks.append(_mock_wav_bytes(seg.script, seg.type))
filename = f"brief_{int(time.time())}.wav"
duration = _concat_wavs(chunks, AUDIO_DIR / filename)
return f"/static/audio/{filename}", duration
```
- For each segment: real speech if we can, tone if not (again, per-segment
  fallback). Name the file with a timestamp so each brief is unique and the
  browser never serves a stale cached one. Stitch, and return the URL + duration.

**One-line summary:** *"tts.py converts each script to speech with Sarvam and
glues the clips into one WAV using only Python's standard library, by keeping
every clip in the same audio format. No ffmpeg needed."*

---

### 7.7 `main.py` — the web server that ties it together

**Job:** define the web endpoints, run the pipeline in order, handle CORS, and
serve the audio files.

```python
app = FastAPI(title="Curia Daily Brief")
app.add_middleware(CORSMiddleware,
    allow_origins=[settings.frontend_origin, "http://127.0.0.1:5173"],
    allow_methods=["*"], allow_headers=["*"])
```
- Create the app. The **CORS** middleware is essential: browsers block a web page
  on `localhost:5173` (the frontend) from calling a server on `localhost:8000`
  (the backend) unless the server explicitly says "I allow that origin." This line
  is that permission. (CORS = Cross-Origin Resource Sharing. If asked: "different
  port counts as a different origin, so the backend has to opt in.")

```python
app.mount("/static", StaticFiles(directory=".../static"), name="static")
```
- Serves the `static/` folder over the web. This is what makes the generated WAV
  reachable at `/static/audio/brief_....wav` so the browser's audio player can
  load it directly.

```python
def _mock_mode():
    return {"planner": not settings.gemini_enabled,
            "scripts": not settings.gemini_enabled,
            "tts": not settings.sarvam_enabled}
```
- Reports which subsystems are mocked, derived purely from which keys exist. This
  is returned in every response and drives the UI banner.

```python
@app.get("/health")
def health():
    return {"status": "ok", "mock_mode": _mock_mode()}
```
- A trivial "is the server up, and is it mocking anything?" check. Useful for
  quickly confirming your keys loaded (`mock_mode` all false = keys working).

```python
@app.post("/plan")
def debug_plan(req):
    pile = load_pile(); signals = load_active_signals(req.signals)
    plan = build_plan(pile, signals)
    scripted = generate_scripts(plan, pile, signals, req.host)
    return {"mock_mode": ..., "raw_plan": ..., "scripts": ...}
```
- A **debug endpoint**: runs planner + scripts but **skips the slow audio step**,
  so you can iterate on prompts in a couple of seconds instead of 100. Not used by
  the UI; it is a developer convenience. Mentioning that you built a debug route
  shows good engineering hygiene.

```python
@app.post("/daily-brief", response_model=DailyBriefResponse)
def daily_brief(req):
    pile = load_pile()
    signals = load_active_signals(req.signals)
    plan = build_plan(pile, signals)             # 1. plan
    scripted = generate_scripts(plan, pile, signals, req.host)   # 2. scripts
    audio_url, duration = synthesize_brief(scripted, req.host)   # 3. speak+stitch
    return DailyBriefResponse(audio_url=audio_url, duration_estimate_sec=duration,
        host=req.host, speaker=speaker_for_host(req.host),
        mock_mode=_mock_mode(), plan=scripted)
```
- **The main endpoint, and it reads like a recipe:** load → plan → script →
  speak/stitch → respond. `response_model=DailyBriefResponse` tells FastAPI to
  validate and document the output shape. This is the function to point at when
  someone says "show me where it all happens."

**One-line summary:** *"main.py exposes the endpoints and runs the five pipeline
steps in order. The /daily-brief function is the whole feature in seven readable
lines."*

---

## 8. The two diagrams: demo today vs production

### Today (the demo)

```
   Browser  ──HTTP──►  FastAPI (one local process)
                          │  reads JSON fixtures from disk
                          │  calls Gemini (cloud)  ×(1 + N)
                          │  calls Sarvam (cloud)  ×N
                          │  writes a .wav to a local folder
                          └──serves that .wav back over /static
```
Everything runs on one machine. Audio is saved to a local folder. The "user data"
is fixtures. It is synchronous: the browser waits ~100s for the whole thing.

### Production (described in the README, deliberately not built)

```
   ┌─────────────── 7:00 AM, every day ───────────────┐
   │  EventBridge (a scheduled timer in AWS)           │
   │        │ fires a cron job                          │
   │        ▼                                           │
   │  Lambda function, runs once per user               │
   │        │  pulls REAL signals:                      │
   │        │    • Google Calendar API (OAuth)          │
   │        │    • Google Fit / Apple Health            │
   │        │    • live weather (open-meteo)            │
   │        │    • the user's pile from Curia's DB      │
   │        │  runs planner → scripts → TTS (in PARALLEL)│
   │        │  uploads brief.wav to S3 (cloud storage)  │
   │        ▼                                           │
   │  Brief is ready before the user wakes up           │
   └────────────────────────────────────────────────────┘
                         │
        User opens Curia │  app streams brief.wav from a signed S3 URL
                         ▼
                  ▶ press play
```

**Key differences to articulate:**

| | Demo | Production |
|---|---|---|
| Trigger | user clicks a button | 7am scheduled cron (EventBridge) |
| Compute | one always-on local server | Lambda (runs only when needed, scales per user) |
| Storage | local folder | S3 (cloud object storage) |
| Signals | JSON fixtures | real Calendar / Fit / weather APIs |
| Pile | fixture | Curia's real database |
| Timing | user waits ~100s | precomputed overnight, instant on open |
| Speed | calls run one after another | per-segment calls run in parallel |

The most important production change is **precomputation**: the brief is built
before the user wakes up, so the 100-second cost is paid by a background job, not
by a person staring at a spinner. The second is **parallelism**: the 5 script
calls and 5 TTS calls have no dependency on each other, so production fires them
concurrently and cuts the time roughly 5×.

---

## 9. Design decisions and WHY (this is where you show product+eng judgment)

For each, know the decision, the alternative, and the reason.

1. **The planner is a separate AI call from the scriptwriting.**
   - *Alternative:* one giant prompt that both plans and writes everything.
   - *Why split:* separation of concerns. The plan is short, structured, and
     reviewable (the `reason` field is shown in the UI as "show your thinking").
     Mixing planning and prose in one call makes both worse and the output harder
     to validate. Splitting also lets us cache or re-run one stage without the
     other.

2. **A rule-based planner sits behind the AI planner.**
   - *Why:* it serves triple duty — keyless demo mode, a safety net if the AI
     returns garbage, and living documentation of the exact rules. The product
     never shows a broken brief.

3. **Mock mode is built in, not bolted on.**
   - *Why:* the whole pipeline is demonstrable with zero keys and zero cost.
     Anyone can clone and run it. Adding real keys flips the same code path to
     live with no code change. This is a deployability and reviewability win.

4. **Summaries are stored on pile items; we do not re-scrape pages at brief time.**
   - *Why:* speed, cost, and reliability. Scraping live would add seconds per
     item, could fail (paywalls, dead links), and would re-do work already done
     when the link was saved. Summarize once at save time, reuse forever.

5. **Audio is WAV stitched with the standard library, not ffmpeg/pydub.**
   - *Why:* zero external system dependency. By fixing the format of every clip,
     gluing is trivial. The project runs anywhere Python runs.

6. **Temperature is matched to the task** (low/default for the planner's
   structured output, 0.8 for warm scripts).
   - *Why:* you want the *plan* to be consistent and reliable, and the *voice* to
     be natural and varied. One dial, two settings, two goals.

7. **Defensive AI parsing** (ask for JSON + strip fences + validate + fall back).
   - *Why:* LLMs are probabilistic; they occasionally wrap output in markdown or
     drift from the schema. Three independent safeguards mean a single hiccup
     never reaches the user.

8. **Em/en dashes are stripped in code, not just discouraged in the prompt.**
   - *Why:* a reviewer flagged dashes as an "AI tell." Prompts are requests, not
     guarantees, so we enforce it deterministically afterward.

9. **Each generated file is timestamped.**
   - *Why:* uniqueness and cache-busting. The browser will not accidentally play a
     previous brief.

10. **Absence is the signal.** A toggled-off fixture is simply not loaded.
    - *Why:* it makes the conditional logic dead simple — "if the key is missing,
      skip the segment" — and mirrors reality, where a user with no health tracker
      just has no health data.

---

## 10. How this plugs into the real Curia codebase

Frame this as "I built it as a clean module that drops in, not a separate app."

- **The pipeline is already modular.** `planner.py`, `scripts.py`, and `tts.py`
  are independent functions with clear inputs and outputs. Each can be lifted into
  Curia's services with no rewrite.
- **Swap the data sources, keep the logic.** `signals.py` and the fixtures are the
  only seam to the outside world. Replace `load_active_signals` with calls to
  Curia's real Calendar/Fit/weather integrations and `load_pile` with a query to
  Curia's saved-links database. **The planner, scriptwriter, and audio code do not
  change at all** — they already take plain Python dicts.
- **Reuse Curia's existing host voices.** The `HOST_TO_SPEAKER` map is the only
  place hosts meet Sarvam; extend it to match Curia's real host roster.
- **The endpoint is already the contract.** `/daily-brief` takes a host + signal
  toggles and returns a plan + audio URL. Curia's app can call it as-is; only the
  storage target changes (local folder → S3).
- **Production wiring is additive, not a rewrite:** wrap the same pipeline in a
  Lambda, trigger it from EventBridge at 7am per user, and write the WAV to S3.
  The core five-step function is identical.

A clean way to say it: *"The feature is the pipeline; the integrations are
plug-ins. I isolated every real-world dependency behind one small module, so
landing this in Curia is mostly swapping fixtures for the real Calendar, Fit and
pile sources, and pointing audio storage at S3."*

---

## 11. Recruiter Q&A — prepare for every angle

Practice saying these out loud. Each has a short, confident answer.

### Product questions

**Q: Why would a user want this?**
A: It replaces the morning ritual of checking four apps with one thing you listen
to hands-free, and it resurfaces the links you saved and never read. The tie-in
moment, where your saved reading meets today's meeting, is something no calendar
or news app does.

**Q: What is the single most important segment?**
A: The "Today's tie-in." Anyone can read out a calendar. Connecting the user's own
saved interests to their actual day is the differentiator, and it is the hardest
part technically because it needs the overlap detection plus a focused primer.

**Q: How do you keep it from feeling generic or robotic?**
A: Three things — the scripts are written for the ear not the eye (contractions,
short sentences), the AI creativity is turned up for prose, and I strip the
dash-heavy style that reads as machine-written. Plus the content is genuinely
personal: it is about *your* calendar and *your* saved links.

**Q: How would you measure success?**
A: Completion rate (do people listen to the end), the tie-in's trigger rate and
its tap-through to the source link, and day-over-day retention of the morning
habit. A good leading signal is whether people start saving more links because the
brief gives those links a payoff.

**Q: What would you cut if you had half the time?**
A: The health note. It is the softest-value segment and the most sensitive to get
wrong. Opener, calendar, pile, and tie-in are the core loop.

### Engineering questions

**Q: Walk me through what happens when I click Generate.**
A: (Use Section 6.) Frontend POSTs the host and toggles → backend loads the on
fixtures and the pile → one Gemini call plans the segments → one Gemini call per
segment writes its script → one Sarvam call per segment makes audio → the clips
are stitched into one WAV → the response carries the audio URL and the plan, and
the page renders the player and the cards.

**Q: Why two AI calls instead of one?**
A: Separation of concerns. The planner outputs short structured JSON I can
validate and show as reasoning; the writers output prose. One mega-prompt would
make both jobs worse and the output unvalidatable.

**Q: What happens if the AI returns broken JSON?**
A: Three safeguards: I ask Gemini for JSON mode, I strip stray markdown fences,
and I validate against a Pydantic schema. If all of that still fails, I fall back
to the rule-based planner, so the user always gets a working brief.

**Q: How do you stitch the audio without ffmpeg?**
A: I fix every clip to the same format — mono, 16-bit, 22050 Hz — by requesting
that sample rate from Sarvam. When all clips share a format, joining them is just
appending their raw frames, which Python's standard-library `wave` module does. No
external dependency.

**Q: Why is it slow (~100 seconds)?**
A: It is 11 sequential network calls — one planner, five scripts, five TTS. In the
demo they run one after another. In production this runs as an overnight job so the
user never waits, and the five script and five TTS calls are independent so they
run in parallel, cutting it roughly 5×.

**Q: What is mock mode and why build it?**
A: Without API keys, the planner uses rules, scripts use templates, and audio uses
synthesized tones, so the entire pipeline runs and demos for free. Adding keys to
.env flips the same code path to real Gemini and Sarvam with no code change. It
makes the project instantly runnable and reviewable.

**Q: How does the tie-in actually detect a match?**
A: Each pile item and each calendar event carries a `topic`. I normalize topics
(lowercase, trim) and bucket pile items by topic, then check each event's topic
against those buckets. If an event topic and a pile topic overlap, the tie-in
fires and gets exactly those matching items as its inputs.

**Q: Where do the script's facts come from? Does it browse the web?**
A: No live browsing at generation time. Each pile item already has a stored
summary, produced once when the link was saved. The AI narrates from those
summaries plus the signal data. It keeps generation fast, cheap, and reliable.

**Q: How do you keep the API keys safe?**
A: They live only in a `.env` file that is gitignored and never committed. The code
loads them through a settings object; nothing is hardcoded. The repo ships a
`.env.example` with blank values as a template.

**Q: Is this secure / what about user data privacy?**
A: For the demo it is all mock data. For production I would note that free-tier
Gemini may use inputs for training, so real user data needs a paid tier with that
disabled, plus the usual OAuth scopes for Calendar/Fit and per-user isolation.

**Q: What does Pydantic give you here?**
A: Automatic validation of every boundary — the incoming request, the AI's plan,
and the outgoing response. If anything is the wrong shape I get a clear error at
the edge instead of a confusing bug deep in the pipeline. It also auto-generates
API docs.

**Q: Why FastAPI?**
A: It is the standard modern Python web framework, it validates request/response
shapes through Pydantic out of the box, it is async-ready for the parallelism
production needs, and it auto-generates interactive API docs.

**Q: How would you cache or save cost?**
A: The opener and weather barely change within a day; segments could be cached.
The biggest lever is precomputing overnight so you generate once per user per day,
and batching/parallelizing the per-segment calls.

### Counter-questions they may push on (and honest answers)

**Q: Your topic matching is exact-string. What about "RNA" vs "genomics"?**
A: Correct, it is exact-topic matching, which is precise but rigid. The natural
upgrade is semantic matching: embed the event text and pile topics as vectors and
match on similarity, so related-but-not-identical topics still tie in. I kept it
exact for the demo because it is transparent and easy to reason about.

**Q: What if the pile has 500 items, not 4?**
A: Two changes: I would pre-filter the pile to the most recent or most relevant
items before sending it to the planner (to control prompt size and cost), and lean
on the semantic matching above to pick the few items worth surfacing.

**Q: The whole pile is sent to the planner — does that scale?**
A: Not as-is. At scale I would send a trimmed, recent slice plus topic tags rather
than every item's full summary, keeping the prompt small and cheap.

**Q: What if Sarvam is down?**
A: Each segment independently falls back to a synthesized tone so the brief still
renders; in production I would retry with backoff and, failing that, skip audio for
that segment rather than fail the whole brief.

**Q: Two users, same second — file name collision?**
A: The timestamp-to-the-second naming could collide under load. Fine for a
single-user demo; in production each file would carry a user ID and a UUID, and
live in S3 under a per-user prefix.

**Q: How do you know the audio is actually good / on-brand?**
A: For the demo I verified it plays end to end and the segments stitch cleanly. At
product scale I would add a human review loop on a sample, and guardrail checks
(length, banned phrasings, the health-note safety rules) in code.

**Q: Why not stream the audio as you generate, instead of waiting?**
A: Good instinct. Streaming segment-by-segment is a real UX upgrade for an on-
demand flow. I prioritized the precompute-overnight model from the brief, where
streaming matters less because the brief is already ready when you open the app.

---

## 12. The live demo script (what to click, what to say)

1. **Start state:** Calendar on, Weather on, Health off, Host = Arjun.
   - Say: "These toggles are the day's signals. In production they are your real
     Calendar, weather, and health data; here they are realistic fixtures."

2. **Click Generate.** While it runs (or instantly in mock mode):
   - Say: "One AI call is planning the segments right now, then one call per
     segment writes the narration, then each is turned into speech and stitched."

3. **When the plan appears**, point at the cards:
   - Say: "Each card is a segment the planner chose, and this line is *why* it
     chose it. That reason field is the AI showing its work."
   - Point at the **Today's tie-in** card (the highlighted one): "This is the
     differentiator. My 2pm is an RNA biology review, and my saved links include an
     RNA article, so it generated a primer from my own reading." Expand its script
     to show it references the saved article.

4. **Press play** on the audio. Let a few seconds run.
   - Say: "All the segments are stitched into one file. In mock mode each segment
     is a different tone so you can hear the boundaries; with keys it is real
     narration in the host's voice."

5. **Turn Calendar OFF and regenerate.**
   - Say: "Watch what happens." The "On your plate" and "Today's tie-in" cards
     disappear, and so do those parts of the audio.
   - Say: "That is the core idea — every segment is conditional on its data
     existing. No calendar, no calendar segments, no tie-in."

That toggle-and-regenerate moment is the whole pitch. Practice it until it is
smooth.

---

## 13. Honest limitations (say these before they find them)

Naming your own limitations builds huge credibility. Pick two or three:

- Exact-string topic matching is rigid; semantic matching is the upgrade.
- The whole pile is sent to the planner; needs trimming at scale.
- Synchronous ~100s generation; production precomputes and parallelizes.
- File naming would collide under real multi-user load.
- Health note is the weakest-value, highest-sensitivity segment.

For each, you already have the fix in Section 11. The pattern to project: *"I know
exactly what is demo-grade and exactly how I would productionize it."*

---

## 14. Glossary (quick reference)

- **API** — a way for one program to ask another for something over the network.
- **Endpoint** — one specific URL on the backend (`/daily-brief`).
- **Backend / Frontend** — the server doing the work / the web page the user sees.
- **FastAPI** — the Python framework we use to build the backend.
- **React / Vite** — the library / build tool for the frontend web page.
- **LLM** — large language model; the AI (Gemini) that reads and writes text.
- **Gemini** — Google's LLM, used for the planner and the scriptwriting.
- **Prompt** — the instructions we send the LLM.
- **Temperature** — how creative vs consistent the LLM is (0 = rigid, ~1 = varied).
- **TTS** — text to speech; turning text into a voice recording.
- **Sarvam / Bulbul v3** — the TTS service / model we use for the voice.
- **WAV** — an uncompressed audio file format, easy to glue together.
- **Sample rate (22050 Hz)** — how many audio samples per second; must match
  across clips to stitch them simply.
- **Mono / 16-bit** — one audio channel / each sample is a 2-byte number.
- **base64** — a way to carry binary data (audio) as text inside JSON.
- **Pydantic** — library that validates the shape of our data.
- **Fixture** — a small file of fake-but-realistic data standing in for a real
  integration.
- **Signal** — a piece of "today" data: calendar, weather, or health.
- **Pile** — the user's saved links.
- **Mock mode** — running with no API keys, using rules/templates/tones.
- **Fallback / graceful degradation** — when something fails, drop to a simpler
  path instead of breaking.
- **CORS** — the browser rule that lets the frontend call the backend on a
  different port.
- **`.env`** — the file holding secret keys, never committed to git.
- **Lambda / EventBridge / S3 (AWS)** — run-on-demand compute / a scheduled timer
  / cloud file storage; the production trio.
- **Cron** — a scheduled, repeating job (our 7am trigger).
- **Precompute** — build the result ahead of time so the user never waits.

---

*You now have the story, the code, the diagrams, the decisions, the production
path, and the full Q&A. Read it twice, run the demo three times, and you will be
able to teach it, not just present it.*
