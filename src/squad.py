"""
squad.py
Track the AFC Wimbledon squad and detect transfer-window moves

TheSportsDB free tier provides a partial snapshot. Reject unusable
responses before comparing them with the last good snapshot.
"""

import argparse
import json
from datetime import datetime
from pathlib import Path

import requests

if __package__:
    from .season import REQUEST_TIMEOUT
else:  # Keep direct script entry points working.
    from season import REQUEST_TIMEOUT
from rich.console import Console
from rich.table import Table

TEAM = "AFC Wimbledon"
TEAM_ID = 134241
BASE_URL = "https://www.thesportsdb.com/api/v1/json/3"

DATA_DIR = Path(__file__).parent.parent / "data"
SQUAD_PATH = DATA_DIR / "squad.json"
TRANSFERS_PATH = DATA_DIR / "transfers.json"


def parse_player(raw: dict) -> dict:
    """Pull the fields we care about from a TheSportsDB player record"""
    return {
        "id": raw.get("idPlayer", ""),
        "name": raw.get("strPlayer", ""),
        "position": raw.get("strPosition") or "",
        "nationality": raw.get("strNationality") or "",
        "number": raw.get("strNumber") or "",
    }


class SquadFeedError(Exception):
    """A roster refresh could not establish a usable snapshot."""


def fetch_squad() -> list[dict]:
    """Fetch a nonempty partial roster with unique player IDs."""
    url = f"{BASE_URL}/lookup_all_players.php?id={TEAM_ID}"
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        payload = response.json()
    except (requests.RequestException, ValueError) as exc:
        raise SquadFeedError("Could not fetch a valid roster from TheSportsDB.") from exc

    records = payload.get("player") if isinstance(payload, dict) else None
    if not isinstance(records, list) or not records:
        raise SquadFeedError("TheSportsDB returned no usable roster.")

    players = []
    ids = set()
    for record in records:
        if not isinstance(record, dict):
            raise SquadFeedError("TheSportsDB returned a malformed player record.")
        player = parse_player(record)
        player_id, name = player["id"], player["name"]
        if not isinstance(player_id, str) or not player_id.strip():
            raise SquadFeedError("TheSportsDB returned a player without an ID.")
        if not isinstance(name, str) or not name.strip():
            raise SquadFeedError("TheSportsDB returned a player without a name.")
        player["id"], player["name"] = player_id.strip(), name.strip()
        if player["id"] in ids:
            raise SquadFeedError("TheSportsDB returned duplicate player IDs.")
        ids.add(player["id"])
        players.append(player)
    return players

def diff_squads(old: list[dict], new: list[dict]) -> tuple[list[dict], list[dict]]:
    """Compare IDs for additions to and removals from the provider feed."""
    old_ids = {p["id"] for p in old}
    new_ids = {p["id"] for p in new}
    arrivals = [p for p in new if p["id"] not in old_ids]
    departures = [p for p in old if p["id"] not in new_ids]
    return arrivals, departures


def build_moves(arrivals: list[dict], departures: list[dict], date: str) -> list[dict]:
    """Record dated feed observations in the historical log format."""
    moves = []
    for p in arrivals:
        moves.append({"date": date, "type": "in", "name": p["name"], "position": p["position"]})
    for p in departures:
        moves.append({"date": date, "type": "out", "name": p["name"], "position": p["position"]})
    return moves


def load_squad() -> list[dict]:
    if not SQUAD_PATH.exists():
        return []
    with open(SQUAD_PATH) as f:
        return json.load(f)


def load_transfers() -> list[dict]:
    if not TRANSFERS_PATH.exists():
        return []
    with open(TRANSFERS_PATH) as f:
        return json.load(f)


def _save(path: Path, data) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def fetch_and_record(date: str | None = None) -> tuple[list[dict], list[dict]]:
    """Fetch latest squad, diff vs snapshot, append moves -> (squad, new_moves)

    A missing or legacy empty snapshot is not a comparison baseline.
    An unusable fetch raises SquadFeedError before either file is changed.
    """
    date = date or datetime.now().strftime("%Y-%m-%d")
    new = fetch_squad()
    old = load_squad()
    moves = []
    if old:
        arrivals, departures = diff_squads(old, new)
        moves = build_moves(arrivals, departures, date)
        if moves:
            log = load_transfers()
            log.extend(moves)
            _save(TRANSFERS_PATH, log)
    _save(SQUAD_PATH, new)
    return new, moves


def display_squad(players: list[dict]):
    console = Console()
    if not players:
        console.print("[dim]No squad data.[/dim]")
        return

    table = Table(title=f"{TEAM} roster snapshot ({len(players)} reported)", title_style="bold cyan")
    table.add_column("No", justify="right")
    table.add_column("Player")
    table.add_column("Position")
    table.add_column("Nationality")

    def _num(p):
        try:
            return int(p["number"])
        except (ValueError, TypeError):
            return 999

    for p in sorted(players, key=lambda p: (_num(p), p["name"])):
        table.add_row(p["number"] or "—", p["name"], p["position"], p["nationality"])
    console.print(table)
    console.print("TheSportsDB free-tier roster may be partial.", style="dim")


def display_transfers(moves: list[dict], title: str = "Unconfirmed roster feed changes"):
    console = Console()
    if not moves:
        console.print("[dim]No roster feed changes recorded.[/dim]")
        return

    table = Table(title=title, title_style="bold cyan")
    table.add_column("Date")
    table.add_column("Provider observation")
    table.add_column("Player")
    table.add_column("Position")

    for m in moves:
        if m["type"] == "in":
            badge = "[green]Appeared in feed[/green]"
        else:
            badge = "[red]No longer listed[/red]"
        table.add_row(m["date"], badge, m["name"], m["position"])
    console.print(table)
    console.print("Feed changes are not confirmed transfers.", style="dim")


def refresh_and_display() -> int:
    """Report a refresh failure without presenting stale data as freshly fetched."""
    try:
        players, moves = fetch_and_record()
    except SquadFeedError as exc:
        Console(stderr=True).print(f"{exc} Saved roster and log were not changed.")
        return 1
    display_squad(players)
    display_transfers(moves, title="Unconfirmed changes in this roster refresh")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fetch", action="store_true", help="Fetch roster and record any unconfirmed feed changes")
    parser.add_argument("--transfers", action="store_true", help="Show the unconfirmed roster feed log")
    args = parser.parse_args()

    if args.transfers:
        display_transfers(load_transfers())
    elif args.fetch:
        raise SystemExit(refresh_and_display())
    else:
        display_squad(load_squad())
