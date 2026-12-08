"""Descriptive, event-centered CGM summaries; no clinical thresholds or advice."""

from __future__ import annotations

import numpy as np
import pandas as pd


def estimate_interval_minutes(cgm: pd.DataFrame) -> float | None:
    gaps = cgm["timestamp"].sort_values().diff().dt.total_seconds().div(60).dropna()
    plausible = gaps[(gaps > 0) & (gaps <= 30)]
    return float(plausible.median()) if not plausible.empty else None


def _positive_iauc(readings: pd.DataFrame, baseline: float) -> float:
    if len(readings) < 2:
        return float("nan")
    delta = np.maximum(readings["glucose_mg_dl"].to_numpy(dtype=float) - baseline, 0)
    area = 0.0
    stamps = readings["timestamp"].tolist()
    for i in range(len(stamps) - 1):
        gap = (stamps[i + 1] - stamps[i]).total_seconds() / 60.0
        if 0 < gap <= 15:
            area += (delta[i] + delta[i + 1]) * 0.5 * gap
    return area / 60.0  # mg/dL·hour; segments across long missing-data gaps are skipped.


def analyze_meals(cgm: pd.DataFrame, events: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, float | int | None]]:
    meals = events.loc[events["type"] == "meal"].copy()
    interval = estimate_interval_minutes(cgm)
    expected = 180.0 / interval if interval and interval > 0 else None
    rows: list[dict[str, object]] = []
    for event_id, event in meals.reset_index(drop=True).iterrows():
        elapsed = (cgm["timestamp"] - event["timestamp"]).dt.total_seconds() / 60
        baseline_rows = cgm.loc[(elapsed >= -30) & (elapsed <= -5)].sort_values("timestamp")
        after_rows = cgm.loc[(elapsed >= 0) & (elapsed <= 180)].copy().sort_values("timestamp")
        label = event["label"] or f"Meal {event_id + 1}"
        if len(baseline_rows) < 2 or after_rows.empty:
            rows.append({
                "event_id": event_id + 1, "timestamp": event["timestamp"], "label": label,
                "baseline_mg_dl": np.nan, "peak_delta_mg_dl": np.nan,
                "time_to_peak_min": np.nan, "positive_iauc_mg_dl_h": np.nan,
                "readings_3h": len(after_rows), "coverage_estimate": 0.0,
                "status": "insufficient baseline or post-event readings",
            })
            continue
        baseline = float(baseline_rows["glucose_mg_dl"].median())
        peak_index = after_rows["glucose_mg_dl"].idxmax()
        peak_time = cgm.loc[peak_index, "timestamp"]
        peak_delta = float(cgm.loc[peak_index, "glucose_mg_dl"] - baseline)
        time_to_peak = float((peak_time - event["timestamp"]).total_seconds() / 60)
        coverage = min(1.0, len(after_rows) / expected) if expected else np.nan
        status = "descriptive; incomplete window" if after_rows["timestamp"].max() < event["timestamp"] + pd.Timedelta(minutes=150) else "descriptive"
        if pd.notna(coverage) and coverage < 0.5:
            status = "low CGM coverage; interpret cautiously"
        rows.append({
            "event_id": event_id + 1, "timestamp": event["timestamp"], "label": label,
            "baseline_mg_dl": baseline, "peak_delta_mg_dl": peak_delta,
            "time_to_peak_min": time_to_peak,
            "positive_iauc_mg_dl_h": _positive_iauc(after_rows, baseline),
            "readings_3h": len(after_rows), "coverage_estimate": coverage,
            "status": status,
        })
    result = pd.DataFrame(rows, columns=[
        "event_id", "timestamp", "label", "baseline_mg_dl", "peak_delta_mg_dl",
        "time_to_peak_min", "positive_iauc_mg_dl_h", "readings_3h", "coverage_estimate", "status",
    ])
    numeric = result["peak_delta_mg_dl"].dropna() if not result.empty else pd.Series(dtype=float)
    summary = {
        "meal_events": len(result),
        "analyzable_meals": int(numeric.notna().sum()),
        "median_peak_delta_mg_dl": float(numeric.median()) if len(numeric) else None,
        "median_time_to_peak_min": float(result["time_to_peak_min"].median()) if result["time_to_peak_min"].notna().any() else None,
    }
    return result, summary
