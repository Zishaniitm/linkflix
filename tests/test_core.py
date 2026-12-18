"""Offline unit tests (no network). Run:  .venv\\Scripts\\python -m pytest -q"""
import pytest

from server import subs
from server.errors import AppError, friendly
from server.extractor import Media
from server.security import normalize_url, reject_drm_sites, verify_public_host


# ---------------------------------------------------------------- link verification
@pytest.mark.parametrize("text,expected", [
    ("https://youtu.be/abc", "https://youtu.be/abc"),
    ("  check this out https://www.youtube.com/watch?v=x1 !! ", "https://www.youtube.com/watch?v=x1"),
    ("youtube.com/watch?v=x1", "https://youtube.com/watch?v=x1"),
    ("HTTPS://Example.com/a", "https://Example.com/a"),
])
def test_normalize_url(text, expected):
    assert normalize_url(text) == expected


@pytest.mark.parametrize("bad", ["", "   ", "hello world", "ftp://x.com/file", "javascript:alert(1)"])
def test_normalize_url_rejects(bad):
    with pytest.raises(AppError):
        normalize_url(bad)


@pytest.mark.parametrize("url", ["http://localhost/x", "http://127.0.0.1:8000/", "http://10.0.0.5/a",
                                 "http://192.168.1.1/", "http://[::1]/", "http://router.local/"])
def test_private_hosts_blocked(url):
    with pytest.raises(AppError) as e:
        verify_public_host(url)
    assert e.value.code in ("blocked_host", "dns")


@pytest.mark.parametrize("url", ["https://www.netflix.com/watch/1", "https://www.hotstar.com/in/x",
                                 "https://www.amazon.com/gp/video/detail/B0"])
def test_drm_sites(url):
    with pytest.raises(AppError) as e:
        reject_drm_sites(url)
    assert e.value.code == "drm"


def test_drm_allows_normal_sites():
    reject_drm_sites("https://www.youtube.com/watch?v=1")
    reject_drm_sites("https://www.amazon.com/some-product")


# ---------------------------------------------------------------- error messages
@pytest.mark.parametrize("raw,code", [
    ("ERROR: [youtube] x: Private video. Sign in if you've been granted access", "private"),
    ("ERROR: [youtube] x: This video is unavailable", "not_found"),
    ("ERROR: [generic] Unsupported URL: https://example.com", "unsupported"),
    ("ERROR: This video is DRM protected", "drm"),
    ("ERROR: [Reddit] 1: Account authentication is required. Use --cookies", "login"),
    ("ERROR: The uploader has not made this video available in your country", "geo"),
    ("something totally weird", "extract_failed"),
])
def test_friendly_errors(raw, code):
    assert friendly(Exception(raw)).code == code


# ---------------------------------------------------------------- subtitles
def test_vtt_roundtrip_and_tags():
    vtt = "WEBVTT\n\n00:00:01.000 --> 00:00:02.500 align:start\n<c>Hello</c> &amp; welcome\n\n01:02.000 --> 01:03.000\nBye"
    cues = subs.parse_vtt_or_srt(vtt)
    assert cues == [(1.0, 2.5, "Hello & welcome"), (62.0, 63.0, "Bye")]
    srt = subs.to_srt(cues)
    assert "00:00:01,000 --> 00:00:02,500" in srt and srt.startswith("1\n")
    assert subs.parse_vtt_or_srt(srt) == cues


def test_youtube_rolling_captions_deduped():
    vtt = ("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nhello there\n\n"
           "00:00:02.000 --> 00:00:04.000\nhello there\ngeneral kenobi\n")
    cues = subs.parse_vtt_or_srt(vtt)
    assert [c[2] for c in cues] == ["hello there", "general kenobi"]


def test_json3():
    j = '{"events":[{"tStartMs":1000,"dDurationMs":2000,"segs":[{"utf8":"Hi "},{"utf8":"there"}]},{"tStartMs":2500,"segs":[{"utf8":"next"}]}]}'
    cues = subs.parse_json3(j)
    assert cues[0][2] == "Hi there" and cues[0][1] == 2.5  # overlap trimmed


# ---------------------------------------------------------------- playback planning
def _fmt(fid, **kw):
    base = {"format_id": fid, "url": f"https://cdn.example/{fid}", "protocol": "https", "ext": "mp4"}
    base.update(kw)
    return base


def _media(formats, **info):
    return Media(vid="abc", source_url="https://example.com/v", info={"formats": formats, "duration": 100, **info})


def test_plan_prefers_direct_muxed():
    m = _media([_fmt("18", height=360, vcodec="avc1", acodec="mp4a"),
                _fmt("137", height=1080, vcodec="avc1", acodec="none"),
                _fmt("140", vcodec="none", acodec="mp4a", abr=128, ext="m4a")])
    assert [q["key"] for q in m.quality_options()] == ["1080", "360"]
    assert m.plan("360")["mode"] == "direct"
    p = m.plan("1080")
    assert p == {"mode": "pipe", "v": "137", "a": "140", "seekable": True}
    assert m.default_quality() == "1080"


def test_plan_prefers_h264_and_https_over_hls():
    m = _media([_fmt("hls-1", height=720, vcodec="avc1", acodec="none", protocol="m3u8_native", tbr=9000),
                _fmt("vp9", height=720, vcodec="vp9", acodec="none", tbr=3000),
                _fmt("avc", height=720, vcodec="avc1.4d", acodec="none", tbr=2000),
                _fmt("a", vcodec="none", acodec="opus", abr=160, ext="webm")])
    assert m.plan("720")["v"] == "avc"


def test_plan_live_not_seekable_and_dash_fallback():
    live = _media([_fmt("hls", height=720, protocol="m3u8_native", vcodec="avc1", acodec="mp4a")], is_live=True)
    assert live.plan("720")["seekable"] is False
    dash = _media([_fmt("d1", height=480, protocol="http_dash_segments", vcodec="avc1", acodec="mp4a")])
    assert dash.plan("480")["mode"] == "ytdlp"


def test_generic_direct_link_and_audio_only():
    direct = _media([_fmt("mp4")])  # no codec info at all (plain .mp4 link)
    assert [q["key"] for q in direct.quality_options()] == ["best"]
    assert direct.plan("best")["mode"] == "direct"
    audio = _media([_fmt("mp3", vcodec="none", acodec="mp3", ext="mp3")])
    assert audio.to_json()["audio_only"] is True
    assert audio.plan("audio")["mode"] == "direct"


def test_unknown_quality():
    m = _media([_fmt("18", height=360, vcodec="avc1", acodec="mp4a")])
    with pytest.raises(AppError):
        m.plan("999")
