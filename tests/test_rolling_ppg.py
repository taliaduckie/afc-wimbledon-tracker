"""Exercise the dashboard and notebook calculations with synthetic match points."""

import ast
import json
from pathlib import Path

import matplotlib
import pandas as pd
import pytest

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]


def test_dashboard_and_notebook_use_actual_points_per_game(monkeypatch):
    dates = pd.date_range("2026-08-01", periods=6)
    points = [3, 3, 1, 0, 3, 0]
    expected = [3, 3, 7 / 3, 7 / 4, 2, 7 / 5]

    # Run the dashboard's real assignment independently of Streamlit and the feed.
    dashboard = ast.parse((ROOT / "app.py").read_text())
    assignment = next(
        statement
        for statement in dashboard.body
        if isinstance(statement, ast.Assign)
        and ast.unparse(statement.targets[0]) == "df['rolling_ppg']"
    )
    df = pd.DataFrame({"date": dates, "points": points})
    exec(compile(ast.Module(body=[assignment], type_ignores=[]), "app.py", "exec"), {"df": df})
    assert df["rolling_ppg"].tolist() == pytest.approx(expected)

    notebook = json.loads((ROOT / "notebooks/form_analysis.ipynb").read_text())
    rolling_cell = next(
        cell["source"] for cell in notebook["cells"]
        if cell["cell_type"] == "code" and "rolling_pts" in cell["source"]
    )
    monkeypatch.setattr(plt, "show", lambda: None)
    try:
        exec(compile(rolling_cell, "form_analysis.ipynb", "exec"), {"df": df, "plt": plt})
        assert df["rolling_pts"].tolist() == pytest.approx(expected)
        assert plt.gca().get_ylim() == (0, 3)
    finally:
        plt.close("all")
