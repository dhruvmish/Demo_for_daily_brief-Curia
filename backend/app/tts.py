"""Sarvam Bulbul v3 text-to-speech plus stdlib WAV concatenation.

Verified against https://docs.sarvam.ai (text-to-speech/convert):
  POST https://api.sarvam.ai/text-to-speech
  header: api-subscription-key: <key>
  body:  { text, target_language_code, model, speaker, pace, speech_sample_rate }
         speech_sample_rate is a STRING.
  resp:  { "request_id": ..., "audios": ["<base64 wav>", ...] }

Without a SARVAM_API_KEY we synthesize a soft per-segment tone with the stdlib
`wave` module, so the concat pipeline and the browser player are fully
demonstrable. Every WAV (real or mock) shares the same sample rate / channels /
width, which is what lets us stitch them with `wave` and no ffmpeg.
"""
from __future__ import annotations

import base64
import io
import math
import struct
import time
import wave
from array import array
from pathlib import Path
from typing import List, Tuple

from .config import get_settings
from .schemas import ScriptedSegment, SegmentType

AUDIO_DIR = Path(__file__).parent.parent / "static" / "audio"
SAMPLE_RATE = 22050
CHANNELS = 1
SAMPWIDTH = 2  # 16-bit PCM

# Curia hosts -> Sarvam speakers (speaker names are lowercase).
HOST_TO_SPEAKER = {
    "Arjun": "aditya",
    "Emeka": "ritu",
    "Kenji": "anand",
}
DEFAULT_SPEAKER = "shubh"

# Distinct mock tone per segment so boundaries are audible in the stitched file.
_MOCK_FREQ = {
    SegmentType.opener: 330.0,
    SegmentType.on_your_plate: 392.0,
    SegmentType.from_your_pile: 440.0,
    SegmentType.todays_tie_in: 494.0,
    SegmentType.health_note: 294.0,
}


def speaker_for_host(host: str) -> str:
    return HOST_TO_SPEAKER.get(host, DEFAULT_SPEAKER)


# ---------------------------------------------------------------------------
# Mock synthesis
# ---------------------------------------------------------------------------


def _mock_wav_bytes(text: str, seg_type: SegmentType) -> bytes:
    """A short, low-volume tone whose length scales with the script length."""
    seconds = max(1.5, min(8.0, len(text) / 28.0))
    n = int(seconds * SAMPLE_RATE)
    freq = _MOCK_FREQ.get(seg_type, 330.0)
    amp = 0.18 * 32767
    samples = array("h")
    fade = int(0.02 * SAMPLE_RATE)  # short fade in/out to avoid clicks at joins
    for i in range(n):
        env = 1.0
        if i < fade:
            env = i / fade
        elif i > n - fade:
            env = (n - i) / fade
        samples.append(int(amp * env * math.sin(2 * math.pi * freq * i / SAMPLE_RATE)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPWIDTH)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(samples.tobytes())
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Sarvam synthesis
# ---------------------------------------------------------------------------


def _sarvam_wav_bytes(text: str, speaker: str) -> bytes:
    import requests

    settings = get_settings()
    resp = requests.post(
        "https://api.sarvam.ai/text-to-speech",
        headers={"api-subscription-key": settings.sarvam_api_key},
        json={
            "text": text,
            "target_language_code": "en-IN",
            "model": "bulbul:v3",
            "speaker": speaker,
            "pace": 1.0,
            "speech_sample_rate": str(SAMPLE_RATE),
        },
        timeout=60,
    )
    resp.raise_for_status()
    audios = resp.json().get("audios") or []
    if not audios:
        raise ValueError("Sarvam returned no audio")
    return base64.b64decode(audios[0])


# ---------------------------------------------------------------------------
# Concatenation (stdlib wave, no ffmpeg)
# ---------------------------------------------------------------------------


def _concat_wavs(chunks: List[bytes], out_path: Path) -> int:
    """Write chunks sequentially into one WAV. Returns duration in seconds.

    Asserts every chunk shares params so frames can be appended directly.
    """
    out_path.parent.mkdir(parents=True, exist_ok=True)
    total_frames = 0
    with wave.open(str(out_path), "wb") as out:
        out.setnchannels(CHANNELS)
        out.setsampwidth(SAMPWIDTH)
        out.setframerate(SAMPLE_RATE)
        for raw in chunks:
            with wave.open(io.BytesIO(raw), "rb") as w:
                params = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                if params != (CHANNELS, SAMPWIDTH, SAMPLE_RATE):
                    raw = _resample_to_standard(raw)
                    with wave.open(io.BytesIO(raw), "rb") as w2:
                        frames = w2.readframes(w2.getnframes())
                        total_frames += w2.getnframes()
                        out.writeframes(frames)
                else:
                    frames = w.readframes(w.getnframes())
                    total_frames += w.getnframes()
                    out.writeframes(frames)
    return round(total_frames / SAMPLE_RATE)


def _resample_to_standard(raw: bytes) -> bytes:
    """Coerce a WAV to our standard params (mono/16-bit/22050) as a safety net.

    We always request 22050 from Sarvam, so this rarely runs; it exists so a
    surprising response shape cannot crash the concat.
    """
    import audioop

    with wave.open(io.BytesIO(raw), "rb") as w:
        nch, width, rate = w.getnchannels(), w.getsampwidth(), w.getframerate()
        frames = w.readframes(w.getnframes())
    if width != SAMPWIDTH:
        frames = audioop.lin2lin(frames, width, SAMPWIDTH)
        width = SAMPWIDTH
    if nch == 2:
        frames = audioop.tomono(frames, width, 0.5, 0.5)
    if rate != SAMPLE_RATE:
        frames, _ = audioop.ratecv(frames, width, 1, rate, SAMPLE_RATE, None)
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(CHANNELS)
        w.setsampwidth(SAMPWIDTH)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(frames)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def synthesize_brief(
    segments: List[ScriptedSegment], host: str
) -> Tuple[str, int]:
    """TTS each segment, concat in order, return (audio_url, duration_sec)."""
    settings = get_settings()
    speaker = speaker_for_host(host)
    chunks: List[bytes] = []
    for seg in segments:
        if settings.sarvam_enabled:
            try:
                chunks.append(_sarvam_wav_bytes(seg.script, speaker))
                continue
            except Exception as exc:  # noqa: BLE001
                print(f"[tts] Sarvam failed for {seg.type.value} ({exc!r}); mock tone.")
        chunks.append(_mock_wav_bytes(seg.script, seg.type))

    filename = f"brief_{int(time.time())}.wav"
    out_path = AUDIO_DIR / filename
    duration = _concat_wavs(chunks, out_path)
    return f"/static/audio/{filename}", duration
