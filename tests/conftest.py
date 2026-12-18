import pytest

from server import stats


@pytest.fixture(autouse=True)
def _private_stats(tmp_path, monkeypatch):
    """Tests must never write into the real traffic stats."""
    monkeypatch.setattr(stats, "FILE", tmp_path / "stats.json")
    monkeypatch.setattr(stats, "_days", {})
