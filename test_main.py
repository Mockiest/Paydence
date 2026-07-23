import builtins
import unittest

import main


class PaydencePlannerTests(unittest.TestCase):
    def test_parse_amount_input_zero_and_na(self):
        self.assertEqual(main.parse_amount_input("0"), 0.0)
        self.assertEqual(main.parse_amount_input("NA"), 0.0)
        self.assertEqual(main.parse_amount_input("N/A"), 0.0)
        self.assertEqual(main.parse_amount_input("na"), 0.0)
        self.assertEqual(main.parse_amount_input("Na"), 0.0)

    def test_parse_amount_input_invalid_text(self):
        self.assertIsNone(main.parse_amount_input("abc"))

    def test_calculate_monthly_income(self):
        self.assertAlmostEqual(main.calculate_monthly_income(2000, "2"), 4333.333333333333)

    def test_income_explanation_mentions_biweekly_details(self):
        explanation = main.get_income_explanation(2000, "2")
        self.assertIn("26 paychecks per year", explanation)
        self.assertIn("3 paychecks", explanation)
        self.assertIn("safer monthly budgeting amount", explanation)

    def test_all_pay_frequencies_have_explanations(self):
        for frequency in ["1", "2", "3", "4"]:
            explanation = main.get_income_explanation(2000, frequency)
            self.assertTrue(explanation)

    def test_custom_obligation_parsing_with_done_caps(self):
        values = iter(["Child Support", "75", "dOnE"])
        original_input = builtins.input
        try:
            builtins.input = lambda prompt="": next(values)
            obligations = main.collect_custom_obligations()
        finally:
            builtins.input = original_input
        self.assertEqual(obligations[0]["name"], "Child Support")
        self.assertEqual(obligations[0]["amount"], 75.0)


if __name__ == "__main__":
    unittest.main()
