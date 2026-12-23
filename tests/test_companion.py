import json
from datetime import datetime, timezone

from src.companion import draw_buddy, fetch_outcome, snapshot

NOW = datetime(2026, 12, 14, 12, tzinfo=timezone.utc)


def test_missing_cache(tmp_path):
    assert snapshot(tmp_path, NOW)[1] == "No cached result yet"


def test_latest_away_result_and_stale_metadata(tmp_path):
    (tmp_path / "results.json").write_text(json.dumps([
        {"date": "2026-12-12", "result": "W", "away": "AFC Wimbledon",
         "home": "Visitors", "away_score": 2, "home_score": 1},
        {"date": "2026-12-08", "result": "L", "home": "AFC Wimbledon",
         "away": "Others", "away_score": 2, "home_score": 1},
    ]))
    meta_file = tmp_path / "meta.json"
    meta = {"season": 2026, "latest_wimbledon_result_date": "2026-12-12",
            "results_fetched_at_utc": "2026-12-14T02:30:00+00:00"}
    meta_file.write_text(json.dumps(meta))
    assert snapshot(tmp_path, NOW) == (
        "✦", "W 2–1 vs Visitors",
        "Results through Dec 12, 2026\nRecently fetched; provider can lag",
    )
    meta["results_fetched_at_utc"] = "2026-12-12T18:00:00+00:00"
    meta_file.write_text(json.dumps(meta))
    assert "Stale cache" in snapshot(tmp_path, NOW)[2]
    meta["latest_wimbledon_result_date"] = "2026-12-08"
    meta_file.write_text(json.dumps(meta))
    assert "freshness unknown" in snapshot(tmp_path, NOW)[2]


def test_failed_fetch_still_ages_last_good_cache(tmp_path):
    (tmp_path / "results.json").write_text(json.dumps([
        {"date": "2026-12-13", "result": "D", "home": "AFC Wimbledon",
         "away": "Visitors", "home_score": 1, "away_score": 1},
    ]))
    (tmp_path / "meta.json").write_text(json.dumps({
        "season": 2026,
        "latest_wimbledon_result_date": "2026-12-13",
        "results_fetched_at_utc": "2026-12-13T11:59:00+00:00",
    }))
    before = snapshot(tmp_path, NOW.replace(minute=0, hour=11))
    assert "Recently fetched" in before[2]

    contents, message = fetch_outcome(tmp_path, NOW, returncode=1)
    assert contents[:2] == before[:2]
    assert "Stale cache" in contents[2]
    assert "Fetch failed" in message


def test_failed_fetch_without_cache_does_not_claim_a_result(tmp_path):
    contents, message = fetch_outcome(tmp_path, NOW, returncode=1)
    assert contents[1] == "No cached result yet"
    assert "Fetch failed" in message


def test_three_womble_expressions_fit_the_canvas():
    class CanvasRecorder:
        def __init__(self):
            self.calls = []

        def delete(self, tag):
            assert tag == "all"

        def __getattr__(self, method):
            assert method in {"create_line", "create_oval", "create_polygon"}

            def draw(*coords, **style):
                assert all(0 <= x <= 88 for x in coords[::2])
                assert all(0 <= y <= 74 for y in coords[1::2])
                self.calls.append((method, coords, tuple(sorted(style.items()))))

            return draw

    poses = set()
    for mood in ("✦", "⚽", "☂"):
        canvas = CanvasRecorder()
        draw_buddy(canvas, mood)
        assert len(canvas.calls) >= 13
        poses.add(tuple(canvas.calls))
    assert len(poses) == 3
