# Paydence Planner

Paydence Planner is a local-first Streamlit budgeting tool. It helps users review recurring expenses, estimate a conservative monthly plan, and see context-safe comparisons against reviewed local benchmark data.

## Run locally

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py
```

The Streamlit entry point is `app.py`.

## Deployment on Streamlit Community Cloud

- Main file path: `app.py`
- Python dependency file: `requirements.txt`
- Theme configuration: `.streamlit/config.toml`
- Benchmark files: `data/*.json`

No secrets are required to run the deployed planner. The app reads only bundled, reviewed benchmark files and does not send user-entered financial information to external services.

## Benchmark data

`benchmark_engine.py` loads local JSON files from `data/`. Each usable record includes a source, source URL, year, unit, geography level, methodology note, and confidence level. The app prefers state-level data, then regional, then national data, and otherwise reports that a reliable comparison is unavailable.

`update_benchmarks.py` is a manual maintenance tool and is not used by the deployed app. To update ACS state rent records, set `CENSUS_API_KEY` locally and run:

```powershell
$env:CENSUS_API_KEY = "your-key"
.\.venv\Scripts\python.exe update_benchmarks.py
```

The updater validates all 50 states plus DC, creates a local backup before replacing a file, and retains the national fallback. Do not add API keys or `.streamlit/secrets.toml` to the repository.

## Validation

```powershell
.\.venv\Scripts\python.exe verify_paydence.py
```

This runs the unit suite, Streamlit integration checks, and deterministic randomized QA.

## Disclaimer

Paydence Planner provides educational budgeting estimates, not financial, lending, tax, investment, or legal advice.
