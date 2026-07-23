"""Deterministic mathematical and Streamlit QA for Paydence Planner.

Run directly or through ``verify_paydence.py``. The oracle below deliberately
does not call the engine helpers it is checking.
"""

import json
import math
import random
import re
import tempfile
import traceback
from pathlib import Path
from unittest.mock import patch

import benchmark_engine
import financial_engine


SEED = 20260723
SCENARIO_COUNT = 5_000
ABS_TOLERANCE = 0.01
FAILURES_PATH = Path(__file__).with_name("qa_failures.json")

CATEGORIES = [
    ("Rent or mortgage", "housing", False),
    ("Electricity", "utilities", False),
    ("Groceries", "groceries", False),
    ("Fuel", "transportation", False),
    ("Phone", "phone", False),
    ("Auto insurance", "insurance", False),
    ("Subscriptions", "subscriptions", False),
    ("Entertainment", "entertainment", False),
    ("Medical", "medical", False),
    ("Childcare", "childcare", False),
    ("Credit-card minimums", "debt", True),
    ("Student loans", "debt", True),
    ("Personal loans", "debt", True),
    ("Auto loan", "debt", True),
    ("Custom obligation", "custom obligation", False),
]


def close(actual, expected, label):
    if actual is None or expected is None:
        return actual is expected
    return math.isclose(actual, expected, abs_tol=ABS_TOLERANCE, rel_tol=0)


def multiplier(frequency):
    return {"1": 4.0, "2": 2.0, "3": 2.0, "4": 1.0}[frequency]


def average_multiplier(frequency):
    return {"1": 52 / 12, "2": 26 / 12, "3": 2.0, "4": 1.0}[frequency]


def expected_status(remaining, take_home):
    if remaining < 0:
        return "Deficit"
    if remaining <= financial_engine.BREAK_EVEN_TOLERANCE:
        return "Breaking even"
    percent = remaining / take_home if take_home else 0.0
    if percent >= 0.20:
        return "Comfortable"
    if percent >= 0.10:
        return "Stable"
    return "Tight"


def make_item(name, category, amount, is_debt):
    return {"name": name, "category": category, "amount": amount, "is_debt": is_debt, "is_essential": True}


def make_random_scenario(rng):
    frequency = rng.choice(["1", "2", "3", "4"])
    paycheck = rng.choice([0.0, 0.01, rng.uniform(25, 20_000)])
    income_type = rng.choice(["gross", "take-home"])
    rate = rng.uniform(0.25, 0.95)
    expenses, obligations = [], []
    for name, category, is_debt in CATEGORIES:
        amount = round(rng.expovariate(1 / 350), 2) if rng.random() < 0.72 else 0.0
        item = make_item(name, category, amount, is_debt)
        (obligations if name == "Custom obligation" else expenses).append(item)
    context = {
        "take_home_rate": rate,
        "debt_information_complete": rng.choice([True, False]),
        "household_size": rng.randint(1, 8),
        "phone_lines": rng.randint(0, 6),
        "insured_vehicles": rng.randint(0, 4),
        "expense_share": rng.choice(["personal_share", "household_total"]),
    }
    if rng.random() < 0.4:
        context["location"] = "Example State"
    savings_goal = None if rng.random() < 0.7 else (0.0 if rng.random() < 0.5 else round(rng.uniform(1, 5_000), 2))
    return {
        "paycheck_amount": paycheck,
        "pay_frequency": frequency,
        "income_type": income_type,
        "take_home_monthly_income": None,
        "gross_monthly_income": None,
        "expenses": expenses,
        "obligations": obligations,
        "savings_goal": savings_goal,
        "context": context,
    }


def oracle(scenario):
    gross_or_takehome = scenario["paycheck_amount"] * multiplier(scenario["pay_frequency"])
    average_input = scenario["paycheck_amount"] * average_multiplier(scenario["pay_frequency"])
    rate = scenario["context"]["take_home_rate"]
    if scenario["income_type"] == "gross":
        gross, take_home = gross_or_takehome, gross_or_takehome * rate
        average_gross, average_take_home = average_input, average_input * rate
    else:
        take_home, gross = gross_or_takehome, gross_or_takehome / rate if gross_or_takehome else 0.0
        average_take_home, average_gross = average_input, average_input / rate if average_input else 0.0
    required = sum(item["amount"] for item in scenario["expenses"] + scenario["obligations"])
    debt = sum(item["amount"] for item in scenario["expenses"] + scenario["obligations"] if item["is_debt"])
    suggested_savings = gross * financial_engine.DEFAULT_SUGGESTED_SAVINGS_RATE
    savings = suggested_savings if scenario["savings_goal"] is None else scenario["savings_goal"]
    before = take_home - required
    after = before - savings
    ratio = required / take_home if take_home else None
    planned_ratio = (required + savings) / take_home if take_home else None
    dti = debt / gross if scenario["context"]["debt_information_complete"] and gross > 0 else None
    return {
        "conservative_monthly_gross_income": gross,
        "estimated_monthly_take_home_income": take_home,
        "average_monthly_gross_income": average_gross,
        "average_monthly_take_home_income": average_take_home,
        "required_monthly_expenses": required,
        "debt_payments": debt,
        "suggested_savings_target": suggested_savings,
        "selected_savings_target": savings,
        "remaining_before_savings": before,
        "remaining_after_suggested_savings": after,
        "obligations_ratio": ratio,
        "planned_allocation_ratio": planned_ratio,
        "dti": dti,
        "status": expected_status(before, take_home),
    }


def validate_recommendations(plan, failures):
    expense_amounts = {item["name"].lower(): item["amount"] for item in plan["pressure_items"]}
    for recommendation in plan["recommendations"]:
        match = re.search(r"Reducing (.+) from \$([\d,.]+) to \$([\d,.]+) saves \$([\d,.]+)", recommendation)
        if not match:
            continue
        name, original, target, savings = match.groups()
        original, target, savings = (float(value.replace(",", "")) for value in (original, target, savings))
        if target < 0 or target > original or not close(original - target, savings, "recommendation savings"):
            failures.append({"type": "recommendation_mismatch", "recommendation": recommendation})
        if name not in expense_amounts or original > expense_amounts[name] + ABS_TOLERANCE:
            failures.append({"type": "recommendation_exceeds_entered_amount", "recommendation": recommendation})


def validate_language(plan, failures):
    text = " ".join([plan["assessment"]["headline"], plan["assessment"]["explanation"], *plan["recommendations"]]).lower()
    if any(word in text for word in ("irresponsible", "reckless", "wasteful")):
        failures.append({"type": "judgmental_language", "text": text})
    if plan["remaining_before_savings"] < 0 and plan["assessment"]["level"] != "Deficit":
        failures.append({"type": "deficit_status_contradiction", "text": text})
    if plan["remaining_before_savings"] >= 0 and "required expenses exceed" in text:
        failures.append({"type": "positive_budget_deficit_wording", "text": text})
    if plan["remaining_after_suggested_savings"] < 0 and plan["selected_savings_target"] > 0 and "suggested savings" not in text:
        failures.append({"type": "missing_optional_savings_wording", "text": text})


def validate_plan(scenario, plan, failures):
    expected = oracle(scenario)
    for key in (
        "conservative_monthly_gross_income",
        "estimated_monthly_take_home_income",
        "average_monthly_gross_income",
        "average_monthly_take_home_income",
        "required_monthly_expenses",
        "debt_payments",
        "suggested_savings_target",
        "selected_savings_target",
        "remaining_before_savings",
        "remaining_after_suggested_savings",
        "obligations_ratio",
        "planned_allocation_ratio",
        "dti",
    ):
        if not close(plan[key], expected[key], key):
            failures.append({"type": "math_mismatch", "field": key, "expected": expected[key], "actual": plan[key], "scenario": scenario})
    if plan["assessment"]["level"] != expected["status"]:
        failures.append({"type": "status_mismatch", "expected": expected["status"], "actual": plan["assessment"]["level"], "scenario": scenario})
    if not close(plan["remaining_after_suggested_savings"] + plan["selected_savings_target"], plan["remaining_before_savings"], "cushion identity"):
        failures.append({"type": "cushion_identity", "scenario": scenario})
    if plan["estimated_monthly_take_home_income"] == 0 and (plan["obligations_ratio"] is not None or plan["planned_allocation_ratio"] is not None):
        failures.append({"type": "zero_income_ratio", "scenario": scenario})
    if any(not math.isfinite(value) for value in (plan["required_monthly_expenses"], plan["remaining_before_savings"], plan["remaining_after_suggested_savings"])):
        failures.append({"type": "non_finite_output", "scenario": scenario})
    if plan["obligations_ratio"] is not None and plan["obligations_ratio"] > 1 and plan["assessment"]["level"] != "Deficit":
        failures.append({"type": "ratio_status_contradiction", "scenario": scenario})
    if plan["dti"] == 0 and plan["debt_payments"] > 0:
        failures.append({"type": "zero_dti_with_debt", "scenario": scenario})
    validate_recommendations(plan, failures)
    validate_language(plan, failures)


def explicit_scenarios():
    scenarios = []
    for required, expected in ((2500, "Comfortable"), (3400, "Stable"), (3800, "Tight"), (4000, "Breaking even"), (4100, "Deficit")):
        scenario = {
            "paycheck_amount": 2000.0,
            "pay_frequency": "2",
            "income_type": "take-home",
            "take_home_monthly_income": None,
            "gross_monthly_income": None,
            "expenses": [make_item("Rent or mortgage", "housing", required, False)],
            "obligations": [],
            "savings_goal": None,
            "context": {"debt_information_complete": True, "take_home_rate": 0.78},
        }
        scenarios.append((scenario, expected))
    gross_example = {
        "paycheck_amount": 459.0, "pay_frequency": "3", "income_type": "gross", "take_home_monthly_income": None,
        "gross_monthly_income": None,
        "expenses": [make_item("Rent or mortgage", "housing", 591.0, False), make_item("Entertainment", "entertainment", 56.0, False)],
        "obligations": [], "savings_goal": None,
        "context": {"debt_information_complete": True, "take_home_rate": 0.78},
    }
    scenarios.append((gross_example, "Tight"))
    return scenarios


def run_edge_case_checks(failures):
    for scenario, expected in explicit_scenarios():
        plan = financial_engine.build_plan(**scenario)
        validate_plan(scenario, plan, failures)
        if plan["assessment"]["level"] != expected:
            failures.append({"type": "required_manual_status", "expected": expected, "actual": plan["assessment"]["level"]})
    gross_dti = financial_engine.build_plan(5000, "4", "gross", None, None, [make_item("Credit-card minimums", "debt", 1500, True)], [], None, {"debt_information_complete": True})
    if not close(gross_dti["dti"], 0.30, "manual DTI"):
        failures.append({"type": "manual_dti", "actual": gross_dti["dti"]})
    takehome_dti = financial_engine.build_plan(4000, "4", "take-home", None, None, [make_item("Student loans", "debt", 300, True)], [], None, {"debt_information_complete": True})
    if not (takehome_dti["dti_is_estimated"] and takehome_dti["dti_label"] == "Estimated DTI"):
        failures.append({"type": "takehome_dti_label", "actual": takehome_dti["dti_label"]})
    if benchmark_engine.normalize_value(300, "per_line", {"phone_lines": 2}) != 150:
        failures.append({"type": "phone_normalization"})
    if benchmark_engine.normalize_value(450, "per_vehicle", {"insured_vehicles": 3}) != 150:
        failures.append({"type": "vehicle_normalization"})
    if benchmark_engine.normalize_value(100, "per_line", {}) != 100:
        failures.append({"type": "missing_context_normalization"})
    for invalid in (-0.01, float("nan"), float("inf")):
        try:
            financial_engine.build_plan(invalid, "4", "gross", None, None, [], [], None, {})
            failures.append({"type": "negative_or_nonfinite_input_accepted", "value": repr(invalid)})
        except ValueError:
            pass
    with tempfile.TemporaryDirectory() as directory:
        malformed = Path(directory) / "benchmarks.json"
        malformed.write_text("{not valid json", encoding="utf-8")
        with patch.object(benchmark_engine, "BENCHMARKS_PATH", malformed):
            if benchmark_engine.load_benchmarks() != []:
                failures.append({"type": "malformed_benchmark_not_safe"})
        with patch.object(benchmark_engine, "BENCHMARKS_PATH", Path(directory) / "missing.json"):
            if benchmark_engine.load_benchmarks() != []:
                failures.append({"type": "missing_benchmark_not_safe"})
    duplicates = [{"category": "phone", "monthly_value": 80}, {"category": "phone", "monthly_value": 90}]
    if benchmark_engine.find_best_benchmark(duplicates, "phone")["monthly_value"] != 80:
        failures.append({"type": "duplicate_benchmark_selection"})


def run_streamlit_checks(failures):
    from streamlit.testing.v1 import AppTest

    def text(app, label):
        return next(widget for widget in app.text_input if widget.label == label)

    initial = AppTest.from_file("app.py").run(timeout=20)
    if initial.exception:
        failures.append({"type": "ui_load", "exceptions": [str(item.value) for item in initial.exception]})
        return
    labels = [item.label for item in initial.text_input]
    if "Paycheck amount" not in labels or any(label in labels for label in ("Gross monthly income", "Take-home monthly income", "Monthly savings goal")):
        failures.append({"type": "ui_money_input_structure", "labels": labels})
    phone_widget = next(widget for widget in initial.number_input if widget.label == "Phone lines")
    if phone_widget.value != 0:
        failures.append({"type": "ui_phone_line_default", "actual": phone_widget.value})

    for required, expected_headline in ((2500.0, "healthy monthly cushion"), (4000.0, "almost nothing"), (4100.0, "short by about")):
        app = AppTest.from_file("app.py").run(timeout=20)
        app.selectbox[0].set_value("Biweekly")
        app.selectbox[1].set_value("Prefer not to say")
        app.segmented_control[0].set_value("Take-home pay after deductions")
        text(app, "Paycheck amount").set_value("2000")
        text(app, "Rent").set_value(str(required))
        app.button[0].click().run(timeout=20)
        if app.exception or not any(expected_headline in item.value for item in app.subheader):
            failures.append({"type": "ui_status", "required": required, "exceptions": [str(item.value) for item in app.exception]})

    app = AppTest.from_file("app.py").run(timeout=20)
    app.selectbox[1].set_value("North Carolina")
    text(app, "Paycheck amount").set_value("$1,000")
    text(app, "Credit-card minimum payments").set_value("100")
    debt_checkbox = next(widget for widget in app.checkbox if "required monthly loan" in widget.label)
    debt_checkbox.set_value(False)
    app.button[0].click().run(timeout=20)
    rendered_text = " ".join([item.value for item in app.caption] + [str(item.value) for item in app.markdown])
    if app.exception or "Debt-to-income ratio unavailable" not in rendered_text:
        failures.append({"type": "ui_dti_unavailable", "exceptions": [str(item.value) for item in app.exception]})


def run_qa() -> dict:
    rng = random.Random(SEED)
    failures = []
    for index in range(SCENARIO_COUNT):
        scenario = make_random_scenario(rng)
        try:
            plan = financial_engine.build_plan(**scenario)
            validate_plan(scenario, plan, failures)
        except Exception:
            failures.append({"type": "uncaught_engine_exception", "index": index, "scenario": scenario, "traceback": traceback.format_exc()})
    run_edge_case_checks(failures)
    run_streamlit_checks(failures)
    FAILURES_PATH.write_text(json.dumps(failures, indent=2, default=str), encoding="utf-8")
    summary = {
        "seed": SEED,
        "scenarios_tested": SCENARIO_COUNT,
        "tests_failed": len(failures),
        "contradiction_count": sum("contradiction" in item["type"] for item in failures),
        "mathematical_mismatch_count": sum("mismatch" in item["type"] or "identity" in item["type"] for item in failures),
        "recommendation_mismatch_count": sum("recommendation" in item["type"] for item in failures),
        "benchmark_mismatch_count": sum("benchmark" in item["type"] or "normalization" in item["type"] for item in failures),
        "ui_test_failures": sum(item["type"].startswith("ui_") for item in failures),
    }
    print(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    summary = run_qa()
    raise SystemExit(1 if summary["tests_failed"] else 0)
