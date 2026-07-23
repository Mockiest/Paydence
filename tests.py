import unittest

from benchmark_engine import analyze_expenses
from financial_engine import (
    DEFAULT_SAFE_CUSHION,
    build_plan,
    calculate_scenario,
    format_currency,
)


def expense(name: str, amount: float, category: str = "other", is_debt: bool = False) -> dict:
    return {"name": name, "amount": amount, "category": category, "is_debt": is_debt, "is_essential": True}


class PaydenceTests(unittest.TestCase):
    def build_example_plan(self):
        return build_plan(
            paycheck_amount=459.0,
            pay_frequency="3",
            income_type="gross",
            take_home_monthly_income=None,
            gross_monthly_income=None,
            expenses=[expense("Rent or mortgage", 591.0, "housing"), expense("Entertainment", 56.0, "entertainment")],
            obligations=[],
            savings_goal=None,
            context={"debt_information_complete": True, "expense_share": "personal_share", "household_size": 1},
        )

    def test_gross_income_converts_to_take_home_before_budgeting(self):
        plan = self.build_example_plan()
        self.assertAlmostEqual(plan["conservative_monthly_gross_income"], 918.0)
        self.assertAlmostEqual(plan["estimated_monthly_take_home_income"], 716.04)

    def test_take_home_income_is_used_directly(self):
        plan = build_plan(1700, "2", "take-home", 3400.0, None, [], [], None, {"debt_information_complete": True})
        self.assertAlmostEqual(plan["estimated_monthly_take_home_income"], 3400.0)
        self.assertAlmostEqual(plan["conservative_monthly_gross_income"], 3400.0 / 0.78)

    def test_required_expenses_remain_separate_from_optional_savings(self):
        plan = self.build_example_plan()
        self.assertAlmostEqual(plan["required_monthly_expenses"], 647.0)
        self.assertAlmostEqual(plan["suggested_savings_target"], 91.8)
        self.assertAlmostEqual(plan["current_monthly_obligations"], 647.0)

    def test_positive_cushion_before_savings_can_be_negative_after_savings(self):
        plan = self.build_example_plan()
        self.assertAlmostEqual(plan["remaining_before_savings"], 69.04)
        self.assertAlmostEqual(plan["remaining_after_suggested_savings"], -22.76)

    def test_primary_status_is_based_on_required_expenses(self):
        plan = self.build_example_plan()
        self.assertEqual(plan["assessment"]["level"], "Tight")
        self.assertIn("full suggested savings", plan["assessment"]["explanation"])

    def test_deficit_status_when_required_expenses_exceed_take_home(self):
        plan = build_plan(300, "4", "gross", None, None, [expense("Rent or mortgage", 300, "housing")], [], None, {})
        self.assertEqual(plan["assessment"]["level"], "Deficit")
        self.assertLess(plan["remaining_before_savings"], 0)

    def test_obligations_ratio_excludes_suggested_savings(self):
        plan = self.build_example_plan()
        self.assertAlmostEqual(plan["obligations_ratio"], 647.0 / 716.04)

    def test_planned_allocation_includes_savings_separately(self):
        plan = self.build_example_plan()
        self.assertAlmostEqual(plan["planned_allocation_ratio"], (647.0 + 91.8) / 716.04)
        self.assertGreater(plan["planned_allocation_ratio"], 1.0)

    def test_dti_is_unavailable_when_debt_information_is_incomplete(self):
        plan = build_plan(1000, "4", "gross", None, None, [expense("Credit-card minimums", 100, "debt", True)], [], None, {})
        self.assertIsNone(plan["dti"])

    def test_true_zero_dti_requires_known_zero_debt_inputs(self):
        plan = build_plan(1000, "4", "gross", None, None, [], [], None, {"debt_information_complete": True})
        self.assertEqual(plan["dti"], 0.0)

    def test_scenario_controls_calculate_without_modifying_original_plan(self):
        plan = self.build_example_plan()
        scenario = calculate_scenario(plan, reductions={"Entertainment": 26.0}, added_take_home_income=0.0, savings_target=91.8)
        self.assertAlmostEqual(scenario["remaining_after_suggested_savings"], 3.24)
        self.assertAlmostEqual(plan["remaining_after_suggested_savings"], -22.76)

    def test_recommendations_use_valid_dollar_amounts(self):
        plan = self.build_example_plan()
        self.assertTrue(any(format_currency(22.76) in item for item in plan["recommendations"]))
        self.assertTrue(all("$" in item for item in plan["recommendations"][:2]))
        self.assertEqual(DEFAULT_SAFE_CUSHION, 100.0)

    def test_personal_share_rent_is_not_compared_to_household_median(self):
        rent = [{"name": "Rent", "amount": 900.0, "category": "rent", "benchmark_key": "rent"}]
        personal = analyze_expenses(rent, [], {"expense_share": "personal_share", "rent_includes_utilities": True}, 2000)
        household = analyze_expenses(rent, [], {"expense_share": "household_total", "rent_includes_utilities": True}, 2000)
        self.assertFalse(personal[0]["comparison_available"])
        self.assertIn("personal share", personal[0]["comparison_note"])
        self.assertTrue(household[0]["comparison_available"])
        self.assertEqual(household[0]["benchmark_year"], 2024)


if __name__ == "__main__":
    unittest.main()
