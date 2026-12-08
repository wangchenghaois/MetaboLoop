# Contributing

Issues and pull requests are welcome. Please use synthetic or de-identified examples when reporting data parsing problems. Do not commit identifiable health records, access tokens, or raw exports.

Metric changes should document their time window, unit, missing-data behavior, and intended interpretation. Keep the output descriptive and avoid clinical thresholds or treatment recommendations.

```bash
uv sync --extra dev
uv run ruff check src
uv build
```
