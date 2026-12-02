"""Tests for squad parsing, diffing, and transfer recording."""

import sys
from pathlib import Path
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import squad


def _p(pid, name, pos="Forward", num="9"):
    return {"id": pid, "name": name, "position": pos, "nationality": "England", "number": num}


# --- parse_player ---

def test_parse_player_maps_fields():
    raw = {"idPlayer": "1", "strPlayer": "Joe", "strPosition": "Forward",
           "strNationality": "Wales", "strNumber": "7"}
    p = squad.parse_player(raw)
    assert p == {"id": "1", "name": "Joe", "position": "Forward", "nationality": "Wales", "number": "7"}


def test_parse_player_handles_missing():
    p = squad.parse_player({"idPlayer": "2", "strPlayer": "Sam"})
    assert p["position"] == "" and p["nationality"] == "" and p["number"] == ""


# --- diff_squads ---

def test_diff_detects_arrival_and_departure():
    old = [_p("1", "Stayer"), _p("2", "Leaver")]
    new = [_p("1", "Stayer"), _p("3", "Joiner")]
    arrivals, departures = squad.diff_squads(old, new)
    assert [p["id"] for p in arrivals] == ["3"]
    assert [p["id"] for p in departures] == ["2"]


def test_diff_no_change():
    roster = [_p("1", "A"), _p("2", "B")]
    arrivals, departures = squad.diff_squads(roster, list(roster))
    assert arrivals == [] and departures == []


# --- build_moves ---

def test_build_moves_tags_in_and_out():
    arrivals = [_p("3", "Joiner", "Defender")]
    departures = [_p("2", "Leaver", "Midfielder")]
    moves = squad.build_moves(arrivals, departures, "2026-01-10")
    assert {"date": "2026-01-10", "type": "in", "name": "Joiner", "position": "Defender"} in moves
    assert {"date": "2026-01-10", "type": "out", "name": "Leaver", "position": "Midfielder"} in moves


# --- fetch_and_record (baseline + subsequent diffs) ---

def test_first_fetch_is_baseline_no_moves(tmp_path, monkeypatch):
    monkeypatch.setattr(squad, "DATA_DIR", tmp_path)
    monkeypatch.setattr(squad, "SQUAD_PATH", tmp_path / "squad.json")
    monkeypatch.setattr(squad, "TRANSFERS_PATH", tmp_path / "transfers.json")
    monkeypatch.setattr(squad, "fetch_squad", lambda: [_p("1", "A"), _p("2", "B")])

    roster, moves = squad.fetch_and_record(date="2026-01-01")
    assert len(roster) == 2
    assert moves == []  # first snapshot records nothing
    assert not (tmp_path / "transfers.json").exists()


def test_subsequent_fetch_records_moves(tmp_path, monkeypatch):
    monkeypatch.setattr(squad, "DATA_DIR", tmp_path)
    monkeypatch.setattr(squad, "SQUAD_PATH", tmp_path / "squad.json")
    monkeypatch.setattr(squad, "TRANSFERS_PATH", tmp_path / "transfers.json")

    monkeypatch.setattr(squad, "fetch_squad", lambda: [_p("1", "A"), _p("2", "B")])
    squad.fetch_and_record(date="2026-01-01")  # baseline

    # B leaves, C arrives
    monkeypatch.setattr(squad, "fetch_squad", lambda: [_p("1", "A"), _p("3", "C")])
    _, moves = squad.fetch_and_record(date="2026-01-15")

    kinds = {(m["type"], m["name"]) for m in moves}
    assert ("in", "C") in kinds
    assert ("out", "B") in kinds
    assert squad.load_transfers()  # persisted to the log


def _record(pid, name="Player"):
    return {"idPlayer": pid, "strPlayer": name}


@pytest.mark.parametrize("bad_payload", [
    None, [], {}, {"player": None}, {"player": []}, {"player": "not a list"},
    {"player": [_record("1"), None]},
    {"player": [_record("1"), _record("")]},
    {"player": [_record("1"), _record(" 1 ")]},
    {"player": [_record("1"), _record("2", " ")]},
])
def test_bad_feed_and_recovery_preserve_the_last_good_snapshot(tmp_path, monkeypatch, bad_payload):
    monkeypatch.setattr(squad, "DATA_DIR", tmp_path)
    monkeypatch.setattr(squad, "SQUAD_PATH", tmp_path / "squad.json")
    monkeypatch.setattr(squad, "TRANSFERS_PATH", tmp_path / "transfers.json")
    valid = {"player": [_record("1"), _record("2")]}
    response = Mock()
    response.json.side_effect = [valid, bad_payload, valid]
    monkeypatch.setattr(squad.requests, "get", lambda *args, **kwargs: response)
    squad.fetch_and_record()
    original = squad.SQUAD_PATH.read_bytes()
    squad.TRANSFERS_PATH.write_text("[]\n")
    log = squad.TRANSFERS_PATH.read_bytes()

    with pytest.raises(squad.SquadFeedError):
        squad.fetch_and_record()
    assert squad.SQUAD_PATH.read_bytes() == original
    assert squad.TRANSFERS_PATH.read_bytes() == log
    _, moves = squad.fetch_and_record()
    assert moves == []
    assert squad.TRANSFERS_PATH.read_bytes() == log


def test_legacy_empty_snapshot_is_a_baseline_not_an_arrival(tmp_path, monkeypatch):
    monkeypatch.setattr(squad, "SQUAD_PATH", tmp_path / "squad.json")
    monkeypatch.setattr(squad, "DATA_DIR", tmp_path)
    monkeypatch.setattr(squad, "TRANSFERS_PATH", tmp_path / "transfers.json")
    squad.SQUAD_PATH.write_text("[]")
    monkeypatch.setattr(squad, "fetch_squad", lambda: [_p("1", "Player")])
    _, moves = squad.fetch_and_record()
    assert moves == []
    assert not squad.TRANSFERS_PATH.exists()


def test_timeout_is_reported_without_announcing_a_refresh(monkeypatch, capsys):
    def fail(*args, **kwargs):
        raise squad.requests.Timeout
    monkeypatch.setattr(squad.requests, "get", fail)

    assert squad.refresh_and_display() == 1
    output = capsys.readouterr()
    assert not output.out
    assert "Saved roster and log were not changed." in " ".join(output.err.split())


def test_same_size_feed_swap_is_unconfirmed_in_cli(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(squad, "DATA_DIR", tmp_path)
    monkeypatch.setattr(squad, "SQUAD_PATH", tmp_path / "squad.json")
    monkeypatch.setattr(squad, "TRANSFERS_PATH", tmp_path / "transfers.json")
    monkeypatch.setattr(squad, "fetch_squad", Mock(side_effect=[
        [_p("1", "A"), _p("2", "B")],
        [_p("1", "A"), _p("3", "C")],
    ]))
    squad.fetch_and_record(date="2026-01-01")
    assert squad.refresh_and_display() == 0
    output = capsys.readouterr().out
    assert "Unconfirmed changes in this roster refresh" in output
    assert "Appeared in feed" in output
    assert "No longer listed" in output
    assert "Feed changes are not confirmed transfers." in output
    squad.display_transfers(squad.load_transfers())
    assert "Unconfirmed roster feed changes" in capsys.readouterr().out
