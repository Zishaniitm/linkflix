"""Subtitle parsing/convert: VTT, SRT and YouTube json3 -> clean cue list -> VTT/SRT."""
from __future__ import annotations

import html
import json
import re

Cue = tuple[float, float, str]

_TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")
_TAG = re.compile(r"<[^>]+>")


def _ts(s: str) -> float:
    m = _TS.search(s)
    if not m:
        return 0.0
    h, mnt, sec, ms = m.groups()
    return int(h or 0) * 3600 + int(mnt) * 60 + int(sec) + int(ms.ljust(3, "0")) / 1000


def parse_vtt_or_srt(text: str) -> list[Cue]:
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [l for l in block.split("\n") if l.strip()]
        idx = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if idx is None:
            continue
        start_s, end_s = lines[idx].split("-->", 1)
        body = "\n".join(lines[idx + 1:])
        body = html.unescape(_TAG.sub("", body)).strip()
        if body:
            cues.append((_ts(start_s), _ts(end_s.strip().split(" ")[0]), body))
    return _dedupe_rolling(cues)


def _dedupe_rolling(cues: list[Cue]) -> list[Cue]:
    """YouTube auto-captions repeat the previous line in every cue; strip that."""
    out: list[Cue] = []
    prev_lines: list[str] = []
    for start, end, body in cues:
        lines = body.split("\n")
        if prev_lines and len(lines) > 1 and lines[0] == prev_lines[-1]:
            lines = lines[1:]
        new_body = "\n".join(lines).strip()
        prev_lines = body.split("\n")
        if not new_body or end - start < 0.02:
            continue
        if out and out[-1][2] == new_body:
            out[-1] = (out[-1][0], end, new_body)
            continue
        out.append((start, end, new_body))
    return out


def parse_json3(text: str) -> list[Cue]:
    data = json.loads(text)
    cues: list[Cue] = []
    for ev in data.get("events", []):
        segs = ev.get("segs")
        if not segs or "tStartMs" not in ev:
            continue
        body = "".join(s.get("utf8", "") for s in segs).strip()
        if not body:
            continue
        start = ev["tStartMs"] / 1000
        end = start + ev.get("dDurationMs", 2000) / 1000
        cues.append((start, end, body))
    # trim overlaps so lines don't stack
    for i in range(len(cues) - 1):
        s, e, b = cues[i]
        if e > cues[i + 1][0]:
            cues[i] = (s, max(s + 0.3, cues[i + 1][0]), b)
    return cues


def _fmt(t: float, sep: str) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def to_vtt(cues: list[Cue]) -> str:
    out = ["WEBVTT", ""]
    for s, e, b in cues:
        out += [f"{_fmt(s, '.')} --> {_fmt(e, '.')}", b, ""]
    return "\n".join(out)


def to_srt(cues: list[Cue]) -> str:
    out = []
    for n, (s, e, b) in enumerate(cues, 1):
        out += [str(n), f"{_fmt(s, ',')} --> {_fmt(e, ',')}", b, ""]
    return "\n".join(out)


def pick_source(items: list[dict]) -> dict | None:
    by_ext = {i.get("ext"): i for i in items if i.get("url")}
    for ext in ("json3", "vtt", "srt"):
        if ext in by_ext:
            return by_ext[ext]
    return None


def parse(ext: str, text: str) -> list[Cue]:
    if ext == "json3":
        return parse_json3(text)
    return parse_vtt_or_srt(text)


def _clock(t: float) -> str:
    t = int(t)
    h, rest = divmod(t, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def to_txt(cues: list[Cue], timestamps: bool = True) -> str:
    """Readable transcript. Without timestamps, lines are joined into paragraphs (~every 30 s)."""
    if timestamps:
        return "\n".join(f"[{_clock(s)}] {b.replace(chr(10), ' ')}" for s, _, b in cues) + "\n"
    paras, cur, para_start = [], [], 0.0
    for s, _, b in cues:
        if cur and (s - para_start > 60 or (s - para_start > 30 and cur[-1].rstrip().endswith((".", "?", "!", "।")))):
            paras.append(" ".join(cur))
            cur, para_start = [], s
        if not cur:
            para_start = s
        cur.append(b.replace("\n", " ").strip())
    if cur:
        paras.append(" ".join(cur))
    return "\n\n".join(paras) + "\n"
