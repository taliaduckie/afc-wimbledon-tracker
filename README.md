# AFC Wimbledon Tracker

Track AFC Wimbledon's season — results, form, opponents, and upcoming
fixtures. No API key needed. GO WOMBLES.

## Setup

```bash
pip install -r requirements.txt
python -m src fetch
```

## Usage

### CLI

```bash
python -m src fetch                            # fetch current season results
python -m src fetch --season 2024 --league E3  # historical (League Two 2024/25)
python -m src table                            # season summary
python -m src table --last 10                  # last N matches
python -m src table --season 2024 --league E3  # view another season live
python -m src opponents                        # record by opponent
python -m src opponents --top 5                # hardest opponents
python -m src opponents --big-results          # biggest wins and losses
python -m src fixtures                         # upcoming fixtures
python -m src fixtures --next 3                # next N fixtures
python -m src standings                        # full league table
python -m src standings --top 6                # top N teams
python -m src players                          # latest partial roster snapshot
python -m src players --fetch                  # refresh roster; record unconfirmed feed changes
python -m src players --transfers              # unconfirmed roster feed log
```

The tracker rolls into a new season on July 1. The configured default division is League One; update that setting if the club changes division. The dashboard flags earlier-season caches. Fresh fetches show both the retrieval time and the most recent Wimbledon match included by Football-Data; a recent fetch does not mean the results feed is up to date.

The `table`, `standings`, and `opponents` commands read the cached season by
default; pass `--season`/`--league` to pull a different one live. `table` and
`standings` print a one-line takeaway (e.g. "Finished 19th in League One — 53
pts — safe"). Off-season, headers read "League One 2025/26 — Final".

### Dashboard

```bash
streamlit run app.py
```

### Tests

```bash
pytest tests/
```

## Data Sources

- **Match results**: [football-data.co.uk](https://www.football-data.co.uk/) — free CSV downloads, no key required
- **Upcoming fixtures**: [TheSportsDB](https://www.thesportsdb.com/) — free JSON API, no key required
- **Roster feed**: [TheSportsDB](https://www.thesportsdb.com/) free tier provides a partial roster (about 10 players). Players appearing or disappearing from the feed are not confirmed transfers, even when the roster size is unchanged. Empty or malformed responses leave the last good snapshot and log intact. Confirm actual moves with a dated club announcement.

## Project Structure
```
afc-wimbledon-tracker/
├── app.py                    # Streamlit dashboard
├── src/
│   ├── __main__.py           # unified CLI entrypoint
│   ├── fetch_results.py      # pull match results from CSV
│   ├── league_table.py       # season summary with rich tables
│   ├── opponent_stats.py     # per-opponent record and big results
│   ├── fixtures.py           # upcoming fixtures from TheSportsDB
│   ├── standings.py          # full league table with zones
│   ├── season.py             # season/league metadata + takeaway
│   └── squad.py              # partial roster snapshot and feed observations
├── data/
│   ├── results.json          # fetched match results
│   ├── standings.json        # full league table
│   ├── meta.json             # season/league + complete flag
│   ├── squad.json            # last usable partial roster snapshot
│   └── transfers.json        # unconfirmed feed observations (historical filename)
├── notebooks/
│   └── form_analysis.ipynb   # form, GD, and home/away charts
└── tests/
    ├── test_summarize.py
    └── test_opponent_stats.py
```

### Optional desktop companion

**Womble Watch** is a small corner window with a flat-capped, Haydon-inspired Womble whose
expression changes with the latest cached result. It starts in the upper-right, with an optional **Keep on top**
toggle. Close the window or press Escape to quit. Nothing installs or starts on
login.

From the project root, use a local Python with Tk support
(`python -m tkinter` should open its test window), then:

```sh
python -m src fetch
python -m src.companion
```

The widget rereads the local cache once a minute, or on **Reload cache**.
**Fetch results** explicitly runs the existing tracker command in the background
and needs the project dependencies (`python -m pip install -r requirements.txt`).
There's no automatic network polling. On failure it keeps the last displayed
result; **Reload cache** resumes reading files. It does not show live scores and
flags stale, older-season or unverifiable data. Even a successful fetch can lag.
