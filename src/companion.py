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
    """Draw a small, unofficial Haydon-inspired Womble in three moods."""
    canvas.delete("all")
    ink, dark_fur, fur = "#1c2941", "#82909b", "#e7e8e1"
    muzzle, cap, kit, gold = "#f2c975", "#329bd4", "#1266b5", "#ffdb37"

    # Shaggy collar and paws around a simple blue match shirt.
    canvas.create_oval(20, 65, 73, 72, fill="#12366b", outline="")
    canvas.create_polygon(33, 49, 49, 45, 63, 48, 70, 56, 65, 67,
                          24, 67, 21, 57, fill=kit, outline=ink, width=2)
    canvas.create_polygon(22, 55, 29, 56, 31, 64, 26, 70, 18, 66,
                          fill=fur, outline=dark_fur, width=1, smooth=True)
    canvas.create_polygon(63, 54, 70, 55, 73, 65, 67, 70, 61, 63,
                          fill=fur, outline=dark_fur, width=1, smooth=True)
    canvas.create_line(28, 62, 33, 63, fill=gold, width=2)
    canvas.create_line(62, 63, 66, 62, fill=gold, width=2)

    # Haydon reference cues: side-swept pale fur, a long floppy ear, and
    # a broad golden snout that tapers down, rather than a mouse muzzle.
    canvas.create_polygon(31, 24, 42, 16, 54, 15, 61, 11, 62, 17, 69, 14,
                          67, 21, 76, 22, 72, 28, 78, 34, 73, 36, 76, 44,
                          70, 44, 68, 49, 62, 48, 56, 56, 47, 57, 41, 52,
                          34, 55, 30, 49, 26, 42, fill=fur, outline=ink, width=2)
    canvas.create_polygon(29, 41, 39, 42, 50, 45, 61, 39, 58, 50, 52, 55,
                          42, 55, 33, 52, fill=dark_fur, outline="", smooth=True)
    canvas.create_polygon(61, 26, 70, 25, 76, 34, 77, 42, 72, 47, 66, 46,
                          62, 42, 61, 35, fill="#c4c7c2", outline=ink,
                          width=1, smooth=True)
    canvas.create_polygon(51, 21, 63, 26, 55, 37, 45, 47, 33, 53, 21, 53,
                          15, 47, 13, 42, 18, 37, 25, 31, 34, 25,
                          fill=muzzle, outline=ink, width=1, smooth=True)
    canvas.create_oval(10, 38, 20, 47, fill=ink, outline="")
    canvas.create_oval(12, 39, 15, 41, fill="#e4e7dc", outline="")
    canvas.create_polygon(27, 20, 39, 12, 55, 6, 64, 8, 68, 15, 61, 21,
                          50, 24, 36, 26, 19, 25, 21, 22, fill=cap,
                          outline=ink, width=2, smooth=True)
    canvas.create_line(23, 23, 39, 22, 54, 17, 62, 14, fill="#83c6ec",
                       width=1, smooth=True)

    if mood == "✦":
        canvas.create_line(37, 30, 41, 26, 46, 28, fill=ink, width=2, smooth=True)
        canvas.create_line(27, 45, 33, 48, 40, 43, fill=ink, width=2, smooth=True)
        canvas.create_line(79, 8, 79, 18, fill=gold, width=2)
        canvas.create_line(74, 13, 84, 13, fill=gold, width=2)
    else:
        canvas.create_oval(36, 25, 47, 33, fill="#fffdfa", outline=ink)
        canvas.create_oval(37, 26, 43, 32, fill=ink, outline="")
        if mood == "☂":
            canvas.create_line(38, 25, 46, 28, fill=ink, width=2)
            canvas.create_line(27, 47, 33, 43, 39, 46, fill=ink, width=2, smooth=True)
        else:
            canvas.create_line(28, 45, 35, 46, fill=ink, width=2)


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
