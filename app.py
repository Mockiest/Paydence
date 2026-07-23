from pathlib import Path
from typing import Dict, List, Optional, Tuple

import streamlit as st

import financial_engine
from field_catalog import AMBIGUOUS_LEGACY_FIELDS, FIELDS_BY_SECTION, LEGACY_FIELD_MAP, make_expense


st.set_page_config(page_title="Paydence Planner", page_icon=":material/account_balance_wallet:", layout="wide")
st.html(Path("styles.css"))

st.session_state.setdefault("plan_inputs", None)

STATES: Tuple[Tuple[str, str], ...] = (
    ("AL", "Alabama"), ("AK", "Alaska"), ("AZ", "Arizona"), ("AR", "Arkansas"), ("CA", "California"), ("CO", "Colorado"), ("CT", "Connecticut"), ("DE", "Delaware"), ("DC", "District of Columbia"), ("FL", "Florida"), ("GA", "Georgia"), ("HI", "Hawaii"), ("ID", "Idaho"), ("IL", "Illinois"), ("IN", "Indiana"), ("IA", "Iowa"), ("KS", "Kansas"), ("KY", "Kentucky"), ("LA", "Louisiana"), ("ME", "Maine"), ("MD", "Maryland"), ("MA", "Massachusetts"), ("MI", "Michigan"), ("MN", "Minnesota"), ("MS", "Mississippi"), ("MO", "Missouri"), ("MT", "Montana"), ("NE", "Nebraska"), ("NV", "Nevada"), ("NH", "New Hampshire"), ("NJ", "New Jersey"), ("NM", "New Mexico"), ("NY", "New York"), ("NC", "North Carolina"), ("ND", "North Dakota"), ("OH", "Ohio"), ("OK", "Oklahoma"), ("OR", "Oregon"), ("PA", "Pennsylvania"), ("RI", "Rhode Island"), ("SC", "South Carolina"), ("SD", "South Dakota"), ("TN", "Tennessee"), ("TX", "Texas"), ("UT", "Utah"), ("VT", "Vermont"), ("VA", "Virginia"), ("WA", "Washington"), ("WV", "West Virginia"), ("WI", "Wisconsin"), ("WY", "Wyoming"), ("", "Prefer not to say"),
)
STATE_LABELS = [label for _code, label in STATES]
STATE_CODES = {label: code for code, label in STATES}


def money_input(label: str, key: str, validation_errors: List[str], *, help: Optional[str] = None) -> Optional[float]:
    """One blank-first, currency-aware input used by every monetary field."""
    raw = st.text_input(label, key=key, placeholder="$0.00", help=help)
    parsed = financial_engine.parse_amount_input(raw)
    if raw.strip() and parsed is None:
        validation_errors.append(label)
    return parsed


def money_or_zero(value: Optional[float]) -> float:
    return 0.0 if value is None else value


def parse_custom_obligations(raw_text: str) -> Tuple[List[Dict], List[str]]:
    obligations, invalid_lines = [], []
    canonical_names = {field["display_name"].lower() for fields in FIELDS_BY_SECTION.values() for field in fields}
    reserved_names = canonical_names | {name.lower() for name in LEGACY_FIELD_MAP} | {name.lower() for name in AMBIGUOUS_LEGACY_FIELDS}
    for line in raw_text.splitlines():
        if not line.strip():
            continue
        try:
            name, amount_text = [part.strip() for part in line.split("|", maxsplit=1)]
        except ValueError:
            invalid_lines.append(line)
            continue
        amount = financial_engine.parse_amount_input(amount_text)
        if not name or amount is None or name.lower() in reserved_names:
            invalid_lines.append(line)
            continue
        category, is_debt, is_essential = financial_engine.classify_custom_obligation(name)
        obligations.append({"name": name, "category": category, "amount": amount, "is_debt": is_debt, "is_essential": is_essential, "is_adjustable": False, "benchmark_key": ""})
    return obligations, invalid_lines


def step_markup(results_ready: bool) -> str:
    result_class = "is-active" if results_ready else ""
    complete_class = "is-complete" if results_ready else "is-active"
    return f"""
    <nav class="planner-steps" aria-label="Planner steps">
      <span class="planner-step {complete_class}"><b>1</b>Income</span>
      <span class="planner-step {complete_class}"><b>2</b>Expenses</span>
      <span class="planner-step {complete_class}"><b>3</b>Context</span>
      <span class="planner-step {result_class}"><b>4</b>Results</span>
    </nav>
    """


def render_comparison(result: Dict) -> None:
    amount = financial_engine.format_currency(result["amount"])
    if result["normalized"] is None:
        normalized = "Not applicable"
    elif result.get("benchmark_unit") in {"per_line", "per_vehicle", "per_person"}:
        unit_label = {"per_line": "per line", "per_vehicle": "per vehicle", "per_person": "per person"}[result["benchmark_unit"]]
        normalized = f"{financial_engine.format_currency(result['normalized'])} {unit_label}"
    else:
        normalized = amount
    st.write(f"**{result['name']}** — you entered {amount}. {result['label']}.")
    st.caption(f"Comparison amount: {normalized} · {result['comparison_level']} · {result['confidence']} confidence" + (f" · {result['benchmark_year']}" if result.get("benchmark_year") else ""))
    if result["comparison_available"]:
        st.caption(f"Benchmark: {financial_engine.format_currency(result['benchmark_amount'])} ({result['benchmark_unit']}). {result['benchmark']['notes']}")
    else:
        st.caption(result["comparison_note"] or "No reliable comparison is available.")
    if result.get("old_benchmark"):
        st.warning("This comparison uses data more than three years old.", icon=":material/schedule:")


st.html("""
<header class="planner-header"><div><div class="planner-kicker">A focused planning tool by Paydence</div><div class="planner-name">Paydence <strong>Planner</strong></div><p class="planner-tagline">See where your paycheck goes before the month gets away from you.</p></div><div class="planner-mark" aria-hidden="true"></div></header>
""")
st.html(step_markup(bool(st.session_state.plan_inputs)))

validation_errors: List[str] = []
with st.container(key="form-workspace"):
    with st.form("planner_form", border=False):
        st.subheader("1. Income")
        st.caption("Amounts start blank. Enter dollars with optional commas or a dollar sign; blanks become $0 only when you build a plan.")
        pay_frequency = st.selectbox("Pay frequency", ["Weekly", "Biweekly", "Twice monthly", "Monthly"])
        frequency_map = {"Weekly": "1", "Biweekly": "2", "Twice monthly": "3", "Monthly": "4"}
        paycheck_amount = money_input("Paycheck amount", "income_paycheck_amount", validation_errors)
        income_type_label = st.segmented_control("Is this amount gross or take-home?", ["Gross pay before taxes", "Take-home pay after deductions"], default="Gross pay before taxes")

        st.subheader("2. Expenses")
        st.caption("Each recurring cost is collected once. A payment can participate in both the budget and DTI without being entered twice.")
        entered_amounts: Dict[str, Optional[float]] = {}
        for section, fields in FIELDS_BY_SECTION.items():
            with st.expander(section, expanded=section == "Housing", icon=":material/payments:"):
                for field in fields:
                    entered_amounts[field["field_id"]] = money_input(field["display_name"], f"amount_{field['field_id']}", validation_errors)
                if section == "Housing":
                    rent_includes_utilities = st.checkbox("My rent amount includes utilities", value=False, help="Census gross-rent comparisons include certain utilities. Leave unchecked when rent and utilities are entered separately.")
                if section == "Debt payments":
                    debt_information_complete = st.checkbox("I included all required monthly loan and credit payments", value=True, help="Leave unchecked if any required loan or credit payment is unknown.")

        st.caption("Custom obligations are kept separate so they are never merged with a canonical bill automatically.")
        custom_obligation_text = st.text_area("Custom obligations", placeholder="Name | monthly amount\nUnion dues | $40")

        st.subheader("3. Household and location context")
        selected_state_label = st.selectbox("What U.S. state do you live in?", STATE_LABELS, index=None, placeholder="Select a state or Prefer not to say")
        st.caption("Your state helps Paydence compare certain costs such as rent, electricity, and auto insurance. Not every expense has a reliable state-level benchmark.")
        expense_share = st.segmented_control("Are the expenses you entered your personal share or the full household total?", ["My personal share", "Full household total"], default="My personal share")
        with st.container(horizontal=True, key="context-fields"):
            household_size = st.number_input("Household size", min_value=1, max_value=10, value=1, step=1)
            insured_vehicles = st.number_input("Insured vehicles", min_value=0, max_value=10, value=0, step=1)
            phone_lines = st.number_input("Phone lines", min_value=0, max_value=10, value=0, step=1)
        mobile_phone_amount = money_or_zero(entered_amounts.get("mobile_phone"))
        phone_service_confirmed = True
        if phone_lines == 0 and mobile_phone_amount > 0:
            phone_service_confirmed = st.checkbox("I confirm this mobile-phone amount includes device financing, internet, or another non-line service.", value=False)
            st.info("We will not calculate a cost per line while phone lines are 0.", icon=":material/info:")
        submitted = st.form_submit_button("Build my plan", type="primary", icon=":material/arrow_forward:")

if submitted:
    if validation_errors:
        st.error("Check these money amounts: " + ", ".join(validation_errors) + ". Use values such as $500, 1,250, or 500.00.")
    elif selected_state_label is None:
        st.error("Select your state or choose Prefer not to say to continue.")
    elif money_or_zero(entered_amounts["rent"]) > 0 and money_or_zero(entered_amounts["mortgage_payment"]) > 0:
        st.error("Enter either Rent or Mortgage payment, not both. This prevents housing from being counted twice.")
    elif not phone_service_confirmed:
        st.error("Confirm the non-line service in the mobile-phone amount, or change the number of phone lines.")
    else:
        obligations, invalid_lines = parse_custom_obligations(custom_obligation_text)
        if invalid_lines:
            st.error("Check custom obligations written as `Name | monthly amount`: " + "; ".join(invalid_lines))
        else:
            expenses = [make_expense(field_id, money_or_zero(entered_amounts[field_id])) for field_id in entered_amounts]
            st.session_state.plan_inputs = {
                "paycheck_amount": money_or_zero(paycheck_amount), "pay_frequency": frequency_map[pay_frequency],
                "income_type": "gross" if income_type_label.startswith("Gross") else "take-home", "take_home_monthly_income": None, "gross_monthly_income": None,
                "expenses": expenses, "obligations": obligations, "savings_goal": None,
                "context": {"household_size": household_size, "insured_vehicles": insured_vehicles, "phone_lines": phone_lines,
                            "expense_share": "personal_share" if expense_share == "My personal share" else "household_total",
                            "state_code": STATE_CODES[selected_state_label], "rent_includes_utilities": rent_includes_utilities,
                            "debt_information_complete": debt_information_complete},
            }

if st.session_state.plan_inputs:
    plan = financial_engine.build_plan(**st.session_state.plan_inputs)
    status_color = {"Comfortable": "green", "Stable": "blue", "Tight": "orange", "Breaking even": "orange", "Deficit": "red"}
    st.header("Your result")
    with st.container(key="result-verdict"):
        st.badge(plan["assessment"]["level"], color=status_color[plan["assessment"]["level"]])
        st.subheader(plan["assessment"]["headline"])
        st.write(plan["assessment"]["explanation"])

    st.header("Monthly snapshot")
    view = st.segmented_control("Plan view", ["Per month", "Per paycheck"], default="Per month", key="plan_view")
    divisor = 1.0 if view == "Per month" else financial_engine.get_paychecks_per_month(st.session_state.plan_inputs["pay_frequency"])
    period_label = "Monthly" if view == "Per month" else "Per-paycheck"
    with st.container(key="monthly-snapshot-card"):
        with st.container(horizontal=True, key="snapshot-metrics"):
            st.metric(f"{period_label} take-home", financial_engine.format_currency(plan["estimated_monthly_take_home_income"] / divisor), border=True)
            st.metric("Required expenses", financial_engine.format_currency(plan["required_monthly_expenses"] / divisor), border=True)
            st.metric("Left before savings", financial_engine.format_currency(plan["remaining_before_savings"] / divisor), border=True)
            st.metric("Suggested savings", financial_engine.format_currency(plan["suggested_savings_target"] / divisor), border=True)
            st.metric("Left after savings", financial_engine.format_currency(plan["remaining_after_suggested_savings"] / divisor), border=True)
        st.caption("Every visible canonical expense is included once in required expenses. Paycheck view does not change the plan.")

    st.header("How your expenses compare")
    comparisons = plan["benchmark_results"]
    meaningful = [item for item in comparisons if item["comparison_available"]]
    adjustable_elevated = [item for item in meaningful if item.get("percent_over", 0) > 0.15 and item.get("field_id") and any(expense.get("field_id") == item["field_id"] and expense.get("is_adjustable") for expense in st.session_state.plan_inputs["expenses"])]
    featured, seen = [], set()
    for item in sorted([*meaningful, *adjustable_elevated], key=lambda row: row["concern_score"], reverse=True):
        if item["name"] not in seen and len(featured) < 3:
            featured.append(item)
            seen.add(item["name"])
    if featured:
        for item in featured:
            with st.container(border=True):
                render_comparison(item)
    else:
        st.info("No directly comparable expenses are ready yet. We still use income burden and adjustability to identify pressure.", icon=":material/info:")
    with st.expander("Full comparison list", icon=":material/compare_arrows:"):
        for item in comparisons:
            render_comparison(item)

    st.header("What stands out")
    with st.container(key="pressure-card"):
        for item in plan["pressure_items"]:
            st.write(f"**{item['name']}** is {financial_engine.format_currency(item['amount'])} ({item['burden'] * 100:.0f}% of take-home).")

    st.header("Your next move")
    with st.container(key="next-move-card"):
        for recommendation in plan["recommendations"]:
            st.write(f"- {recommendation}")

    st.header("Try a change")
    with st.container(key="scenario-workspace"):
        st.caption("These blank optional amounts default to $0; the current plan is never changed.")
        originals = {item["name"]: item["amount"] for item in st.session_state.plan_inputs["expenses"]}
        scenario_errors: List[str] = []
        adjustable_names = [item["name"] for item in st.session_state.plan_inputs["expenses"] if item.get("is_adjustable") and item["amount"] > 0]
        selected_expense = st.selectbox("Expense to reduce", ["No selected expense", *adjustable_names])
        reduction = money_input("Monthly reduction", "scenario_reduction", scenario_errors)
        added_take_home = money_input("Additional monthly take-home income", "scenario_income", scenario_errors)
        savings_override = money_input("Override suggested savings target", "scenario_savings", scenario_errors, help="Leave blank to keep the suggested target.")
        if scenario_errors:
            st.caption("Enter valid scenario amounts to see a scenario result.")
        else:
            reduction_value = min(money_or_zero(reduction), originals.get(selected_expense, 0.0))
            scenario = financial_engine.calculate_scenario(plan, reductions={selected_expense: reduction_value}, added_take_home_income=money_or_zero(added_take_home), savings_target=savings_override)
            if scenario["remaining_after_suggested_savings"] >= 0:
                st.success(f"With these changes, you would have {financial_engine.format_currency(scenario['remaining_after_suggested_savings'])} left each month.", icon=":material/check_circle:")
            else:
                st.warning(f"With these changes, the plan would still be {financial_engine.format_currency(-scenario['remaining_after_suggested_savings'])} short each month.", icon=":material/warning:")

    st.header("How we calculated this")
    with st.expander("Calculation details", icon=":material/calculate:"):
        st.write(f"Debt-to-income payments: {financial_engine.format_currency(plan['debt_payments'])}")
        st.write(f"{plan['dti_label']}: {plan['dti'] * 100:.1f}%" if plan["dti_available"] else "Debt-to-income ratio unavailable")
        st.caption("Mortgage and vehicle-loan payments are counted once in expenses and also classified as debt for DTI. Rent, insurance, and medical expenses are not DTI debt.")
    with st.expander("Benchmark sources and disclaimers", icon=":material/source:"):
        for item in meaningful:
            benchmark = item["benchmark"]
            st.write(f"- {item['name']}: {benchmark['source']} ({benchmark['year']}) — {benchmark['source_url']}")
        st.caption("Paydence reads reviewed local benchmark files and does not send your financial inputs to sources. It provides educational planning estimates, not financial, lending, tax, investment, or legal advice.")

st.html("""<footer class="planner-footer"><a href="https://paydence.framer.website/" target="_blank" rel="noreferrer">Back to Paydence ↗</a><span> · Paydence Planner is a focused planning tool, not financial advice.</span></footer>""")
