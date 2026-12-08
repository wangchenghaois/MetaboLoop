"""Generate a clearly synthetic dataset and an offline example report."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from .analysis import analyze_meals
from .ingest import load_cgm_csv, load_events_csv
from .report import write_report


def run_demo(out_dir: str | Path) -> Path:
    rng = np.random.default_rng(19)
    start = datetime(2026, 1, 15, 6, 0, tzinfo=timezone.utc)
    times = [start + timedelta(minutes=5 * i) for i in range(24 * 12)]
    minutes = np.arange(len(times)) * 5
    baseline = 92 + 4 * np.sin(2 * np.pi * minutes / (24 * 60))
    glucose = baseline + rng.normal(0, 2.5, len(times))
    meal_times = [start + timedelta(hours=2), start + timedelta(hours=7), start + timedelta(hours=12)]
    for index, event_time in enumerate(meal_times):
        elapsed = np.array([(stamp - event_time).total_seconds() / 60 for stamp in times])
        bump = (22 + 5 * index) * np.exp(-((elapsed - 45) / 55) ** 2)
        glucose += bump
    with tempfile.TemporaryDirectory() as temp_dir:
        temp = Path(temp_dir)
        pd.DataFrame({"timestamp": [stamp.isoformat() for stamp in times], "glucose": glucose}).to_csv(temp / "cgm.csv", index=False)
        pd.DataFrame({"timestamp": [stamp.isoformat() for stamp in meal_times], "type": ["meal"] * 3,
                      "label": ["Synthetic breakfast", "Synthetic lunch", "Synthetic dinner"]}).to_csv(temp / "events.csv", index=False)
        cgm = load_cgm_csv(temp / "cgm.csv").frame
        events = load_events_csv(temp / "events.csv").frame
        metrics, summary = analyze_meals(cgm, events)
        return write_report(cgm, events, metrics, summary, ["All example values are synthetic and do not represent a person."], out_dir)
