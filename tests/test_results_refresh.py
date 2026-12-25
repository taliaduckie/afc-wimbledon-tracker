"""Exercise both results-refresh entry points without fetching real scores."""

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from src import __main__ as cli
from src import fetch_results, season


HEADER = "Date,HomeTeam,AwayTeam,FTHG,FTAG,FTR\n"
WIMBLEDON_WIN = "19/12/2026,AFC Wimbledon,Oxford,2,0,H\n"
OTHER_WIN = "19/12/2026,Luton,Bradford,1,0,H\n"
BROKEN_OTHER_ROW = "19/12/2026,Luton,Bradford,,0,H\n"


@pytest.fixture(params=[
    (cli.main, ["-m src", "fetch"]),
    (fetch_results.main, ["src/fetch_results.py"]),
])
def refresh(request, monkeypatch, tmp_path):
    entrypoint, argv = request.param
    monkeypatch.setattr(sys, "argv", argv + ["--season", "2026", "--league", "E2"])
    monkeypatch.setattr(fetch_results, "DATA_DIR", tmp_path)
    paths = {name: tmp_path / f"{name}.json" for name in ("results", "standings", "meta")}
    monkeypatch.setattr(fetch_results, "DATA_PATH", paths["results"])
    monkeypatch.setattr(fetch_results, "STANDINGS_PATH", paths["standings"])
    monkeypatch.setattr(season, "META_PATH", paths["meta"])

    def run(payload):
        def get(url, *, timeout):
            assert url.endswith("/2627/E2.csv")
            assert timeout > 0
            return SimpleNamespace(text=payload, raise_for_status=lambda: None)

        monkeypatch.setattr(fetch_results.requests, "get", get)
        entrypoint()

    return run, paths


@pytest.mark.parametrize("payload", [
    HEADER,
    HEADER + OTHER_WIN,
    HEADER + WIMBLEDON_WIN + BROKEN_OTHER_ROW,
])
def test_unusable_response_does_not_replace_any_cache_file(refresh, payload):
    run, paths = refresh
    before = {name: f'["previous {name}"]'.encode() for name in paths}
    for name, path in paths.items():
        path.write_bytes(before[name])

    with pytest.raises(SystemExit, match="Results fetch failed; cache unchanged"):
        run(payload)

    assert {name: path.read_bytes() for name, path in paths.items()} == before


def test_valid_response_writes_coherent_snapshot(refresh):
    run, paths = refresh
    run(HEADER + WIMBLEDON_WIN + OTHER_WIN)
    data = {name: json.loads(path.read_text()) for name, path in paths.items()}

    assert [row["result"] for row in data["results"]] == ["W"]
    assert len(data["standings"]) == 4
    assert data["meta"]["latest_wimbledon_result_date"] == data["results"][0]["date"]
    assert data["meta"]["results_fetched_at_utc"].endswith("+00:00")


@pytest.mark.parametrize("old_results_exists", [False, True])
def test_failed_publish_restores_previous_snapshot(refresh, monkeypatch, old_results_exists):
    run, paths = refresh
    before = {"standings": b"old standings", "meta": b"old meta"}
    if old_results_exists:
        before["results"] = b"old results"
    for name, old in before.items():
        paths[name].write_bytes(old)

    replace = Path.replace

    def fail_standings(source, target):
        if target == paths["standings"] and source.suffix == ".new":
            raise OSError("simulated standings installation failure")
        return replace(source, target)

    monkeypatch.setattr(Path, "replace", fail_standings)
    with pytest.raises(SystemExit, match="Could not save results cache"):
        run(HEADER + WIMBLEDON_WIN + OTHER_WIN)

    assert {name: path.read_bytes() for name, path in paths.items() if path.exists()} == before
    assert not list(paths["meta"].parent.glob(".refresh-*"))


def test_live_standings_can_still_read_a_division_without_wimbledon(monkeypatch):
    monkeypatch.setattr(fetch_results, "fetch_season_csv", lambda *_: [
        {"Date": "19/12/2026", "HomeTeam": "Luton", "AwayTeam": "Bradford",
         "FTHG": "1", "FTAG": "0", "FTR": "H"},
    ])
    matches, standings, _ = cli._live_dataset(2026, "E1")

    assert matches == []
    assert [row["team"] for row in standings] == ["Luton", "Bradford"]
