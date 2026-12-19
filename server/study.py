"""Study Mode: short notes, key points and quizzes made from what the teacher says in a lecture.

The lecture's own captions are used when this server can read them (fast, exact). Otherwise Gemini
watches the public YouTube video itself. Results are cached, so a class of students opening the same
lecture costs one AI call.
"""
from __future__ import annotations

import json
import re
import threading
from collections import OrderedDict

from . import ai, subs, ytgemini
from .errors import AppError
from .extractor import Media

MAX_CHARS = 400_000  # about 6 hours of speech

NOTES_SYSTEM = (
    "You are a patient teacher who turns a lecture into revision notes for a student. Use only what the "
    "lecture says; never invent facts. Write in clear, simple language, in Markdown, with exactly these sections:\n"
    "## Short notes\nThe lecture in 6–12 compact bullet points, in the order it was taught.\n"
    "## Key points\nThe 4–8 things most worth remembering. Start each with the time it is taught as [m:ss] "
    "([h:mm:ss] past one hour).\n"
    "## Important terms\nEach term in **bold**, followed by a one-line meaning. Skip this section if there are none.\n"
    "## Formulas & examples\nAny formulas, rules, code or worked examples, written exactly. Skip if there are none.\n"
    "## Concept map\nA nested bullet list (at most 3 levels) showing how the main ideas connect: the topic at the "
    "top, then its parts, then details.\n"
    "## Quick revision\nThree to five one-line questions a student should be able to answer after this lecture.\n"
    "Write all maths in plain text with Unicode symbols (x², √2, a × b, θ, π, →, ≤, vectors as [1, 2]); never "
    "use LaTeX, $ signs or backslash commands. No preamble and no other sections."
)

QUIZ_SYSTEM = (
    "You write fair multiple-choice questions that check whether a student understood a lecture. Use only what "
    "the lecture says. Mix easy, medium and hard questions; test understanding, not trivia. Each question has "
    "exactly 4 options and exactly one correct answer, and the wrong options must be plausible. Reply with JSON "
    'only, in this shape: {"questions": [{"q": "question", "options": ["A", "B", "C", "D"], "answer": 0, '
    '"explain": "one sentence on why", "t": "m:ss"}]} where "answer" is the index of the correct option and '
    '"t" is when the lecture covers it. Write maths in plain text with Unicode symbols (x², √2, θ), never LaTeX.'
)

LANG = {"hi": "Hindi (Devanagari script)", "en": "English"}

_cache: OrderedDict[tuple, object] = OrderedDict()
_lock = threading.Lock()


def _cached(key: tuple, make):
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    value = make()
    with _lock:
        _cache[key] = value
        while len(_cache) > 400:
            _cache.popitem(last=False)
    return value


def pick_track(m: Media) -> tuple[str, bool] | None:
    """The caption track that best carries what the teacher says."""
    tracks = m.subtitle_tracks()
    if not tracks:
        return None
    spoken = (m.info.get("language") or "").split("-")[0]

    def rank(t: dict) -> tuple:
        base = t["lang"].replace("-orig", "").split("-")[0]
        return (t["auto"],                                  # captions written by people first
                not t["lang"].endswith("-orig"),            # then the original spoken language
                base != spoken, base not in ("en", "hi"))
    best = sorted(tracks, key=rank)[0]
    return best["lang"], best["auto"]


def _transcript_text(cues: list) -> str:
    text = subs.to_txt(cues, timestamps=True)
    if not text.strip():
        raise AppError("no_transcript", "This lecture has no transcript.", status=422)
    if len(text) > MAX_CHARS:
        raise AppError("too_long", "This lecture is too long for notes in one go.", "Try a shorter video.", 413)
    return text


def _prompt(title: str, out: str, body: str) -> str:
    return f"Lecture title: {title}\n\n{body}\n\nWrite everything in {LANG.get(out, 'English')}."


# ------------------------------------------------------------------ notes
def notes_from_cues(m: Media, cues: list, out: str) -> str:
    def make():
        text = _transcript_text(cues)
        title = m.info.get("title") or "Lecture"
        res = ai.ask(_prompt(title, out, f"<transcript>\n{text}</transcript>"), NOTES_SYSTEM, 6000)
        if not res:
            raise AppError("ai_empty", "The AI returned no notes.", "Try again.", 502)
        return res
    return _cached(("notes", m.vid, out), make)


def notes_from_youtube(ytid: str, title: str, out: str, duration: float | None) -> str:
    def make():
        prompt = NOTES_SYSTEM + "\n\n" + _prompt(title or "this video", out, "Watch and listen to this lecture video.")
        return ytgemini.ask_video(ytid, prompt, 7000)
    return ytgemini.rescale(_cached(("notes-yt", ytid, out), make), duration)


# ------------------------------------------------------------------ quiz
def _clock(s: float) -> str:
    s = int(max(0, s))
    h, m, sec = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m}:{sec:02d}"


def _secs(t: str) -> int:
    n = 0
    for part in str(t).split(":"):
        n = n * 60 + int(part)
    return n


def parse_quiz(text: str, duration: float | None = None, scale: float = 1.0) -> list[dict]:
    """Keep only well-formed questions; the AI's JSON is checked, never trusted."""
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        data = json.loads(text)
    except ValueError:
        m = re.search(r"\{.*\}", text, re.S)
        try:
            data = json.loads(m.group(0)) if m else {}
        except ValueError:
            data = {}
    items = data.get("questions") if isinstance(data, dict) else data
    out = []
    for it in items if isinstance(items, list) else []:
        if not isinstance(it, dict):
            continue
        q, opts, ans = it.get("q") or it.get("question"), it.get("options"), it.get("answer")
        if not isinstance(q, str) or not isinstance(opts, list) or not 2 <= len(opts) <= 6:
            continue
        opts = [str(o).strip() for o in opts]
        if isinstance(ans, str):
            ans = opts.index(ans) if ans in opts else (ord(ans.strip()[:1].upper()) - 65 if ans.strip() else -1)
        if not isinstance(ans, int) or not 0 <= ans < len(opts) or len(set(opts)) != len(opts):
            continue
        t = None
        raw_t = str(it.get("t") or "").strip("[]() ")
        if re.fullmatch(r"(?:\d{1,2}:)?\d{1,3}:\d{2}", raw_t):
            secs = _secs(raw_t) * scale
            if not duration or secs <= duration:
                t = _clock(secs)
        out.append({"q": q.strip(), "options": opts, "answer": ans,
                    "explain": str(it.get("explain") or "").strip(), "t": t})
    if not out:
        raise AppError("ai_failed", "Couldn't make a quiz from this lecture.", "Try again.", 502)
    return out


def quiz_from_cues(m: Media, cues: list, n: int, out: str) -> list[dict]:
    def make():
        text = _transcript_text(cues)
        title = m.info.get("title") or "Lecture"
        res = ai.ask(_prompt(title, out, f"<transcript>\n{text}</transcript>\n\nWrite {n} questions."),
                     QUIZ_SYSTEM, 8000, json_mode=True)
        return parse_quiz(res, m.info.get("duration"))
    return _cached(("quiz", m.vid, n, out), make)


def quiz_from_youtube(ytid: str, title: str, n: int, out: str, duration: float | None) -> list[dict]:
    def make():
        prompt = QUIZ_SYSTEM + "\n\n" + _prompt(title or "this video", out,
                                                f"Watch and listen to this lecture video, then write {n} questions.")
        return ytgemini.ask_video(ytid, prompt, 8000, json_mode=True)
    key = ("quiz-yt", ytid, n, out)
    raw = _cached(key, make)
    times = [_secs(t) for t in re.findall(r'"t"\s*:\s*"((?:\d{1,2}:)?\d{1,3}:\d{2})"', raw)]
    try:
        return parse_quiz(raw, duration, ytgemini._scale(times, duration))
    except AppError:
        with _lock:
            _cache.pop(key, None)  # don't keep an answer that couldn't be used
        raise
