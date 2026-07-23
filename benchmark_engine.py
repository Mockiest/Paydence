"""Reviewed local benchmark loading and context-safe expense comparisons."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Dict, Iterable, List, Optional


DATA_DIR = Path(__file__).with_name("data")
# Kept public for existing callers and tests. It may be patched to a single JSON file.
BENCHMARKS_PATH = DATA_DIR
BENCHMARK_FILES = (
    "rent_benchmarks.json",
    "electricity_benchmarks.json",
    "auto_insurance_benchmarks.json",
    "regional_spending_benchmarks.json",
)
STATE_TO_REGION = {
    "CT": "Northeast", "ME": "Northeast", "MA": "Northeast", "NH": "Northeast", "RI": "Northeast", "VT": "Northeast", "NJ": "Northeast", "NY": "Northeast", "PA": "Northeast",
    "IL": "Midwest", "IN": "Midwest", "MI": "Midwest", "OH": "Midwest", "WI": "Midwest", "IA": "Midwest", "KS": "Midwest", "MN": "Midwest", "MO": "Midwest", "NE": "Midwest", "ND": "Midwest", "SD": "Midwest",
    "DE": "South", "DC": "South", "FL": "South", "GA": "South", "MD": "South", "NC": "South", "SC": "South", "VA": "South", "WV": "South", "AL": "South", "KY": "South", "MS": "South", "TN": "South", "AR": "South", "LA": "South", "OK": "South", "TX": "South",
    "AZ": "West", "CO": "West", "ID": "West", "MT": "West", "NV": "West", "NM": "West", "UT": "West", "WY": "West", "AK": "West", "CA": "West", "HI": "West", "OR": "West", "WA": "West",
}


def _read_json(path: Path) -> List[Dict]:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        return []
    return [item for item in data if isinstance(item, dict)] if isinstance(data, list) else []


def _valid_record(record: Dict) -> bool:
    value = record.get("monthly_value")
    return (
        isinstance(value, (int, float)) and value >= 0 and bool(record.get("category"))
        and bool(record.get("year")) and bool(record.get("source")) and bool(record.get("source_url"))
        and bool(record.get("unit")) and bool(record.get("geography_type"))
    )


def load_benchmarks() -> List[Dict]:
    """Load only validated local records; network access never occurs in the app."""
    if BENCHMARKS_PATH.is_file():
        return [record for record in _read_json(BENCHMARKS_PATH) if _valid_record(record)]
    records: List[Dict] = []
    for filename in BENCHMARK_FILES:
        records.extend(_read_json(BENCHMARKS_PATH / filename))
    return [record for record in records if _valid_record(record)]


def _record_priority(record: Dict, context: Dict) -> int:
    state = context.get("state_code")
    geography_type = record.get("geography_type")
    if state and geography_type == "state" and record.get("state") == state:
        return 4
    if state and geography_type == "regional" and record.get("region") == STATE_TO_REGION.get(state):
        return 3
    if geography_type == "national":
        return 2
    if geography_type == "regional":
        return 1
    return 0


def find_best_benchmark(benchmarks: List[Dict], category: str, context: Optional[Dict] = None) -> Optional[Dict]:
    context = context or {}
    matches = [item for item in benchmarks if item.get("category") == category]
    if not matches:
        return None
    # Preserve source ordering when priority and year are equal, making reviewed files deterministic.
    return max(enumerate(matches), key=lambda pair: (_record_priority(pair[1], context), pair[1].get("year", 0), -pair[0]))[1]


def normalize_value(amount: float, metric: str, context: Optional[Dict] = None) -> Optional[float]:
    """Return a comparable unit, or None when explicit context makes normalization invalid."""
    context = context or {}
    if metric == "per_line":
        lines = context.get("phone_lines")
        if lines is None:
            return amount
        return amount / int(lines) if int(lines) > 0 else None
    if metric == "per_person":
        people = context.get("household_size")
        return amount / max(1, int(people or 1))
    if metric == "per_vehicle":
        vehicles = context.get("insured_vehicles")
        if vehicles is None:
            return amount
        return amount / int(vehicles) if int(vehicles) > 0 else None
    return amount


def calculate_difference(amount: float, benchmark_amount: float) -> float:
    return 0.0 if benchmark_amount <= 0 else (amount - benchmark_amount) / benchmark_amount


def assign_confidence(benchmark: Optional[Dict], _context: Optional[Dict] = None) -> str:
    if not benchmark:
        return "No reliable benchmark"
    return str(benchmark.get("confidence", "Moderate")).capitalize()


def _comparison_level(benchmark: Optional[Dict]) -> str:
    if not benchmark:
        return "Unable to compare reliably"
    geography = benchmark.get("geography_type")
    if geography == "state":
        return f"{benchmark.get('state')} state benchmark"
    if geography == "regional":
        return f"{benchmark.get('region')} regional benchmark"
    return "National benchmark"


def _is_old(benchmark: Dict) -> bool:
    return int(date.today().year) - int(benchmark.get("year", date.today().year)) > 3


def _comparison_safety_note(item: Dict, benchmark: Optional[Dict], context: Dict) -> Optional[str]:
    category = item.get("category")
    if category == "mobile_phone" and int(context.get("phone_lines", 0) or 0) == 0:
        if item.get("amount", 0) > 0:
            return "Phone lines are 0. Confirm whether this amount includes device financing, internet, or another service; no per-line comparison was made."
        return "Not applicable: no phone lines and no mobile-phone expense were entered."
    if category == "auto_insurance" and int(context.get("insured_vehicles", 0) or 0) == 0:
        return "No insured vehicles were entered, so no per-vehicle comparison was made."
    if not benchmark:
        return "No reliable state-level benchmark is currently available for this category."
    if category == "rent" and context.get("expense_share") == "personal_share" and benchmark.get("unit") == "renter_household":
        return "Your rent is your personal share, so it cannot be compared directly with a full-household rent median."
    if category == "rent" and not context.get("rent_includes_utilities"):
        return "This rent amount excludes utilities, while the Census gross-rent benchmark includes certain utilities; a direct comparison would be misleading."
    return None


def analyze_expenses(expenses: Iterable[Dict], obligations: Iterable[Dict], context: Optional[Dict], budget_income: float) -> List[Dict]:
    benchmarks = load_benchmarks()
    context = context or {}
    results = []
    for item in [*expenses, *obligations]:
        amount = item.get("amount", 0.0)
        if not isinstance(amount, (int, float)) or amount < 0:
            continue
        benchmark_key = item.get("benchmark_key") or item.get("category", "other")
        benchmark = find_best_benchmark(benchmarks, benchmark_key, context)
        note = _comparison_safety_note(item, benchmark, context)
        metric = (benchmark or {}).get("unit", {"mobile_phone": "per_line", "auto_insurance": "per_vehicle"}.get(item.get("category"), "household"))
        normalized = normalize_value(amount, metric, context)
        comparison_available = bool(benchmark) and note is None and normalized is not None
        benchmark_amount = float((benchmark or {}).get("monthly_value", 0.0))
        percent_over = calculate_difference(normalized, benchmark_amount) if comparison_available else 0.0
        income_burden = amount / budget_income if budget_income > 0 else 0.0
        concern_score = min(100, 20 + min(50, int(income_burden * 140)) + min(25, int(max(percent_over, 0) * 100)) + (10 if not comparison_available else 0))
        if not comparison_available:
            label = "Comparison needs more context" if note and "No reliable" not in note else "No reliable benchmark"
        elif concern_score >= 80:
            label = "High for the provided circumstances"
        elif concern_score >= 60:
            label = "Somewhat elevated"
        elif concern_score <= 40:
            label = "Lower than expected"
        else:
            label = "Within an expected range"
        results.append({
            "name": item.get("name", "Expense"), "field_id": item.get("field_id"), "category": item.get("category", "other"),
            "amount": amount, "normalized": normalized, "benchmark": benchmark, "benchmark_amount": benchmark_amount,
            "benchmark_normalized": benchmark_amount, "percent_over": percent_over, "income_burden": income_burden,
            "concern_score": concern_score, "label": label, "confidence": assign_confidence(benchmark),
            "comparison_available": comparison_available, "comparison_note": note,
            "comparison_level": _comparison_level(benchmark), "benchmark_year": (benchmark or {}).get("year"),
            "benchmark_unit": metric, "old_benchmark": bool(benchmark and _is_old(benchmark)),
        })
    return results
