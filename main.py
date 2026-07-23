from financial_engine import (
    build_plan,
    calculate_monthly_income,
    classify_custom_obligation,
    classify_standard_expense,
    format_currency,
    get_conservative_monthly_income,
    get_income_explanation,
    get_paychecks_per_month,
    parse_amount_input,
)


def get_valid_number(prompt):
    """Ask for a non-negative number and keep asking until the user enters a valid value."""
    while True:
        raw_value = input(prompt).strip()
        if raw_value == "":
            print("Please enter a number.")
            continue

        try:
            value = float(raw_value)
        except ValueError:
            print("Please enter a valid number.")
            continue

        if value < 0:
            print("Please enter a non-negative number.")
            continue

        return value


def get_pay_frequency():
    """Ask the user how often they are paid."""
    while True:
        print("How often are you paid?")
        print("1. Weekly")
        print("2. Biweekly")
        print("3. Twice monthly")
        print("4. Monthly")

        choice = input("Enter 1, 2, 3, or 4: ").strip()

        if choice in {"1", "2", "3", "4"}:
            return choice

        print("Please choose a valid option.")




def collect_bills():
    """Collect monthly bills one at a time until the user is done."""
    expense_names = [
        "rent or mortgage",
        "utilities",
        "groceries",
        "transportation",
        "insurance",
        "debt payments",
        "internet",
        "phone",
        "subscriptions",
        "entertainment",
    ]

    print("\nFor any bill or expense you do not have, enter 0 or NA. The program will record that expense as $0 and move to the next question.")
    print("Enter your monthly bills and expenses. Type 0 or NA for items you do not have.")

    expenses = []
    for name in expense_names:
        while True:
            raw_value = input(f"{name.title()}: ").strip()
            amount = parse_amount_input(raw_value)

            if amount is None:
                print("Please enter a valid amount, 0, or NA.")
                continue

            category, is_debt, is_essential = classify_standard_expense(name)
            expenses.append({"name": name, "category": category, "amount": amount, "is_debt": is_debt, "is_essential": is_essential})
            break

    return expenses


def collect_custom_obligations():
    """Collect custom obligations that are not in the standard checklist."""
    obligations = []
    print("\nAll Other Obligations")
    print("This section is for anything not already listed, such as child support, alimony, taxes, memberships, payment plans, family support, medical debt, or other recurring obligations.")

    while True:
        name = input("Enter another obligation name, or type DONE to finish: ").strip()
        if name == "":
            print("Please enter a name or type DONE to finish.")
            continue

        if name.lower() == "done":
            break

        while True:
            raw_value = input(f"Monthly amount for {name}: ").strip()
            amount = parse_amount_input(raw_value)

            if amount is None:
                print("Please enter a valid amount, 0, or NA.")
                continue

            category, is_debt, is_essential = classify_custom_obligation(name)
            obligations.append({"name": name, "category": category, "amount": amount, "is_debt": is_debt, "is_essential": is_essential})
            break

    return obligations


def show_summary(paycheck_amount, frequency, expenses, savings_goal, obligations):
    """Show a clear summary of income, expenses, and spending guidance."""
    plan = build_plan(
        paycheck_amount=paycheck_amount,
        pay_frequency=frequency,
        income_type="take-home",
        take_home_monthly_income=None,
        gross_monthly_income=None,
        expenses=expenses,
        obligations=obligations,
        savings_goal=savings_goal,
        context={"debt_information_complete": True},
    )
    paychecks_per_month = get_paychecks_per_month(frequency)
    amount_to_set_aside_each_paycheck = plan["selected_savings_target"] / paychecks_per_month
    remaining_each_paycheck = plan["remaining_after_suggested_savings"] / paychecks_per_month

    print("\n==== Paydence Planner Summary ====")
    print(f"Paycheck amount: {format_currency(paycheck_amount)}")
    print(f"Estimated monthly take-home income: {format_currency(plan['estimated_monthly_take_home_income'])}")
    print(f"Required monthly expenses: {format_currency(plan['required_monthly_expenses'])}")
    print(f"Suggested monthly savings goal: {format_currency(plan['selected_savings_target'])}")
    print(f"Left before savings: {format_currency(plan['remaining_before_savings'])}")
    print(f"Left after savings: {format_currency(plan['remaining_after_suggested_savings'])}")
    print(f"Amount to reserve per paycheck: {format_currency(amount_to_set_aside_each_paycheck)}")
    print(f"Remaining after savings per paycheck: {format_currency(remaining_each_paycheck)}")

    print("\nIncome explanation:")
    print(get_income_explanation(paycheck_amount, frequency))

    print("\nAssessment:")
    print(f"- Rating: {plan['assessment']['level']}")
    print(f"- Headline: {plan['assessment']['headline']}")
    print("- Explanation:")
    print(plan["assessment"]["explanation"])

    if plan["remaining_before_savings"] < 0:
        print("\nYour required expenses exceed estimated take-home income.")
    elif plan["remaining_after_suggested_savings"] < 0:
        print("\nThe optional savings target would create a monthly shortfall.")


def main():
    """Run the main budgeting flow."""
    print("Welcome to Paydence Planner!")
    print("This tool helps you estimate how much to save and spend from each paycheck.\n")

    paycheck_amount = get_valid_number("Enter your paycheck amount: ")
    frequency = get_pay_frequency()
    expenses = collect_bills()
    obligations = collect_custom_obligations()
    savings_goal = get_valid_number("Enter your monthly savings goal: ")

    show_summary(paycheck_amount, frequency, expenses, savings_goal, obligations)


if __name__ == "__main__":
    main()
