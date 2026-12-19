"""Study Mode: the AI's quiz JSON is validated, the best caption track is picked, and the endpoint fails clearly."""
import json

import pytest
from fastapi.testclient import TestClient

from server import study
from server.errors import AppError
from server.main import app

client = TestClient(app)


def test_parse_quiz_keeps_only_valid_questions():
    raw = json.dumps({"questions": [
        {"q": "2 + 2?", "options": ["3", "4", "5", "6"], "answer": 1, "explain": "Basic sum.", "t": "1:05"},
        {"q": "Bad index", "options": ["a", "b"], "answer": 5},             # answer out of range
        {"q": "Duplicate options", "options": ["a", "a", "b", "c"], "answer": 0},
        {"q": "Answer as letter", "options": ["x", "y", "z", "w"], "answer": "C", "t": "99:00"},  # past the end
        "not a question",
    ]})
    qs = study.parse_quiz("```json\n" + raw + "\n```", duration=600)
    assert [q["q"] for q in qs] == ["2 + 2?", "Answer as letter"]
    assert qs[0]["t"] == "1:05" and qs[1]["answer"] == 2 and qs[1]["t"] is None


def test_parse_quiz_rescales_times_and_rejects_garbage():
    qs = study.parse_quiz('{"questions":[{"q":"Q","options":["a","b","c","d"],"answer":0,"t":"2:00"}]}', 600, scale=0.5)
    assert qs[0]["t"] == "1:00"
    with pytest.raises(AppError):
        study.parse_quiz("Sorry, I can't help with that.")


class FakeMedia:
    def __init__(self, tracks, language="en"):
        self._t, self.info = tracks, {"language": language}

    def subtitle_tracks(self):
        return self._t


def test_pick_track_prefers_human_captions_then_original_language():
    auto = {"lang": "en-orig", "auto": True, "name": "English (auto)"}
    hi_auto = {"lang": "hi", "auto": True, "name": "Hindi (auto)"}
    human = {"lang": "en", "auto": False, "name": "English"}
    assert study.pick_track(FakeMedia([auto, hi_auto, human])) == ("en", False)
    assert study.pick_track(FakeMedia([hi_auto, auto])) == ("en-orig", True)
    assert study.pick_track(FakeMedia([hi_auto, {"lang": "hi-orig", "auto": True}], "hi")) == ("hi-orig", True)
    assert study.pick_track(FakeMedia([])) is None


def test_study_endpoint_validates_input(monkeypatch):
    assert client.post("/api/study/ai", json={"kind": "essay"}).json()["error"]["code"] == "bad_request"
    monkeypatch.setattr("server.ai.summary_available", lambda: True)
    r = client.post("/api/study/ai", json={"kind": "notes", "vid": "nosuchvid000"})
    assert r.status_code == 404 and r.json()["error"]["code"] == "unknown_media"  # the page reopens the link and retries


def test_study_notes_from_youtube_video(monkeypatch):
    monkeypatch.setattr("server.ytgemini.available", lambda: True)
    seen = {}

    def fake(vid, prompt, max_tokens, json_mode=False):
        seen["vid"], seen["json"] = vid, json_mode
        return "## Key points\n- [10:00] Idea"
    monkeypatch.setattr("server.ytgemini.ask_video", fake)
    r = client.post("/api/study/ai", json={"kind": "notes", "yt": "dQw4w9WgXcQ", "duration": 300, "title": "T"})
    assert r.status_code == 200 and seen == {"vid": "dQw4w9WgXcQ", "json": False}
    assert r.json()["source"] == "video" and "[" in r.json()["notes"]
