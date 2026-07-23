import json
import unittest
from pathlib import Path

from financial_engine import build_plan

results = {}

# Run regression tests
suite = unittest.defaultTestLoader.loadTestsFromName('tests')
runner = unittest.TextTestRunner(verbosity=2)
test_result = runner.run(suite)
results['tests'] = {
    'tests_run': test_result.testsRun,
    'failures': len(test_result.failures),
    'errors': len(test_result.errors),
    'was_successful': test_result.wasSuccessful(),
}

# Run a sample scenario through the shared engine
plan = build_plan(
    paycheck_amount=2500,
    pay_frequency='2',
    income_type='take-home',
    take_home_monthly_income=3000,
    gross_monthly_income=5000,
    expenses=[
        {'name': 'Rent or mortgage', 'category': 'housing', 'amount': 1400, 'is_debt': False, 'is_essential': True},
        {'name': 'Utilities', 'category': 'utilities', 'amount': 220, 'is_debt': False, 'is_essential': True},
        {'name': 'Groceries', 'category': 'groceries', 'amount': 600, 'is_debt': False, 'is_essential': True},
        {'name': 'Transportation', 'category': 'transportation', 'amount': 250, 'is_debt': False, 'is_essential': True},
        {'name': 'Insurance', 'category': 'insurance', 'amount': 180, 'is_debt': False, 'is_essential': True},
        {'name': 'Debt payments', 'category': 'debt', 'amount': 300, 'is_debt': True, 'is_essential': True},
        {'name': 'Internet', 'category': 'internet', 'amount': 70, 'is_debt': False, 'is_essential': True},
        {'name': 'Phone', 'category': 'phone', 'amount': 120, 'is_debt': False, 'is_essential': True},
        {'name': 'Subscriptions', 'category': 'subscriptions', 'amount': 90, 'is_debt': False, 'is_essential': True},
        {'name': 'Entertainment', 'category': 'entertainment', 'amount': 140, 'is_debt': False, 'is_essential': True},
    ],
    obligations=[{'name': 'Student loan', 'category': 'custom obligation', 'amount': 180, 'is_debt': True, 'is_essential': False}],
    savings_goal=400,
    context={'household_size': 1},
)
results['scenario'] = {
    'assessment_level': plan['assessment']['level'],
    'headline': plan['assessment']['headline'],
    'safe_to_spend': plan['safe_to_spend'],
    'monthly_shortfall': plan['monthly_shortfall'],
    'obligations_ratio': plan['obligations_ratio'],
    'dti': plan['dti'],
    'benchmark_results': [
        {'name': item['name'], 'label': item['label'], 'concern_score': item['concern_score'], 'confidence': item['confidence']}
        for item in plan['benchmark_results'][:5]
    ],
    'recommendations': plan['recommendations'],
}

Path('verification_results.json').write_text(json.dumps(results, indent=2), encoding='utf-8')
