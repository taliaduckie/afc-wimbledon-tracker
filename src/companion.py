"""Opt-in Wimbledon corner widget. Reads the existing tracker cache only."""

import json
import subprocess
import sys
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


def fetch_outcome(previous, cache: Path, now: datetime, returncode: int):
    """Do not rewrite displayed freshness when the CLI fails."""
    if returncode != 0:
        return previous, "Fetch failed. Keeping the last displayed result."
    current = snapshot(cache, now)
    return current, "Fetch finished. See the cache status above."


def draw_buddy(canvas, mood: str) -> None:
    """Draw an original fan-art Womble; the result stays visible as text."""
    canvas.delete("all")
    ink, fur, tuft = "#202039", "#a77852", "#d9a479"
    cream, blue, gold = "#f6d5a7", "#17449b", "#ffdb37"

    # Warm fur, a pointed snout, and an AFC Wimbledon-coloured scarf.
    canvas.create_oval(19, 63, 63, 70, fill="#11346f", outline="")
    canvas.create_oval(25, 40, 57, 67, fill=fur, outline=ink, width=2)
    canvas.create_oval(25, 61, 39, 68, fill=tuft, outline=ink, width=1)
    canvas.create_oval(44, 61, 60, 68, fill=tuft, outline=ink, width=1)
    canvas.create_polygon(32, 48, 26, 55, 23, 63, 30, 65, 37, 53,
                          fill=blue, outline=ink, width=1)
    canvas.create_line(26, 59, 33, 61, fill=gold, width=2)
    canvas.create_oval(29, 44, 58, 55, fill=blue, outline=ink, width=1)
    canvas.create_line(34, 50, 54, 50, fill=gold, width=2, smooth=True)

    canvas.create_oval(14, 8, 35, 30, fill=fur, outline=ink, width=2)
    canvas.create_oval(19, 13, 29, 23, fill="#ca9389", outline="")
    canvas.create_polygon(18, 30, 23, 18, 31, 12, 35, 14, 43, 8, 43, 14,
                          51, 11, 50, 16, 58, 19, 60, 27, 57, 40, 50, 47,
                          37, 49, 26, 43, 22, 36, fill=tuft, outline=ink, width=2)
    canvas.create_polygon(43, 25, 54, 25, 67, 30, 74, 36, 69, 42, 57, 46,
                          43, 42, 38, 34, fill=cream, outline=ink, width=1)
    canvas.create_oval(68, 32, 79, 41, fill=ink, outline="")
    canvas.create_oval(70, 33, 74, 36, fill="#eae3dd", outline="")

    if mood == "✦":
        # Eyes squeezed into a grin; a little gold spark on wins.
        canvas.create_line(37, 28, 40, 24, 44, 28, fill=ink, width=2, smooth=True)
        canvas.create_line(47, 38, 53, 44, 61, 39, fill=ink, width=2, smooth=True)
        canvas.create_line(64, 8, 64, 18, fill=gold, width=2)
        canvas.create_line(59, 13, 69, 13, fill=gold, width=2)
    elif mood == "☂":
        canvas.create_line(35, 24, 43, 29, fill=ink, width=2)
        canvas.create_oval(38, 28, 42, 32, fill=ink, outline="")
        canvas.create_line(47, 42, 53, 38, 59, 41, fill=ink, width=2, smooth=True)
    else:
        canvas.create_oval(37, 25, 42, 31, fill=ink, outline="")
        canvas.create_line(48, 40, 56, 40, fill=ink, width=2)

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
    icon = tk.Canvas(body, width=88, height=74, bg="#003da5", highlightthickness=0)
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

    current = snapshot(DATA_DIR, datetime.now(timezone.utc))
    process = None
    refresh_blocked = False
    status = tk.Label(body, fg="white", bg="#003da5", wraplength=250)

    def render() -> None:
        mood, result, freshness = current
        draw_buddy(icon, mood)
        score.configure(text=result)
        detail.configure(text=freshness)

    def refresh() -> None:
        nonlocal current
        current = snapshot(DATA_DIR, datetime.now(timezone.utc))
        render()

    def reload_cache() -> None:
        nonlocal refresh_blocked
        refresh_blocked = False
        status.configure(text="")
        refresh()

    def poll() -> None:
        if process is None and not refresh_blocked:
            refresh()
        root.after(60_000, poll)

    def check_fetch() -> None:
        nonlocal process, current, refresh_blocked
        code = process.poll()
        if code is None:
            root.after(150, check_fetch)
            return
        process = None
        refresh_blocked = code != 0
        current, message = fetch_outcome(current, DATA_DIR, datetime.now(timezone.utc), code)
        status.configure(text=message)
        reload_button.configure(state="normal")
        fetch_button.configure(state="normal")
        render()

    def fetch() -> None:
        nonlocal process
        try:
            process = subprocess.Popen(
                [sys.executable, "-m", "src", "fetch"], cwd=DATA_DIR.parent,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            )
        except OSError:
            status.configure(text="Could not start fetch. Run python -m src fetch for details.")
            return
        status.configure(text="Fetching results…")
        reload_button.configure(state="disabled")
        fetch_button.configure(state="disabled")
        check_fetch()

    reload_button = tk.Button(body, text="Reload cache", command=reload_cache)
    reload_button.pack()
    fetch_button = tk.Button(body, text="Fetch results", command=fetch)
    fetch_button.pack()
    status.pack()
    root.bind("<Escape>", lambda _event: root.destroy())
    poll()
    root.update_idletasks()
    x = max(0, root.winfo_screenwidth() - root.winfo_reqwidth() - 36)
    root.geometry(f"+{x}+54")
    root.mainloop()


if __name__ == "__main__":
    main()
