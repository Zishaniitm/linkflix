"""Download manager: a small job queue on worker threads, with live progress."""
from __future__ import annotations

import copy
import json
import re
import shutil
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path

import yt_dlp

from . import config
from .errors import AppError, friendly
from .extractor import LFYDL, Media, _acodec_rank, _vcodec_rank, has_audio, has_video, ydl_options


AUDIO_LABELS = {
    "mp3-320": "MP3 · 320 kbps", "mp3-192": "MP3 · 192 kbps", "mp3-128": "MP3 · 128 kbps",
    "m4a": "M4A · original", "opus": "OPUS · original", "wav": "WAV · lossless", "flac": "FLAC · lossless",
}


@dataclass
class Job:
    id: str
    vid: str
    title: str
    kind: str  # video | audio
    quality: str
    label: str
    container: str
    status: str = "queued"  # queued, downloading, processing, done, error, cancelled
    progress: float = 0.0
    downloaded: int = 0
    total: int | None = None
    speed: float | None = None
    eta: int | None = None
    stage: str = "Waiting in queue"
    filename: str | None = None
    size: int | None = None
    error: str | None = None
    created: float = field(default_factory=time.time)
    finished: float | None = None
    owner: str = ""  # anonymous browser id; people only see their own downloads

    def public(self) -> dict:
        d = asdict(self)
        d.pop("owner", None)
        d["file_url"] = f"/api/downloads/{self.id}/file" if self.status == "done" else None
        return d


class DownloadManager:
    def __init__(self):
        self.jobs: dict[str, Job] = {}
        self.cancel_flags: dict[str, threading.Event] = {}
        self.pool = ThreadPoolExecutor(max_workers=config.MAX_PARALLEL_DOWNLOADS, thread_name_prefix="dl")
        self.lock = threading.Lock()
        self.index = config.DOWNLOAD_DIR / "jobs.json"
        self._load()
        if config.FILE_TTL_HOURS > 0:
            threading.Thread(target=self._janitor, daemon=True, name="dl-janitor").start()

    def _janitor(self) -> None:
        """Deletes finished files after FILE_TTL_HOURS so a public server's disk never fills up."""
        while True:
            cutoff = time.time() - config.FILE_TTL_HOURS * 3600
            with self.lock:
                old = [j.id for j in self.jobs.values()
                       if j.status in ("done", "error", "cancelled") and (j.finished or j.created) < cutoff]
            for jid in old:
                try:
                    self.delete(jid)
                except AppError:
                    pass
            # stray folders (e.g. after a crash)
            for d in config.DOWNLOAD_DIR.iterdir():
                if d.is_dir() and d.name not in self.jobs and d.stat().st_mtime < cutoff:
                    shutil.rmtree(d, ignore_errors=True)
            time.sleep(600)

    # ------------------------------------------------------------ persistence (finished jobs survive restarts)
    def _load(self) -> None:
        try:
            saved = json.loads(self.index.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        for d in saved:
            d.pop("file_url", None)
            try:
                job = Job(**d)
            except TypeError:
                continue
            if job.filename and (config.DOWNLOAD_DIR / job.id / job.filename).exists():
                self.jobs[job.id] = job
                self.cancel_flags[job.id] = threading.Event()

    def _save(self) -> None:
        with self.lock:
            done = [asdict(j) for j in self.jobs.values() if j.status == "done"]
        try:
            tmp = self.index.with_suffix(".tmp")
            tmp.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(self.index)
        except OSError:
            pass

    # ------------------------------------------------------------ format choice
    @staticmethod
    def _video_selector(media: Media, quality: str, container: str) -> tuple[str, int]:
        fs = media.formats
        if quality in ("best", "0"):
            pool = [f for f in fs if has_video(f)]
            h = None
        else:
            h = int(quality)
            pool = [f for f in fs if has_video(f) and f.get("height") == h]
        hcap = f"[height<={h}]" if h else ""
        fallback = f"bv*{hcap}+ba/b{hcap}/bv*+ba/b"
        if not pool:
            return fallback, 2
        muxed = [f for f in pool if has_audio(f)]
        video_only = [f for f in pool if not has_audio(f)]
        if video_only:
            prefer_avc = container == "mp4"
            v = max(video_only, key=lambda f: ((_vcodec_rank(f) if prefer_avc else 0), f.get("tbr") or 0))
            auds = [f for f in fs if has_audio(f) and not has_video(f)]
            if auds:
                a = max(auds, key=lambda f: ((_acodec_rank(f) == 3) if container == "mp4" else 0,
                                             f.get("abr") or f.get("tbr") or 0))
                return f"{v['format_id']}+{a['format_id']}/{fallback}", 2
            return f"{v['format_id']}/{fallback}", 1
        best = max(muxed, key=lambda f: f.get("tbr") or 0)
        return f"{best['format_id']}/{fallback}", 1

    # ------------------------------------------------------------ public API
    def create(self, media: Media, kind: str, quality: str, container: str = "mp4", owner: str = "") -> Job:
        if kind not in ("video", "audio"):
            raise AppError("bad_kind", "Unknown download type.", status=400)
        if kind == "video" and container not in ("mp4", "mkv", "webm"):
            container = "mp4"
        if kind == "video":
            label = next((q["label"] for q in media.quality_options() if q["key"] == quality), quality)
            label = f"{label} · {container.upper()}"
        else:
            label = AUDIO_LABELS.get(quality)
            if not label:
                raise AppError("bad_quality", "Unknown audio quality.", status=400)
        with self.lock:
            active = sum(1 for j in self.jobs.values()
                         if j.owner == owner and j.status in ("queued", "downloading", "processing"))
        if active >= config.MAX_ACTIVE_DOWNLOADS_PER_USER:
            raise AppError("too_many", "You already have several downloads running.",
                           "Wait for one to finish, then try again.", 429)
        job = Job(id=uuid.uuid4().hex[:20], vid=media.vid, title=media.info.get("title") or "video",
                  kind=kind, quality=quality, label=label, container=container, owner=owner)
        flag = threading.Event()
        with self.lock:
            self.jobs[job.id] = job
            self.cancel_flags[job.id] = flag
        self.pool.submit(self._run, job, media, flag)
        return job

    @staticmethod
    def _visible(job: Job, owner: str) -> bool:
        # Local use: jobs made before owners existed (owner "") stay visible to everyone on this PC.
        return job.owner == owner or (not config.PUBLIC and job.owner == "")

    def list(self, owner: str = "") -> list[dict]:
        with self.lock:
            mine = [j for j in self.jobs.values() if self._visible(j, owner)]
        return [j.public() for j in sorted(mine, key=lambda j: j.created, reverse=True)]

    def get(self, jid: str, owner: str | None = None) -> Job:
        job = self.jobs.get(jid)
        if not job or (owner is not None and not self._visible(job, owner)):
            raise AppError("no_job", "Download not found.", status=404)
        return job

    def cancel(self, jid: str, owner: str | None = None) -> Job:
        job = self.get(jid, owner)
        self.cancel_flags[jid].set()
        if job.status == "queued":
            job.status, job.stage = "cancelled", "Cancelled"
        return job

    def delete(self, jid: str, owner: str | None = None) -> None:
        job = self.get(jid, owner)
        self.cancel_flags[jid].set()
        shutil.rmtree(config.DOWNLOAD_DIR / jid, ignore_errors=True)
        with self.lock:
            self.jobs.pop(job.id, None)
        self._save()

    def file_path(self, jid: str) -> Path:
        job = self.get(jid)
        if job.status != "done" or not job.filename:
            raise AppError("not_ready", "File isn't ready yet.", status=409)
        p = config.DOWNLOAD_DIR / jid / job.filename
        if not p.exists():
            raise AppError("file_missing", "The file was removed from disk.", status=410)
        return p

    # ------------------------------------------------------------ worker
    def _run(self, job: Job, media: Media, flag: threading.Event) -> None:
        if flag.is_set():
            return
        out_dir = config.DOWNLOAD_DIR / job.id
        out_dir.mkdir(parents=True, exist_ok=True)
        job.status, job.stage = "downloading", "Preparing download…"
        parts_state: dict[str, tuple[int, int | None]] = {}
        order: list[str] = []

        if job.kind == "video":
            selector, expected_parts = self._video_selector(media, job.quality, job.container)
            extra = {"format": selector, "merge_output_format": job.container}
        else:
            expected_parts = 1
            codec, _, kbps = job.quality.partition("-")
            fmt = {"m4a": "ba[ext=m4a]/ba/b", "opus": "ba[acodec^=opus]/ba/b"}.get(codec, "ba/b")
            pp = {"key": "FFmpegExtractAudio", "preferredcodec": codec}
            if kbps:
                pp["preferredquality"] = kbps
            post = [pp]
            if codec != "wav":  # WAV can't hold tags
                post.append({"key": "FFmpegMetadata"})
            extra = {"format": fmt, "postprocessors": post}

        def hook(d: dict) -> None:
            if flag.is_set():
                raise yt_dlp.utils.DownloadCancelled("cancelled")
            name = d.get("filename") or "x"
            if name not in parts_state:
                order.append(name)
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                parts_state[name] = (d.get("downloaded_bytes") or 0, total)
                frac = (d.get("downloaded_bytes") or 0) / total if total else 0
                idx = order.index(name)
                parts = max(expected_parts, len(order))
                job.progress = round(min(99.0, (idx + min(frac, 1.0)) / parts * 100), 1)
                job.downloaded = sum(v[0] for v in parts_state.values())
                totals = [v[1] for v in parts_state.values()]
                job.total = sum(t for t in totals if t) or None
                job.speed = d.get("speed")
                job.eta = d.get("eta")
                part_name = "audio" if (job.kind == "audio" or idx == 1) else "video"
                job.stage = f"Downloading {part_name}" + (f" ({idx + 1}/{parts})" if parts > 1 else "")
            elif d["status"] == "finished":
                done = parts_state.get(name, (0, None))
                parts_state[name] = (done[1] or done[0], done[1] or done[0])

        def pp_hook(d: dict) -> None:
            if flag.is_set():
                raise yt_dlp.utils.DownloadCancelled("cancelled")
            if d["status"] == "started":
                job.status = "processing"
                job.speed, job.eta = None, None
                pp = d.get("postprocessor") or ""
                job.stage = {"Merger": "Merging video + audio", "ExtractAudio": "Converting audio",
                             "FFmpegMetadata": "Writing tags", "Metadata": "Writing tags"}.get(pp, "Finishing up")

        opts = ydl_options(
            outtmpl=str(out_dir / "%(title).120B [%(id)s].%(ext)s"),
            progress_hooks=[hook], postprocessor_hooks=[pp_hook],
            concurrent_fragment_downloads=4, overwrites=True, continuedl=False, http_chunk_size=10485760,
            **extra,
        )
        try:
            with LFYDL(opts) as ydl:
                if media.info.get("_linkflix_custom"):  # resolved by our own code (e.g. TeraBox)
                    ydl.process_ie_result(copy.deepcopy(media.info), download=True)
                else:
                    ydl.download([media.source_url])
            files = [p for p in out_dir.iterdir() if p.is_file()
                     and not p.name.endswith((".part", ".ytdl", ".temp"))
                     and not re.search(r"\.f[0-9][\w-]*\.\w+$", p.name)]
            if not files:
                raise AppError("no_file", "Download finished but no file was produced.")
            final = max(files, key=lambda p: p.stat().st_size)
            job.filename, job.size = final.name, final.stat().st_size
            job.status, job.stage, job.progress = "done", "Ready", 100.0
        except yt_dlp.utils.DownloadCancelled:
            job.status, job.stage = "cancelled", "Cancelled"
            shutil.rmtree(out_dir, ignore_errors=True)
        except Exception as exc:  # noqa: BLE001
            if flag.is_set():
                job.status, job.stage = "cancelled", "Cancelled"
                shutil.rmtree(out_dir, ignore_errors=True)
            else:
                err = friendly(exc)
                job.status, job.stage = "error", "Failed"
                job.error = err.message + (f" — {err.hint}" if err.hint else "")
        finally:
            job.finished = time.time()
            job.speed, job.eta = None, None
            if job.status == "done":
                self._save()

    def shutdown(self) -> None:
        for f in self.cancel_flags.values():
            f.set()
        self.pool.shutdown(wait=False, cancel_futures=True)


manager = DownloadManager()
