import unittest
from unittest.mock import patch

import benchmark_engine
from benchmark_engine import analyze_expenses, find_best_benchmark, normalize_value
from field_catalog import CANONICAL_FIELDS, audit_field_catalog, make_expense, migrate_legacy_expenses
from financial_engine import build_plan, parse_amount_input


def plan_with(expenses, context=None):
    return build_plan(5000, "4", "gross", None, None, expenses, [], None, {"debt_information_complete": True, **(context or {})})


class InputAndBenchmarkTests(unittest.TestCase):
    def test_zero_phone_lines_with_zero_expense_is_not_applicable(self):
        result = analyze_expenses([make_expense("mobile_phone", 0)], [], {"phone_lines": 0}, 3000)[0]
        self.assertIsNone(result["normalized"])
        self.assertIn("Not applicable", result["comparison_note"])

    def test_zero_phone_lines_with_positive_expense_requires_confirmation(self):
        result = analyze_expenses([make_expense("mobile_phone", 40)], [], {"phone_lines": 0}, 3000)[0]
        self.assertFalse(result["comparison_available"])
        self.assertIn("device financing", result["comparison_note"])

    def test_blank_and_currency_money_inputs(self):
        self.assertIsNone(parse_amount_input(""))
        self.assertEqual(parse_amount_input("$1,250.50"), 1250.50)
        self.assertEqual(parse_amount_input("500"), 500.0)

    def test_invalid_and_negative_money_inputs_are_rejected(self):
        self.assertIsNone(parse_amount_input("$12,3"))
        self.assertIsNone(parse_amount_input("-1"))
        with self.assertRaises(ValueError):
            plan_with([make_expense("rent", -1)])

    def test_field_catalog_has_no_duplicates_or_dti_misclassification(self):
        self.assertEqual(audit_field_catalog(), [])
        self.assertEqual(len({field["field_id"] for field in CANONICAL_FIELDS}), len(CANONICAL_FIELDS))

    def test_vehicle_payment_and_auto_insurance_exist_once(self):
        vehicle = [field for field in CANONICAL_FIELDS if field["category"] == "vehicle_loan"]
        insurance = [field for field in CANONICAL_FIELDS if field["category"] == "auto_insurance"]
        self.assertEqual(len(vehicle), 1)
        self.assertEqual(len(insurance), 1)

    def test_mortgage_once_and_vehicle_loan_once_but_both_are_dti_debt(self):
        expenses = [make_expense("mortgage_payment", 1500), make_expense("vehicle_loan_payment", 400), make_expense("rent", 0)]
        plan = plan_with(expenses)
        self.assertEqual(plan["required_monthly_expenses"], 1900)
        self.assertEqual(plan["debt_payments"], 1900)

    def test_rent_and_medical_expense_are_not_dti_debt(self):
        plan = plan_with([make_expense("rent", 1000), make_expense("medical_expenses", 100), make_expense("medical_debt_payments", 50)])
        self.assertEqual(plan["required_monthly_expenses"], 1150)
        self.assertEqual(plan["debt_payments"], 50)

    def test_duplicate_canonical_field_is_rejected(self):
        with self.assertRaises(ValueError):
            plan_with([make_expense("vehicle_loan_payment", 300), make_expense("vehicle_loan_payment", 300)])

    def test_personal_share_rent_is_not_directly_compared(self):
        result = analyze_expenses([make_expense("rent", 900)], [], {"expense_share": "personal_share", "rent_includes_utilities": True}, 3000)[0]
        self.assertFalse(result["comparison_available"])

    def test_full_household_rent_compares_when_utilities_are_included(self):
        result = analyze_expenses([make_expense("rent", 1600)], [], {"expense_share": "household_total", "rent_includes_utilities": True}, 3000)[0]
        self.assertTrue(result["comparison_available"])

    def test_state_record_wins_before_national_and_missing_state_falls_back(self):
        records = [
            {"category": "electricity", "state": None, "geography_type": "national", "year": 2024, "monthly_value": 144, "unit": "household", "source": "Official", "source_url": "https://example.gov", "confidence": "moderate"},
            {"category": "electricity", "state": "NC", "geography_type": "state", "year": 2024, "monthly_value": 130, "unit": "household", "source": "Official", "source_url": "https://example.gov", "confidence": "high"},
        ]
        self.assertEqual(find_best_benchmark(records, "electricity", {"state_code": "NC"})["monthly_value"], 130)
        self.assertEqual(find_best_benchmark(records, "electricity", {"state_code": "WY"})["monthly_value"], 144)

    def test_prefer_not_to_say_uses_national_fallback(self):
        result = analyze_expenses([make_expense("electricity", 150)], [], {"state_code": None}, 3000)[0]
        self.assertEqual(result["comparison_level"], "National benchmark")

    def test_phone_and_vehicle_normalization_and_no_division_by_zero(self):
        self.assertEqual(normalize_value(180, "per_line", {"phone_lines": 3}), 60)
        self.assertEqual(normalize_value(300, "per_vehicle", {"insured_vehicles": 3}), 100)
        self.assertIsNone(normalize_value(180, "per_line", {"phone_lines": 0}))
        self.assertIsNone(normalize_value(300, "per_vehicle", {"insured_vehicles": 0}))

    def test_benchmark_year_and_old_warning_are_exposed(self):
        result = analyze_expenses([make_expense("auto_insurance", 100)], [], {"insured_vehicles": 1}, 3000)[0]
        self.assertEqual(result["benchmark_year"], 2022)
        self.assertTrue(result["old_benchmark"])

    def test_missing_benchmark_does_not_create_fake_value(self):
        result = analyze_expenses([make_expense("pet_expenses", 80)], [], {}, 3000)[0]
        self.assertFalse(result["comparison_available"])
        self.assertEqual(result["benchmark_amount"], 0.0)

    def test_visible_canonical_amounts_sum_exactly_once(self):
        expenses = [make_expense("rent", 1000), make_expense("auto_insurance", 120), make_expense("groceries", 500), make_expense("credit_card_minimums", 80)]
        plan = plan_with(expenses)
        self.assertEqual(plan["required_monthly_expenses"], sum(item["amount"] for item in expenses))

    def test_ambiguous_legacy_housing_is_not_summed_or_silently_migrated(self):
        migrated, notices = migrate_legacy_expenses([{"name": "Rent or mortgage", "amount": 1000}, {"name": "Auto loan", "amount": 300}, {"name": "Car payment", "amount": 300}])
        self.assertEqual(len(migrated), 1)
        self.assertTrue(any("Rent or mortgage" in notice for notice in notices))
        self.assertTrue(any("duplicate" in notice for notice in notices))

    def test_malformed_local_benchmark_file_fails_safely(self):
        with patch.object(benchmark_engine, "BENCHMARKS_PATH", benchmark_engine.DATA_DIR / "not-a-file.json"):
            self.assertEqual(benchmark_engine.load_benchmarks(), [])


if __name__ == "__main__":
    unittest.main()
