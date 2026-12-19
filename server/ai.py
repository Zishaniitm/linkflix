"""Optional AI features.

* Summary: an LLM reads the transcript and writes a TL;DR, key points and a timestamped outline.
  Uses Gemini when GEMINI_API_KEY is set, otherwise Claude (ANTHROPIC_API_KEY + the `anthropic` package).
* Speech-to-text: when a video has no captions, faster-whisper turns its audio into a transcript
  on this machine (free, no API). Needs `pip install faster-whisper`.

Both are switched off automatically when their requirements are missing.
"""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

from . import config, subs
from .errors import AppError
from .extractor import Media, has_audio

log = logging.getLogger("linkflix.ai")
# Hugging Face's "xet" transfer can hang on some networks; plain HTTPS downloads of the model are reliable.
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("HF_HUB_DOWNLOAD_TIMEOUT", "60")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
MAX_TRANSCRIPT_CHARS = 600_000  # ~150k tokens; longer transcripts are refused rather than silently cut


# ------------------------------------------------------------------ availability
def summary_provider() -> str | None:
    if config.GEMINI_KEY:
        return "gemini"
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN") or os.environ.get("LINKFLIX_AI_SUMMARY") == "1":
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return None
        return "claude"
    return None


def summary_available() -> bool:
    return summary_provider() is not None


def whisper_available() -> bool:
    if os.environ.get("LINKFLIX_WHISPER", "1") == "0" or not config.FFMPEG:
        return False
    try:
        import faster_whisper  # noqa: F401
    except ImportError:
        return False
    return True


# ------------------------------------------------------------------ per-IP hourly budget
class HourlyLimit:
    def __init__(self, per_hour: int):
        self.per_hour = per_hour
        self.hits: dict[str, list[float]] = {}
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.time()
        with self.lock:
            q = [t for t in self.hits.get(key, []) if now - t < 3600]
            if len(q) >= self.per_hour:
                raise AppError("ai_limit", "You've used the AI tools a lot this hour.", "Try again a bit later.", 429)
            q.append(now)
            self.hits[key] = q


limit = HourlyLimit(config.AI_PER_HOUR)


# ------------------------------------------------------------------ summary (Gemini or Claude)
_summaries: OrderedDict[tuple, str] = OrderedDict()
_client = None

SYSTEM = (
    "You summarize video transcripts for viewers who want the gist before (or instead of) watching. "
    "Write in clear, plain language. Use only what the transcript says; don't invent facts. "
    "Format the answer in Markdown with exactly these sections:\n"
    "## TL;DR\nTwo or three sentences.\n"
    "## Key points\n4–8 bullet points with the most useful ideas, facts or steps.\n"
    "## Outline\nA bullet list of the main sections, each starting with its timestamp in [m:ss] form "
    "taken from the transcript.\n"
    "Keep the whole answer under about 350 words. Don't add any other sections or a preamble."
)


def _get_client():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.Anthropic()
    return _client


def summarize(media: Media, cues: list, lang_key: str, out_lang: str) -> str:
    key = (media.vid, lang_key, out_lang)
    if key in _summaries:
        return _summaries[key]
    if not cues:
        raise AppError("no_transcript", "This video has no transcript to summarize.",
                       "Generate a transcript first (Transcript tab).", 400)
    text = subs.to_txt(cues, timestamps=True)
    if len(text) > MAX_TRANSCRIPT_CHARS:
        raise AppError("too_long", "This video is too long to summarize in one go.",
                       "Try a shorter video (under ~8 hours of speech).", 413)
    language = {"hi": "Hindi (Devanagari script)", "en": "English"}.get(out_lang, "English")
    title = media.info.get("title") or "Untitled"
    prompt = (f"Video title: {title}\nChannel: {media.info.get('uploader') or 'unknown'}\n\n"
              f"<transcript>\n{text}</transcript>\n\nWrite the summary in {language}.")

    out = _ask_gemini(prompt) if summary_provider() == "gemini" else _ask_claude(prompt)
    if not out:
        raise AppError("ai_empty", "The AI returned an empty summary.", "Try again.", 502)
    _summaries[key] = out
    while len(_summaries) > 300:
        _summaries.popitem(last=False)
    return out


GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def ask(prompt: str, system: str, max_tokens: int = 4000, json_mode: bool = False) -> str:
    """One question to whichever AI service this server has (Gemini first, then Claude)."""
    provider = summary_provider()
    if not provider:
        raise AppError("ai_off", "AI features are unavailable right now.", "Please check back a little later.", 501)
    if provider == "gemini":
        return _ask_gemini(prompt, system, max_tokens, json_mode)
    return _ask_claude(prompt, system, max_tokens)


def _ask_gemini(prompt: str, system: str = SYSTEM, max_tokens: int = 4000, json_mode: bool = False) -> str:
    import httpx

    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"maxOutputTokens": max_tokens, "temperature": 0.4, "thinkingConfig": {"thinkingLevel": "low"}},
    }
    if json_mode:
        body["generationConfig"]["responseMimeType"] = "application/json"
    url = GEMINI_URL.format(model=config.GEMINI_MODEL)
    headers = {"x-goog-api-key": config.GEMINI_KEY}
    try:
        with httpx.Client(timeout=180) as c:
            r = c.post(url, json=body, headers=headers)
            if r.status_code == 400 and "thinking" in r.text.lower():  # older models don't take thinkingLevel
                body["generationConfig"].pop("thinkingConfig")
                r = c.post(url, json=body, headers=headers)
    except httpx.HTTPError:
        raise AppError("ai_offline", "Couldn't reach the AI service.", "Check the server's internet connection.", 502)
    if r.status_code in (401, 403):
        raise AppError("ai_auth", "The AI service isn't set up correctly on this server.",
                       "The site owner needs to set a valid GEMINI_API_KEY.", 503)
    if r.status_code == 429:
        raise AppError("ai_busy", "The AI service is busy right now.", "Try again in a minute.", 503)
    if r.status_code >= 400:
        try:
            msg = r.json()["error"]["message"]
        except (ValueError, KeyError, TypeError):
            msg = r.text
        log.warning("Gemini request failed (%s): %s", r.status_code, msg[:300])
        raise AppError("ai_failed", "The AI request failed.", "Please try again.", 502)
    data = r.json()
    if data.get("promptFeedback", {}).get("blockReason"):
        raise AppError("ai_refused", "The AI declined to summarize this video.", status=422)
    cand = (data.get("candidates") or [{}])[0]
    if cand.get("finishReason") in ("SAFETY", "PROHIBITED_CONTENT", "BLOCKLIST", "RECITATION"):
        raise AppError("ai_refused", "The AI declined to summarize this video.", status=422)
    parts = (cand.get("content") or {}).get("parts") or []
    return "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()


def _ask_claude(prompt: str, system: str = SYSTEM, max_tokens: int = 4000) -> str:
    import anthropic

    try:
        resp = _get_client().beta.messages.create(
            model=config.AI_MODEL,
            max_tokens=max_tokens,
            system=system,
            output_config={"effort": "low"},  # summaries don't need deep reasoning; keeps cost/latency low
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        )
    except anthropic.AuthenticationError:
        raise AppError("ai_auth", "The AI service isn't set up correctly on this server.",
                       "The site owner needs to set a valid ANTHROPIC_API_KEY.", 503)
    except anthropic.RateLimitError:
        raise AppError("ai_busy", "The AI service is busy right now.", "Try again in a minute.", 503)
    except anthropic.APIStatusError as exc:
        log.warning("summary failed: %s", exc)
        raise AppError("ai_failed", "The AI request failed.", "Please try again.", 502)
    except anthropic.APIConnectionError:
        raise AppError("ai_offline", "Couldn't reach the AI service.", "Check the server's internet connection.", 502)
    if resp.stop_reason == "refusal":
        raise AppError("ai_refused", "The AI declined to process this video.", status=422)
    return "".join(b.text for b in resp.content if b.type == "text").strip()


# ------------------------------------------------------------------ speech-to-text (faster-whisper)
@dataclass
class SttJob:
    vid: str
    status: str = "queued"  # queued, extracting, loading (model download, first time), transcribing, done, error
    progress: float = 0.0
    language: str | None = None
    error: str | None = None
    cues: list = field(default_factory=list)
    created: float = field(default_factory=time.time)

    def public(self) -> dict:
        return {"status": self.status, "progress": round(self.progress, 1), "language": self.language,
                "error": self.error, "lines": len(self.cues)}


_jobs: OrderedDict[str, SttJob] = OrderedDict()
_jobs_lock = threading.Lock()
_worker_lock = threading.Lock()  # one transcription at a time: it's CPU heavy
_model = None


def stt_status(vid: str) -> dict | None:
    job = _jobs.get(vid)
    return job.public() if job else None


def stt_cues(vid: str) -> list:
    job = _jobs.get(vid)
    if not job or job.status != "done":
        raise AppError("no_ai_transcript", "The AI transcript isn't ready yet.", status=404)
    return job.cues


def stt_engine() -> str | None:
    """faster-whisper on this machine when installed (free, private); otherwise Gemini when a key is set."""
    if whisper_available():
        return "whisper"
    if config.GEMINI_KEY and config.FFMPEG:
        return "gemini"
    return None


def stt_available() -> bool:
    return stt_engine() is not None


GEMINI_STT_MAX_MIN = 120  # audio is sent inline (~12 MB per hour at 16 kbps opus)


def start_stt(media: Media) -> dict:
    engine = stt_engine()
    if not engine:
        raise AppError("no_stt", "Automatic transcripts aren't available right now.", "Please check back a little later.", 501)
    dur = media.info.get("duration") or 0
    if engine == "gemini" and dur and dur > GEMINI_STT_MAX_MIN * 60:
        raise AppError("too_long", f"AI transcripts are limited to {GEMINI_STT_MAX_MIN} minutes per video.", status=413)
    if dur and dur > config.WHISPER_MAX_MINUTES * 60:
        raise AppError("too_long", f"AI transcripts are limited to {int(config.WHISPER_MAX_MINUTES)} minutes per video "
                       "on this server.", status=413)
    with _jobs_lock:
        job = _jobs.get(media.vid)
        if job and job.status in ("queued", "extracting", "loading", "transcribing", "done"):
            return job.public()
        job = SttJob(vid=media.vid)
        _jobs[media.vid] = job
        while len(_jobs) > 100:
            _jobs.popitem(last=False)
    threading.Thread(target=_run_stt, args=(job, media), daemon=True, name="stt").start()
    return job.public()


def _audio_source(media: Media) -> dict:
    f = media.best_audio(streamable=True) or media.best_audio(streamable=False)
    if f:
        return f
    muxed = [x for x in media.formats if has_audio(x) and x.get("url")]
    if not muxed:
        raise AppError("no_audio", "This video has no audio track to transcribe.", status=422)
    return min(muxed, key=lambda x: x.get("tbr") or 1e9)  # smallest file is enough for speech


def _read_wav(path: Path):
    """16 kHz mono PCM -> float32 array (avoids faster-whisper's PyAV decoder, which breaks on new PyAV)."""
    import wave

    import numpy as np

    with wave.open(str(path), "rb") as w:
        data = w.readframes(w.getnframes())
    return np.frombuffer(data, dtype=np.int16).astype(np.float32) / 32768.0


def _run_gemini_stt(job: SttJob, media: Media, f: dict, tmp: Path) -> None:
    from . import ytgemini
    from .streaming import _input_args, _proc_env

    audio = tmp / "audio.ogg"
    cmd = [config.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *_input_args(media, f, 0.0),
           "-vn", "-ac", "1", "-ar", "16000", "-c:a", "libopus", "-b:a", "16k", str(audio)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=_proc_env(), creationflags=NO_WINDOW)
    if r.returncode != 0 or not audio.exists():
        raise AppError("stt_audio", "Couldn't read this video's audio.", (r.stderr or "")[-160:])
    job.status, job.progress = "transcribing", 10.0
    job.cues = ytgemini.transcribe_audio(audio, media.info.get("duration"), "audio/ogg")
    job.progress, job.status = 100.0, "done"


def _run_stt(job: SttJob, media: Media) -> None:
    global _model
    tmp = Path(tempfile.mkdtemp(prefix="lf-stt-"))
    try:
        with _worker_lock:
            job.status = "extracting"
            from .streaming import _input_args, _proc_env  # local import: avoids a cycle at startup

            f = _audio_source(media)
            if stt_engine() == "gemini":
                _run_gemini_stt(job, media, f, tmp)
                return
            wav = tmp / "audio.wav"
            cmd = [config.FFMPEG, "-hide_banner", "-loglevel", "error", "-y", *_input_args(media, f, 0.0),
                   "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", str(wav)]
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=_proc_env(),
                               creationflags=NO_WINDOW)
            if r.returncode != 0 or not wav.exists():
                raise AppError("stt_audio", "Couldn't read this video's audio.", (r.stderr or "")[-160:])

            if _model is None:
                job.status = "loading"
                from faster_whisper import WhisperModel

                _model = WhisperModel(config.WHISPER_MODEL, device="cpu", compute_type="int8")
            job.status = "transcribing"
            segments, info = _model.transcribe(_read_wav(wav), vad_filter=True, beam_size=1)
            job.language = info.language
            total = info.duration or media.info.get("duration") or 0
            cues = []
            for seg in segments:
                text = seg.text.strip()
                if text:
                    cues.append((float(seg.start), float(seg.end), text))
                if total:
                    job.progress = min(99.0, seg.end / total * 100)
            if not cues:
                raise AppError("stt_empty", "No speech was found in this video.")
            job.cues = cues
            job.progress, job.status = 100.0, "done"
    except AppError as exc:
        job.status, job.error = "error", exc.message
    except Exception as exc:  # noqa: BLE001
        log.exception("speech-to-text failed")
        job.status, job.error = "error", f"Speech-to-text failed: {str(exc)[:140]}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
