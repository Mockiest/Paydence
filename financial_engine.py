import math
import re
from typing import Dict, List, Optional, Tuple

from benchmark_engine import analyze_expenses
from field_catalog import FIELDS_BY_ID


DEFAULT_TAKE_HOME_RATE = 0.78
DEFAULT_SUGGESTED_SAVINGS_RATE = 0.10
DEFAULT_SAFE_CUSHION = 100.0
BREAK_EVEN_TOLERANCE = 5.0

ADJUSTABLE_CATEGORIES = {
    "entertainment", "subscriptions", "mobile_phone", "groceries", "dining_takeout",
    "clothing", "personal_care", "pet_expenses", "rideshare_taxi", "memberships",
}
REDUCTION_TARGETS = {
    "entertainment": 30.0,
    "subscriptions": 20.0,
    "phone": 60.0,
    "groceries": 0.0,
    "transportation": 0.0,
}


def format_currency(amount: Optional[float]) -> str:
    if amount is None:
        return "Unavailable"
    if not math.isfinite(amount):
        return "Unavailable"
    if amount < 0:
        return f"-${abs(amount):,.2f}"
    return f"${amount:,.2f}"


def parse_amount_input(raw_value: Optional[str]) -> Optional[float]:
    """Parse an optional USD amount. Blank is intentionally distinct from an explicit $0."""
    if raw_value is None:
        return None
    text = str(raw_value).strip()
    if not text:
        return None
    if text.lower() in {"na", "n/a"}:
        return 0.0
    if not re.fullmatch(r"\$?\s*(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?", text):
        return None
    value = float(text.replace("$", "").replace(",", "").strip())
    return value if math.isfinite(value) and value >= 0 else None


def calculate_monthly_income(paycheck_amount: float, frequency: str) -> float:
    _validate_nonnegative("paycheck amount", paycheck_amount)
    if frequency == "1":
        return paycheck_amount * 52 / 12
    if frequency == "2":
        return paycheck_amount * 26 / 12
    if frequency == "3":
        return paycheck_amount * 2
    return paycheck_amount


def get_paychecks_per_month(frequency: str) -> float:
    return {"1": 52 / 12, "2": 26 / 12, "3": 2}.get(frequency, 1)


def get_conservative_monthly_income(paycheck_amount: float, frequency: str) -> float:
    _validate_nonnegative("paycheck amount", paycheck_amount)
    if frequency == "1":
        return paycheck_amount * 4
    if frequency in {"2", "3"}:
        return paycheck_amount * 2
    return paycheck_amount


def _validate_nonnegative(name: str, value: float) -> None:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite, non-negative number")


def _validate_take_home_rate(take_home_rate: float) -> None:
    if not math.isfinite(take_home_rate) or not 0 < take_home_rate <= 1:
        raise ValueError("take-home rate must be greater than 0 and no more than 1")


def calculate_income_estimates(
    paycheck_amount: float,
    pay_frequency: str,
    income_type: str,
    take_home_rate: float = DEFAULT_TAKE_HOME_RATE,
) -> Dict[str, Optional[float]]:
    """Return monthly income estimates without treating gross income as spendable cash."""
    _validate_take_home_rate(take_home_rate)
    conservative_input_income = get_conservative_monthly_income(paycheck_amount, pay_frequency)
    average_input_income = calculate_monthly_income(paycheck_amount, pay_frequency)

    if income_type == "take-home":
        conservative_take_home = conservative_input_income
        conservative_gross = conservative_take_home / take_home_rate if conservative_take_home else 0.0
        average_take_home = average_input_income
        average_gross = average_take_home / take_home_rate if average_take_home else 0.0
    else:
        conservative_gross = conservative_input_income
        conservative_take_home = conservative_gross * take_home_rate
        average_gross = average_input_income
        average_take_home = average_gross * take_home_rate

    return {
        "conservative_monthly_gross_income": conservative_gross,
        "conservative_monthly_take_home_income": conservative_take_home,
        "average_monthly_gross_income": average_gross,
        "average_monthly_take_home_income": average_take_home,
        # Backward-compatible names used by the CLI.
        "monthly_gross_income": conservative_gross,
        "monthly_take_home_income": conservative_take_home,
        "monthly_average_income": average_input_income,
        "conservative_monthly_income": conservative_input_income,
        "take_home_rate": take_home_rate,
    }


def calculate_suggested_savings_goal(conservative_monthly_gross_income: float, _required_expenses: float = 0.0) -> float:
    """Return optional guidance; this is deliberately not part of required expenses."""
    _validate_nonnegative("conservative monthly gross income", conservative_monthly_gross_income)
    return conservative_monthly_gross_income * DEFAULT_SUGGESTED_SAVINGS_RATE


def get_income_explanation(paycheck_amount: float, frequency: str) -> str:
    if frequency == "1":
        return (
            f"Weekly pay is {format_currency(paycheck_amount)}. The conservative monthly amount uses "
            f"four paychecks, or {format_currency(paycheck_amount * 4)}; the annual average is "
            f"{format_currency(paycheck_amount * 52 / 12)}."
        )
    if frequency == "2":
        return (
            f"Biweekly pay is {format_currency(paycheck_amount)} and produces 26 paychecks per year. "
            f"The safer monthly budgeting amount uses two paychecks, or {format_currency(paycheck_amount * 2)}. "
            f"Two months usually have 3 paychecks; the annual average is {format_currency(paycheck_amount * 26 / 12)}."
        )
    if frequency == "3":
        return f"Twice-monthly pay is {format_currency(paycheck_amount)}, or {format_currency(paycheck_amount * 2)} each month."
    return f"Monthly pay is {format_currency(paycheck_amount)}."


def classify_standard_expense(name: str) -> Tuple[str, bool, bool]:
    normalized = name.lower()
    for field in FIELDS_BY_ID.values():
        if normalized == field["display_name"].lower():
            return field["category"], field["is_debt"], field["is_essential"]
    if "rent" in normalized:
        return "rent", False, True
    if "mortgage" in normalized:
        return "mortgage", True, True
    if "electric" in normalized:
        return "electricity", False, True
    if "water" in normalized or "sewer" in normalized:
        return "water_sewer", False, True
    if "grocer" in normalized:
        return "groceries", False, True
    if any(word in normalized for word in ("car payment", "auto loan", "vehicle loan")):
        return "vehicle_loan", True, True
    if "student loan" in normalized:
        return "student_loan", True, True
    if "personal loan" in normalized:
        return "personal_loan", True, True
    if any(word in normalized for word in ("credit-card", "credit card")):
        return "credit_card", True, True
    if "medical debt" in normalized:
        return "medical_debt", True, True
    if "other debt" in normalized or "debt payment" in normalized:
        return "other_debt", True, True
    if "fuel" in normalized:
        return "fuel", False, True
    if "maintenance" in normalized or "repair" in normalized:
        return "vehicle_maintenance", False, True
    if "public transportation" in normalized:
        return "public_transportation", False, True
    if "auto insurance" in normalized:
        return "auto_insurance", False, True
    if "insurance" in normalized:
        return "home_insurance", False, True
    if "internet" in normalized:
        return "internet", False, True
    if "phone" in normalized:
        return "mobile_phone", False, True
    if "subscription" in normalized:
        return "subscriptions", False, True
    if "entertain" in normalized:
        return "entertainment", False, True
    if "medical" in normalized:
        return "medical_expenses", False, True
    if "childcare" in normalized:
        return "childcare", False, True
    return "other", False, True


def classify_custom_obligation(name: str) -> Tuple[str, bool, bool]:
    normalized = name.lower()
    if any(word in normalized for word in ("mortgage", "loan", "credit", "debt", "medical payment")):
        return "debt", True, True
    if "tax" in normalized:
        return "taxes", False, True
    return "custom obligation", False, True


def calculate_debt_payments(expenses: List[Dict], obligations: List[Dict]) -> float:
    total = 0.0
    for item in [*expenses, *obligations]:
        amount = item.get("amount", 0.0)
        _validate_nonnegative(f"amount for {item.get('name', 'expense')}", amount)
        if item.get("is_debt"):
            total += amount
    return total


def calculate_monthly_obligation_ratio(required_monthly_expenses: float, estimated_take_home_income: float) -> Optional[float]:
    if estimated_take_home_income <= 0:
        return None
    return required_monthly_expenses / estimated_take_home_income


def calculate_dti(
    debt_payments: float,
    gross_monthly_income: Optional[float],
    debt_information_complete: bool = True,
) -> Optional[float]:
    if not debt_information_complete or not gross_monthly_income or gross_monthly_income <= 0:
        return None
    return debt_payments / gross_monthly_income


def assess_financial_state(
    remaining_before_savings: float,
    estimated_take_home_income: float,
    remaining_after_suggested_savings: float,
) -> Dict[str, str]:
    """Set the primary status from required expenses only."""
    if remaining_before_savings < 0:
        level = "Deficit"
        headline = f"Your budget is currently short by about {format_currency(-remaining_before_savings)} per month."
        explanation = "Your required expenses exceed your estimated take-home income. Paycheck timing alone cannot fix this gap."
    elif remaining_before_savings <= BREAK_EVEN_TOLERANCE:
        level = "Breaking even"
        headline = "Your required expenses leave almost nothing each month."
        explanation = "Your bills technically fit, but there is effectively no room for emergencies or irregular costs."
    else:
        remaining_percentage = remaining_before_savings / estimated_take_home_income if estimated_take_home_income else 0.0
        if remaining_percentage >= 0.20:
            level = "Comfortable"
            headline = "Your required expenses leave a healthy monthly cushion."
        elif remaining_percentage >= 0.10:
            level = "Stable"
            headline = "Your required expenses leave a useful monthly cushion."
        else:
            level = "Tight"
            headline = f"Your required expenses leave about {format_currency(remaining_before_savings)} per month."
        explanation = (
            f"Your estimated monthly take-home income is {format_currency(estimated_take_home_income)}. "
            f"Your required expenses leave {format_currency(remaining_before_savings)} before optional savings."
        )

    if remaining_after_suggested_savings < 0:
        explanation += (
            f" Following the full suggested savings target would place the plan about "
            f"{format_currency(-remaining_after_suggested_savings)} into a monthly deficit."
        )
    return {"level": level, "headline": headline, "explanation": explanation}


def _is_adjustable(item: Dict) -> bool:
    return bool(item.get("is_adjustable", item.get("category") in ADJUSTABLE_CATEGORIES)) and item.get("amount", 0.0) > 0


def identify_budget_pressure_items(
    expenses: List[Dict],
    obligations: List[Dict],
    benchmark_results: List[Dict],
    estimated_take_home_income: float,
) -> List[Dict]:
    benchmark_by_name = {item["name"]: item for item in benchmark_results}
    candidates = []
    for item in [*expenses, *obligations]:
        amount = item.get("amount", 0.0)
        if amount <= 0:
            continue
        benchmark = benchmark_by_name.get(item.get("name"), {})
        burden = amount / estimated_take_home_income if estimated_take_home_income else 0.0
        adjustable = _is_adjustable(item)
        score = burden * 100 + (20 if adjustable else 0) + benchmark.get("concern_score", 0) * 0.25
        candidates.append({**item, "burden": burden, "adjustable": adjustable, "score": score, "benchmark": benchmark})

    candidates.sort(key=lambda item: item["score"], reverse=True)
    return candidates[:3]


def generate_recommendations(
    remaining_after_suggested_savings: float,
    pressure_items: List[Dict],
    desired_cushion: float = DEFAULT_SAFE_CUSHION,
) -> List[str]:
    recommendations = []
    amount_needed_to_break_even = max(-remaining_after_suggested_savings, 0.0)
    amount_needed_for_safe_cushion = max(desired_cushion - remaining_after_suggested_savings, 0.0)

    if amount_needed_to_break_even:
        recommendations.append(f"To make the full plan balance, free up at least {format_currency(amount_needed_to_break_even)} per month.")
    if amount_needed_for_safe_cushion:
        recommendations.append(
            f"To finish with a {format_currency(desired_cushion)} cushion, reduce expenses or add take-home income by "
            f"about {format_currency(amount_needed_for_safe_cushion)} per month."
        )

    for item in pressure_items:
        if not item["adjustable"]:
            continue
        amount = item["amount"]
        target = REDUCTION_TARGETS.get(item["category"], 0.0)
        if target <= 0:
            target = max(0.0, round(amount * 0.85))
        target = min(target, amount)
        savings = max(0.0, amount - target)
        if savings >= 1:
            recommendations.append(
                f"Reducing {item['name'].lower()} from {format_currency(amount)} to {format_currency(target)} saves "
                f"{format_currency(savings)} per month."
            )
    return recommendations[:4] or ["Keep the current cushion visible and revisit any category that changes from month to month."]


def build_plan(
    paycheck_amount: float,
    pay_frequency: str,
    income_type: str,
    take_home_monthly_income: Optional[float],
    gross_monthly_income: Optional[float],
    expenses: List[Dict],
    obligations: List[Dict],
    savings_goal: Optional[float],
    context: Optional[Dict] = None,
) -> Dict:
    context = context or {}
    take_home_rate = context.get("take_home_rate", DEFAULT_TAKE_HOME_RATE)
    _validate_take_home_rate(take_home_rate)
    estimate = calculate_income_estimates(paycheck_amount, pay_frequency, income_type, take_home_rate)

    conservative_gross_income = estimate["conservative_monthly_gross_income"]
    estimated_take_home_income = estimate["conservative_monthly_take_home_income"]
    if income_type == "take-home" and take_home_monthly_income is not None:
        _validate_nonnegative("take-home monthly income", take_home_monthly_income)
        estimated_take_home_income = take_home_monthly_income
        conservative_gross_income = estimated_take_home_income / take_home_rate if estimated_take_home_income else 0.0
    elif income_type == "gross" and gross_monthly_income is not None:
        _validate_nonnegative("gross monthly income", gross_monthly_income)
        conservative_gross_income = gross_monthly_income
        estimated_take_home_income = conservative_gross_income * take_home_rate

    required_monthly_expenses = 0.0
    seen_field_ids = set()
    for item in [*expenses, *obligations]:
        amount = item.get("amount", 0.0)
        _validate_nonnegative(f"amount for {item.get('name', 'expense')}", amount)
        field_id = item.get("field_id")
        if field_id:
            if field_id in seen_field_ids:
                raise ValueError(f"canonical expense was entered more than once: {field_id}")
            seen_field_ids.add(field_id)
        required_monthly_expenses += amount
    suggested_savings_target = calculate_suggested_savings_goal(conservative_gross_income)
    if savings_goal is not None:
        _validate_nonnegative("savings goal", savings_goal)
    selected_savings_target = suggested_savings_target if savings_goal is None else savings_goal
    remaining_before_savings = estimated_take_home_income - required_monthly_expenses
    remaining_after_suggested_savings = remaining_before_savings - selected_savings_target
    obligations_ratio = calculate_monthly_obligation_ratio(required_monthly_expenses, estimated_take_home_income)
    planned_allocation_ratio = calculate_monthly_obligation_ratio(
        required_monthly_expenses + selected_savings_target,
        estimated_take_home_income,
    )

    debt_payments = calculate_debt_payments(expenses, obligations)
    debt_information_complete = bool(context.get("debt_information_complete", False))
    dti_gross_income = gross_monthly_income if gross_monthly_income is not None else conservative_gross_income
    gross_income_is_estimated = income_type == "take-home" and gross_monthly_income is None
    dti = calculate_dti(debt_payments, dti_gross_income, debt_information_complete)
    benchmark_results = analyze_expenses(expenses, obligations, context, estimated_take_home_income)
    pressure_items = identify_budget_pressure_items(expenses, obligations, benchmark_results, estimated_take_home_income)
    assessment = assess_financial_state(
        remaining_before_savings,
        estimated_take_home_income,
        remaining_after_suggested_savings,
    )
    recommendations = generate_recommendations(remaining_after_suggested_savings, pressure_items)

    return {
        "conservative_monthly_gross_income": conservative_gross_income,
        "estimated_monthly_take_home_income": estimated_take_home_income,
        "required_monthly_expenses": required_monthly_expenses,
        "remaining_before_savings": remaining_before_savings,
        "suggested_savings_target": suggested_savings_target,
        "selected_savings_target": selected_savings_target,
        "remaining_after_suggested_savings": remaining_after_suggested_savings,
        "obligations_ratio": obligations_ratio,
        "planned_allocation_ratio": planned_allocation_ratio,
        "debt_payments": debt_payments,
        "dti": dti,
        "dti_available": dti is not None,
        "dti_is_estimated": gross_income_is_estimated,
        "assessment": assessment,
        "benchmark_results": benchmark_results,
        "pressure_items": pressure_items,
        "recommendations": recommendations,
        "income_explanation": get_income_explanation(paycheck_amount, pay_frequency),
        "average_monthly_gross_income": estimate["average_monthly_gross_income"],
        "average_monthly_take_home_income": estimate["average_monthly_take_home_income"],
        "take_home_rate": take_home_rate,
        # Compatibility aliases. Each now follows the corrected hierarchy.
        "budget_income": estimated_take_home_income,
        "current_monthly_obligations": required_monthly_expenses,
        "suggested_future_plan_obligations": required_monthly_expenses + selected_savings_target,
        "safe_to_spend": remaining_after_suggested_savings,
        "monthly_shortfall": max(-remaining_before_savings, 0.0),
        "estimated_gross_monthly_income": conservative_gross_income,
        "estimated_take_home_monthly_income": estimated_take_home_income,
        "suggested_savings_goal": selected_savings_target,
        "conservative_monthly_income": conservative_gross_income,
        "average_monthly_income": estimate["average_monthly_gross_income"],
        "dti_label": "Estimated DTI" if gross_income_is_estimated else "Debt-to-income ratio",
    }


def calculate_scenario(
    plan: Dict,
    reductions: Optional[Dict[str, float]] = None,
    added_take_home_income: float = 0.0,
    savings_target: Optional[float] = None,
) -> Dict[str, float]:
    """Calculate a temporary scenario without changing the original plan inputs."""
    reductions = reductions or {}
    for name, value in reductions.items():
        _validate_nonnegative(f"scenario reduction for {name}", value)
    _validate_nonnegative("added take-home income", added_take_home_income)
    if savings_target is not None:
        _validate_nonnegative("scenario savings target", savings_target)
    total_reduction = sum(reductions.values())
    scenario_take_home = plan["estimated_monthly_take_home_income"] + added_take_home_income
    scenario_required_expenses = max(0.0, plan["required_monthly_expenses"] - total_reduction)
    scenario_savings = plan["suggested_savings_target"] if savings_target is None else savings_target
    remaining_before = scenario_take_home - scenario_required_expenses
    remaining_after = remaining_before - scenario_savings
    return {
        "estimated_take_home_income": scenario_take_home,
        "required_monthly_expenses": scenario_required_expenses,
        "savings_target": scenario_savings,
        "remaining_before_savings": remaining_before,
        "remaining_after_suggested_savings": remaining_after,
    }
