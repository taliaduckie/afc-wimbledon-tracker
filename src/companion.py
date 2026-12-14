"""Opt-in Wimbledon corner widget. Reads the existing tracker cache only."""

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from .season import current_season_start

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
TEAM = "AFC Wimbledon"


def snapshot(cache: Path, now: datetime) -> tuple[str, str, str]:
    """Return a mood, latest known result, and honest freshness description."""
    try:
        results = json.loads((cache / "results.json").read_text())
        if not isinstance(results, list):
            raise ValueError("invalid results")
        matches = [
            row for row in results if isinstance(row, dict)
            and TEAM in (row.get("home"), row.get("away"))
            and row.get("result") in ("W", "D", "L")
            and isinstance(row.get("home_score"), int)
            and isinstance(row.get("away_score"), int)
            and isinstance(row.get("date"), str)
        ]
        latest = max(matches, key=lambda row: date.fromisoformat(row["date"]))
        match_date = date.fromisoformat(latest["date"])
    except (OSError, ValueError, TypeError):
        return "⚽", "No cached result yet", "Run python -m src fetch to load the results."

    home = latest["home"] == TEAM
    opponent = latest.get("away" if home else "home") or "Opponent"
    gf, ga = latest["home_score"], latest["away_score"]
    if not home:
        gf, ga = ga, gf
    score = f"{latest['result']} {gf}–{ga} vs {opponent}"
    mood = {"W": "✦", "D": "⚽", "L": "☂"}[latest["result"]]
    as_of = f"Results through {match_date:%b %d, %Y}"
    try:
        meta = json.loads((cache / "meta.json").read_text())
        fetched = datetime.fromisoformat(meta["results_fetched_at_utc"])
        if fetched.tzinfo is None or meta.get("latest_wimbledon_result_date") != latest["date"]:
            raise ValueError("cache and metadata do not match")
        age = now - fetched
        season = current_season_start(now.date())
        if age < timedelta(0):
            raise ValueError("fetch timestamp is in the future")
        if meta.get("season") != season:
            freshness = "Prior-season snapshot"
        elif age > timedelta(hours=24):
            freshness = "Stale cache (not fetched in 24h)"
        elif now.date() - match_date > timedelta(days=10):
            freshness = "Recently fetched; latest result over 10 days old"
        else:
            freshness = "Recently fetched; provider can lag"
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        freshness = "Cache freshness unknown"
    return mood, score, f"{as_of}\n{freshness}"


def main() -> None:
    try:
        import tkinter as tk
        root = tk.Tk()
    except (ImportError, RuntimeError) as exc:
        raise SystemExit(f"Tk is unavailable: {exc}") from exc
    except Exception as exc:
        raise SystemExit(f"Could not open a desktop window: {exc}") from exc

    root.title("Womble Watch")
    root.configure(bg="#003da5")
    root.resizable(False, False)
    root.wm_attributes("-topmost", True)
    body = tk.Frame(root, bg="#003da5", padx=12, pady=8)
    body.pack()
    icon = tk.Label(body, fg="#ffdc37", bg="#003da5", font=("TkDefaultFont", 20))
    icon.pack()
    title = tk.Label(body, text="WOMBLE WATCH", fg="#ffdc37", bg="#003da5")
    title.pack()
    score = tk.Label(body, fg="white", bg="#003da5", wraplength=250)
    score.pack(pady=(5, 2))
    detail = tk.Label(body, fg="white", bg="#003da5", wraplength=250)
    detail.pack()

    topmost = tk.BooleanVar(value=True)
    tk.Checkbutton(body, text="Keep on top", variable=topmost,
                   command=lambda: root.wm_attributes("-topmost", topmost.get())).pack(pady=(6, 0))

    def refresh() -> None:
        mood, result, freshness = snapshot(DATA_DIR, datetime.now(timezone.utc))
        icon.configure(text=mood)
        score.configure(text=result)
        detail.configure(text=freshness)

    def poll() -> None:
        refresh()
        root.after(60_000, poll)

    tk.Button(body, text="Reload cache", command=refresh).pack()
    root.bind("<Escape>", lambda _event: root.destroy())
    poll()
    root.update_idletasks()
    x = max(0, root.winfo_screenwidth() - root.winfo_reqwidth() - 36)
    root.geometry(f"+{x}+54")
    root.mainloop()


if __name__ == "__main__":
    main()
