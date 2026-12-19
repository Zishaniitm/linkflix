"""YouTube transcripts and summaries through Gemini, for when this server can't fetch YouTube itself.

Gemini accepts a public YouTube URL as input (an official Gemini API feature), so the video never has
to pass through this server. Gemini's timestamps can run at a steady wrong rate on long videos, so
callers pass the real duration (read by the visitor's YouTube player) and the times are rescaled.
"""
from __future__ import annotations

import logging
import re
import threading
from collections import OrderedDict

import httpx

from . import config
from .errors import AppError

log = logging.getLogger("linkflix.ytgemini")
URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
LINE_RE = re.compile(r"^\s*(?:[-*•]\s*)?\**\[?\(?((?:\d{1,2}:)?\d{1,3}:\d{2})\]?\)?\**\s*[-–:]?\s*(.+?)\s*$")

TRANSCRIPT_PROMPT = (
    "Transcribe the speech in this video. Write one line per sentence. Start each line with the time it is "
    "spoken in the video, in MM:SS format inside square brackets, e.g. [03:15] (use [H:MM:SS] past one hour). "
    "If the speech isn't in English, transcribe it in its original language. Output only the transcript lines."
)
SUMMARY_PROMPT = (
    "You help students and viewers get the gist of a video. Watch and listen to this video, then write, in {language}:\n"
    "## TL;DR\nTwo or three sentences.\n"
    "## Key points\n4–8 bullet points with the most useful ideas, facts or steps.\n"
    "## Outline\nA bullet list of the main sections, each starting with the time it begins as [MM:SS] "
    "([H:MM:SS] past one hour).\n"
    "Use only what the video says; don't invent facts. Keep it under about 400 words. "
    "No other sections or preamble."
)

_cache: OrderedDict[tuple, dict] = OrderedDict()
_lock = threading.Lock()


def available() -> bool:
    return bool(config.GEMINI_KEY)


def _check_id(vid: str) -> str:
    if not ID_RE.match(vid or ""):
        raise AppError("invalid_url", "That isn't a valid YouTube video.", status=400)
    return vid


def _secs(ts: str) -> int:
    parts = [int(p) for p in ts.split(":")]
    total = 0
    for p in parts:
        total = total * 60 + p
    return total


def _clock(s: float) -> str:
    s = int(round(s))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _ask(vid: str, prompt: str, max_tokens: int, json_mode: bool = False) -> str:
    media = {"fileData": {"fileUri": f"https://www.youtube.com/watch?v={vid}", "mimeType": "video/*"}}
    return _generate(media, prompt, max_tokens, json_mode)


def ask_video(vid: str, prompt: str, max_tokens: int, json_mode: bool = False) -> str:
    """Ask Gemini about a public YouTube video (Study Mode notes and quizzes)."""
    return _ask(_check_id(vid), prompt, max_tokens, json_mode)


def rescale(text: str, duration: float | None) -> str:
    """Fix [m:ss] times Gemini wrote while watching, using the video's real length."""
    f = _scale([_secs(t) for t in _TS_RE.findall(text)], duration)
    if f == 1.0:
        return text
    return _TS_RE.sub(lambda m: f"[{_clock(_secs(m.group(1)) * f)}]", text)


def _generate(media_part: dict, prompt: str, max_tokens: int, json_mode: bool = False) -> str:
    if not available():
        raise AppError("ai_off", "Transcripts and summaries for this video are unavailable right now.",
                       "Please check back a little later.", 503)
    body = {
        "contents": [{"role": "user", "parts": [media_part, {"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.2,
                             "mediaResolution": "MEDIA_RESOLUTION_LOW",  # ~100 tokens/s: fits long lectures
                             "thinkingConfig": {"thinkingLevel": "low"}},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    try:
        with httpx.Client(timeout=600) as c:
            r = c.post(URL.format(model=config.GEMINI_VIDEO_MODEL), json=body,
                       headers={"x-goog-api-key": config.GEMINI_KEY})
    except httpx.HTTPError:
        raise AppError("ai_offline", "Couldn't reach the AI service.", "Try again in a moment.", 502)
    if r.status_code == 429 or r.status_code == 503:
        raise AppError("ai_busy", "The AI service is busy right now.", "Try again in a minute.", 503)
    if r.status_code >= 400:
        try:
            msg = r.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            msg = r.text
        log.warning("Gemini YouTube request failed (%s): %s", r.status_code, msg[:300])
        low = msg.lower()
        if "private" in low or "not found" in low or "unavailable" in low or "invalid" in low:
            raise AppError("not_found", "This video can't be read.", "It may be private, age-restricted or removed.", 422)
        if r.status_code in (401, 403):
            raise AppError("ai_auth", "Transcripts and summaries for this video are unavailable right now.",
                           "Please check back a little later.", 503)
        raise AppError("ai_failed", "Couldn't read this video.", "Try again, or try a shorter video.", 502)
    data = r.json()
    cand = (data.get("candidates") or [{}])[0]
    reason = cand.get("finishReason")
    if reason == "RECITATION":
        raise AppError("ai_recitation", "A word-for-word transcript isn't available for this video.",
                       "It looks like published material. The Summary tab can still give you the key points.", 422)
    if reason in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST") or (data.get("promptFeedback") or {}).get("blockReason"):
        raise AppError("ai_refused", "The AI declined to process this video.", status=422)
    text = "".join(p.get("text", "") for p in (cand.get("content") or {}).get("parts", []) if not p.get("thought")).strip()
    if not text:
        raise AppError("ai_empty", "The AI returned nothing for this video.", "Try again.", 502)
    return text


def _scale(times: list[int], duration: float | None) -> float:
    """Factor that maps Gemini's times onto the real video length (1.0 when they already fit)."""
    if not duration or not times:
        return 1.0
    last = max(times)
    if last <= duration * 1.03:
        return 1.0
    return duration / (last + 3)


def parse_lines(text: str) -> list[tuple[int, str]]:
    lines = []
    for line in text.splitlines():
        m = LINE_RE.match(line)
        if m and m.group(2).strip():
            lines.append((_secs(m.group(1)), m.group(2).strip()))
    return lines


def to_cues(lines: list[tuple[int, str]], duration: float | None) -> list[tuple[float, float, str]]:
    f = _scale([t for t, _ in lines], duration)
    cues = []
    for i, (t, txt) in enumerate(lines):
        start = t * f
        end = lines[i + 1][0] * f if i + 1 < len(lines) else start + 4
        if duration:
            end = min(end, duration)
        cues.append((round(start, 2), round(max(end, start + 0.5), 2), txt))
    return cues


def transcribe_audio(path, duration: float | None, mime: str = "audio/ogg") -> list[tuple[float, float, str]]:
    """Speech-to-text for any video's audio (used when faster-whisper isn't installed). Audio is sent inline."""
    import base64

    data = base64.b64encode(open(path, "rb").read()).decode()
    text = _generate({"inlineData": {"mimeType": mime, "data": data}}, TRANSCRIPT_PROMPT, 60000)
    lines = parse_lines(text)
    if not lines:
        raise AppError("stt_empty", "No speech was found in this video.", status=422)
    return to_cues(lines, duration)


def transcript(vid: str, duration: float | None) -> list[dict]:
    vid = _check_id(vid)
    key = ("t", vid)
    with _lock:
        raw = _cache.get(key)
    if raw is None:
        lines = parse_lines(_ask(vid, TRANSCRIPT_PROMPT, 60000))
        if not lines:
            raise AppError("ai_empty", "No speech was found in this video.", status=422)
        raw = {"lines": lines}
        with _lock:
            _cache[key] = raw
            while len(_cache) > 200:
                _cache.popitem(last=False)
    return [{"start": a, "end": b, "text": t} for a, b, t in to_cues(raw["lines"], duration)]


_TS_RE = re.compile(r"\[((?:\d{1,2}:)?\d{1,3}:\d{2})\]")


def summary(vid: str, out_lang: str, duration: float | None) -> str:
    vid = _check_id(vid)
    language = {"hi": "Hindi (Devanagari script)"}.get(out_lang, "English")
    key = ("s", vid, out_lang)
    with _lock:
        text = _cache.get(key)
    if text is None:
        text = _ask(vid, SUMMARY_PROMPT.format(language=language), 6000)
        with _lock:
            _cache[key] = text
    f = _scale([_secs(t) for t in _TS_RE.findall(text)], duration)
    if f == 1.0:
        return text
    return _TS_RE.sub(lambda m: f"[{_clock(_secs(m.group(1)) * f)}]", text)
