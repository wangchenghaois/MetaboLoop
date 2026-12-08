# MetaboLoop

**A local-first tool for exploring personal CGM responses around logged meals.**

MetaboLoop imports a CGM export and a simple event log, aligns timestamps, summarizes the observed glucose curve around each meal, and creates an offline HTML report. It is an early research/wellness utility: the first version describes logged observations; it does not predict glucose, recommend food choices, or infer treatment.

## Install

Python 3.10 or newer is required.

```bash
python -m pip install metaboloop
```

For development:

```bash
python -m pip install -e '.[dev]'
```

## Try the synthetic demo

```bash
metaboloop demo --out-dir ./metaboloop-demo
```

The demo creates `report.html`, `meal_metrics.csv`, and `summary.json`. All readings and events are synthetic and do not represent a person.

## Analyze your own exports

The CGM CSV needs `timestamp` and `glucose` columns. The events CSV needs `timestamp`, `type`, and `label`; meal rows use `type=meal`. Timestamps with UTC offsets are accepted. If the export has local timestamps without offsets, pass the correct IANA time zone explicitly.

```bash
metaboloop analyze \
  --cgm ./data/cgm.csv \
  --events ./data/events.csv \
  --glucose-unit mmol/L \
  --timezone Asia/Shanghai \
  --out-dir ./reports/personal-run
```

Column names can be customized with `--time-col`, `--glucose-col`, `--event-time-col`, `--event-type-col`, and `--event-label-col`. Supported glucose units are `mg/dL` and `mmol/L`; the report displays mg/dL.

Example events CSV:

```csv
timestamp,type,label
2026-06-01T08:00:00+08:00,meal,oatmeal and yogurt
2026-06-01T12:30:00+08:00,activity,walk after lunch
```

MetaboLoop analyzes `type=meal` events in this release. Other events are preserved as context for later versions but do not currently change the meal calculations.

## What the report calculates

- Baseline: median CGM readings from 30 to 5 minutes before a meal.
- Peak change: highest observed reading during the following 3 hours minus that baseline.
- Time to peak: elapsed minutes from the logged meal time to the observed peak.
- Positive incremental area: area above baseline using observed adjacent readings; intervals with gaps over 15 minutes are skipped.
- Coverage notes: event windows with limited readings are marked for cautious interpretation. Missing readings are not interpolated.

These are descriptive summaries, not clinical thresholds. A single meal event cannot establish a stable personal response. Meal-event associations do not show that an action caused a glucose change.

## Data handling and scope

The CLI reads local CSV files and writes reports to a directory you choose. It has no account, network call, cloud database, or image upload. Review your CGM exports before sharing them; they can contain sensitive health information.

This project is not a medical device or clinical decision tool. Do not use it to diagnose a condition or change medication, insulin, or treatment. It does not yet connect to HealthKit/Oura, estimate food nutrients from photos, predict future glucose, or provide dietary prescriptions.

## Development

```bash
uv sync --extra dev
uv run ruff check src
uv build
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [CHANGELOG.md](CHANGELOG.md).

## License

MIT. See [LICENSE](LICENSE).
