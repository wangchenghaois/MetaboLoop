"""Self-contained HTML and JSON output; no network assets or external scripts."""

from __future__ import annotations

import html
import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd


def _display(value: Any) -> str:
    if value is None or pd.isna(value):
        return "—"
    if isinstance(value, (float, np.floating)):
        return f"{float(value):.2f}"
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M UTC")
    return str(value)


def _chart(cgm: pd.DataFrame, events: pd.DataFrame) -> str:
    width, height, pad = 900, 280, 42
    points = cgm.copy()
    if len(points) > 1200:
        indices = np.linspace(0, len(points) - 1, 1200).astype(int)
        points = points.iloc[indices]
    x_values = points["timestamp"].astype("int64").to_numpy(dtype=float)
    y_values = points["glucose_mg_dl"].to_numpy(dtype=float)
    xmin, xmax = float(x_values.min()), float(x_values.max())
    ymin, ymax = float(y_values.min()), float(y_values.max())
    span = max(ymax - ymin, 1.0)
    ymin -= span * 0.08
    ymax += span * 0.08
    xspan = max(xmax - xmin, 1.0)
    coords = [
        (pad + (x - xmin) / xspan * (width - 2 * pad), height - pad - (y - ymin) / (ymax - ymin) * (height - 2 * pad))
        for x, y in zip(x_values, y_values)
    ]
    polyline = " ".join(f"{x:.1f},{y:.1f}" for x, y in coords)
    grid = "".join(
        f'<line x1="{pad}" y1="{y:.1f}" x2="{width-pad}" y2="{y:.1f}" stroke="#e4ebef"/>'
        for y in np.linspace(pad, height - pad, 4)
    )
    event_marks = []
    for _, event in events.loc[events["type"] == "meal"].iterrows():
        stamp = event["timestamp"].value
        if xmin <= stamp <= xmax:
            x = pad + (stamp - xmin) / xspan * (width - 2 * pad)
            event_marks.append(f'<line x1="{x:.1f}" y1="{pad}" x2="{x:.1f}" y2="{height-pad}" stroke="#e29b46" stroke-dasharray="4 4"/>')
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="CGM readings with meal event markers">'
        f'{grid}{"".join(event_marks)}<polyline points="{polyline}" fill="none" stroke="#277c78" stroke-width="2.5"/>'
        f'<text x="{pad}" y="22" fill="#53636d">{ymax:.0f} mg/dL</text>'
        f'<text x="{pad}" y="{height-8}" fill="#53636d">{ymin:.0f} mg/dL</text></svg>'
    )


def _clean_json(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(key): _clean_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_clean_json(item) for item in value]
    if isinstance(value, (pd.Timestamp, np.datetime64)):
        return pd.Timestamp(value).isoformat()
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (float, np.floating)):
        return float(value) if math.isfinite(float(value)) else None
    if pd.isna(value):
        return None
    return value


def write_report(
    cgm: pd.DataFrame,
    events: pd.DataFrame,
    metrics: pd.DataFrame,
    summary: dict[str, Any],
    notices: list[str],
    out_dir: str | Path,
) -> Path:
    directory = Path(out_dir)
    directory.mkdir(parents=True, exist_ok=True)
    metrics.to_csv(directory / "meal_metrics.csv", index=False)
    payload = {"summary": summary, "data_notices": notices, "meal_metrics": metrics.to_dict(orient="records")}
    (directory / "summary.json").write_text(json.dumps(_clean_json(payload), ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8")
    columns = list(metrics.columns)
    headers = "".join(f"<th>{html.escape(str(col))}</th>" for col in columns)
    rows = "".join(
        "<tr>" + "".join(f"<td>{html.escape(_display(value))}</td>" for value in row) + "</tr>"
        for row in metrics.itertuples(index=False, name=None)
    )
    if not rows:
        rows = f'<tr><td colspan="{max(len(columns), 1)}">No meal events found. Add rows with type=meal to the events CSV.</td></tr>'
    notice_items = "".join(f"<li>{html.escape(str(note))}</li>" for note in notices)
    if not notice_items:
        notice_items = "<li>No ingestion warnings.</li>"
    title = "MetaboLoop — personal CGM event report"
    document = f'''<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>
body{{font:15px/1.55 system-ui,sans-serif;max-width:1120px;margin:36px auto;padding:0 18px;background:#f5f8f8;color:#1e3037}}
h1,h2{{color:#1b514f}}.card{{background:white;border:1px solid #dce7e5;border-radius:12px;padding:20px;margin:18px 0;overflow:auto}}
table{{border-collapse:collapse;width:100%;font-size:13px}}th,td{{padding:9px 11px;text-align:left;border-bottom:1px solid #e5eceb;white-space:nowrap}}th{{background:#edf4f2}}
svg{{width:100%;height:auto}}.note{{color:#52666b}}.banner{{background:#fff6e7;border-left:4px solid #e29b46;padding:12px 16px}}
</style></head><body><h1>{title}</h1>
<p class="note">A descriptive summary of your imported CGM readings around logged meals. It does not predict outcomes or recommend treatment.</p>
<section class="card"><h2>Glucose timeline</h2>{_chart(cgm, events)}<p class="note">Orange dashed lines mark logged meals. Values are shown in mg/dL.</p></section>
<section class="card"><h2>Meal event summaries</h2><table><thead><tr>{headers}</tr></thead><tbody>{rows}</tbody></table>
<p class="note">Baseline: median readings from 30 to 5 minutes before a meal. Positive iAUC uses observed adjacent readings and skips gaps longer than 15 minutes. No missing values are interpolated.</p></section>
<section class="card"><h2>Data quality notes</h2><ul>{notice_items}</ul></section>
<section class="card banner"><b>Scope and safety</b><p>This research/wellness utility is not a medical device or clinical decision tool. CGM readings can be noisy; meal-event associations do not prove causation. Do not use this report to diagnose a condition or change medication, insulin, or treatment. Discuss medical questions with a qualified clinician.</p></section>
</body></html>'''
    output = directory / "report.html"
    output.write_text(document, encoding="utf-8")
    return output
