"""CSV ingestion, timestamp normalization, and conservative data checks."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass
class LoadedData:
    frame: pd.DataFrame
    notices: list[str]


def _parse_timestamp(value: Any, timezone: str | None) -> pd.Timestamp | pd.NaT:
    if pd.isna(value):
        return pd.NaT
    try:
        stamp = pd.Timestamp(value)
        if stamp.tzinfo is None:
            if timezone is None:
                raise ValueError("timestamps without a UTC offset require --timezone")
            stamp = stamp.tz_localize(timezone, ambiguous="raise", nonexistent="raise")
        return stamp.tz_convert("UTC")
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Cannot interpret timestamp {value!r}: {exc}") from exc


def _timestamp_column(series: pd.Series, timezone: str | None) -> tuple[pd.Series, int]:
    parsed: list[pd.Timestamp | pd.NaT] = []
    invalid = 0
    for value in series:
        try:
            stamp = _parse_timestamp(value, timezone)
        except ValueError as exc:
            if "require --timezone" in str(exc):
                raise
            stamp = pd.NaT
        if pd.isna(stamp):
            invalid += 1
        parsed.append(stamp)
    return pd.Series(pd.to_datetime(parsed, utc=True), index=series.index), invalid


def load_cgm_csv(
    path: str | Path,
    *,
    time_col: str = "timestamp",
    glucose_col: str = "glucose",
    unit: str = "mg/dL",
    timezone: str | None = None,
) -> LoadedData:
    """Load glucose observations and normalize values to mg/dL and timestamps to UTC."""
    frame = pd.read_csv(path)
    missing = [col for col in (time_col, glucose_col) if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing CGM columns {missing}; available columns: {list(frame.columns)}")
    timestamps, bad_timestamps = _timestamp_column(frame[time_col], timezone)
    glucose = pd.to_numeric(frame[glucose_col], errors="coerce")
    valid = timestamps.notna() & glucose.notna() & (glucose >= 0)
    notices: list[str] = []
    if bad_timestamps:
        notices.append(f"Dropped {bad_timestamps} row(s) with invalid timestamps.")
    invalid_values = int((~glucose.notna() | (glucose < 0)).sum())
    if invalid_values:
        notices.append(f"Dropped {invalid_values} row(s) with missing or negative glucose values.")
    frame = pd.DataFrame({"timestamp": timestamps[valid], "glucose_mg_dl": glucose[valid].astype(float)})
    unit_key = unit.strip().lower().replace(" ", "")
    if unit_key in {"mmol/l", "mmoll", "mmol"}:
        frame["glucose_mg_dl"] *= 18.0182
    elif unit_key not in {"mg/dl", "mgdl", "mg"}:
        raise ValueError("glucose unit must be mg/dL or mmol/L")
    if frame.empty:
        raise ValueError("No valid CGM readings remain after parsing.")
    duplicate_count = int(frame.duplicated("timestamp").sum())
    if duplicate_count:
        notices.append(f"Combined {duplicate_count} duplicate timestamp(s) using the median.")
        frame = frame.groupby("timestamp", as_index=False)["glucose_mg_dl"].median()
    frame = frame.sort_values("timestamp").reset_index(drop=True)
    if len(frame) < 5:
        notices.append("Fewer than five valid CGM readings are available; event summaries may be incomplete.")
    return LoadedData(frame, notices)


def load_events_csv(
    path: str | Path,
    *,
    time_col: str = "timestamp",
    type_col: str = "type",
    label_col: str = "label",
    timezone: str | None = None,
) -> LoadedData:
    frame = pd.read_csv(path)
    missing = [col for col in (time_col, type_col, label_col) if col not in frame.columns]
    if missing:
        raise ValueError(f"Missing event columns {missing}; available columns: {list(frame.columns)}")
    timestamps, bad_timestamps = _timestamp_column(frame[time_col], timezone)
    valid = timestamps.notna() & frame[type_col].notna()
    notices: list[str] = []
    if bad_timestamps:
        notices.append(f"Dropped {bad_timestamps} event(s) with invalid timestamps.")
    events = pd.DataFrame({
        "timestamp": timestamps[valid],
        "type": frame.loc[valid, type_col].astype(str).str.strip().str.lower(),
        "label": frame.loc[valid, label_col].fillna("").astype(str).str.strip(),
    }).sort_values("timestamp").reset_index(drop=True)
    if events.empty:
        notices.append("No valid events were found.")
    return LoadedData(events, notices)
