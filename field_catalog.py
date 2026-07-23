"""Canonical input definitions and safe legacy-plan migration helpers."""

from __future__ import annotations

from collections import Counter
from typing import Dict, Iterable, List, Tuple


CANONICAL_FIELDS: Tuple[Dict, ...] = (
    # Housing
    {"field_id": "rent", "display_name": "Rent", "section": "Housing", "category": "rent", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": "rent"},
    {"field_id": "mortgage_payment", "display_name": "Mortgage payment", "section": "Housing", "category": "mortgage", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": "owner_cost"},
    {"field_id": "electricity", "display_name": "Electricity", "section": "Housing", "category": "electricity", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": "electricity"},
    {"field_id": "water_sewer", "display_name": "Water and sewer", "section": "Housing", "category": "water_sewer", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "heating_fuel", "display_name": "Natural gas or heating fuel", "section": "Housing", "category": "heating_fuel", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "internet", "display_name": "Internet", "section": "Housing", "category": "internet", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "property_taxes", "display_name": "Property taxes (if not in mortgage)", "section": "Housing", "category": "property_taxes", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": "owner_cost"},
    {"field_id": "home_insurance", "display_name": "Homeowners or renters insurance", "section": "Housing", "category": "home_insurance", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "hoa_fees", "display_name": "HOA fees", "section": "Housing", "category": "hoa_fees", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "home_maintenance", "display_name": "Home maintenance", "section": "Housing", "category": "home_maintenance", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    # Transportation
    {"field_id": "vehicle_loan_payment", "display_name": "Vehicle loan payment", "section": "Transportation", "category": "vehicle_loan", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": "vehicle_payment"},
    {"field_id": "auto_insurance", "display_name": "Auto insurance", "section": "Transportation", "category": "auto_insurance", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": "auto_insurance"},
    {"field_id": "fuel", "display_name": "Fuel", "section": "Transportation", "category": "fuel", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "vehicle_maintenance", "display_name": "Vehicle maintenance and repairs", "section": "Transportation", "category": "vehicle_maintenance", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "parking_tolls", "display_name": "Parking and tolls", "section": "Transportation", "category": "parking_tolls", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "public_transportation", "display_name": "Public transportation", "section": "Transportation", "category": "public_transportation", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "rideshare_taxi", "display_name": "Rideshare or taxi expenses", "section": "Transportation", "category": "rideshare_taxi", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    # Living
    {"field_id": "groceries", "display_name": "Groceries", "section": "Living expenses", "category": "groceries", "is_debt": False, "is_essential": True, "is_adjustable": True, "benchmark_key": "groceries"},
    {"field_id": "dining_takeout", "display_name": "Dining and takeout", "section": "Living expenses", "category": "dining_takeout", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    {"field_id": "mobile_phone", "display_name": "Mobile phone", "section": "Living expenses", "category": "mobile_phone", "is_debt": False, "is_essential": True, "is_adjustable": True, "benchmark_key": "phone"},
    {"field_id": "subscriptions", "display_name": "Subscriptions", "section": "Living expenses", "category": "subscriptions", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    {"field_id": "entertainment", "display_name": "Entertainment", "section": "Living expenses", "category": "entertainment", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    {"field_id": "clothing", "display_name": "Clothing", "section": "Living expenses", "category": "clothing", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    {"field_id": "personal_care", "display_name": "Personal care", "section": "Living expenses", "category": "personal_care", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    {"field_id": "childcare", "display_name": "Childcare", "section": "Living expenses", "category": "childcare", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "healthcare_premiums", "display_name": "Healthcare premiums", "section": "Living expenses", "category": "healthcare_premiums", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "medical_expenses", "display_name": "Out-of-pocket medical expenses", "section": "Living expenses", "category": "medical_expenses", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "pet_expenses", "display_name": "Pet expenses", "section": "Living expenses", "category": "pet_expenses", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
    # Debt: the vehicle loan and mortgage deliberately appear only in their expense sections.
    {"field_id": "credit_card_minimums", "display_name": "Credit-card minimum payments", "section": "Debt payments", "category": "credit_card", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "student_loan_payments", "display_name": "Student-loan payments", "section": "Debt payments", "category": "student_loan", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "personal_loan_payments", "display_name": "Personal-loan payments", "section": "Debt payments", "category": "personal_loan", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "medical_debt_payments", "display_name": "Medical-debt payments", "section": "Debt payments", "category": "medical_debt", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "other_required_debt", "display_name": "Other required debt payments", "section": "Debt payments", "category": "other_debt", "is_debt": True, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    # Other obligations
    {"field_id": "child_support", "display_name": "Child support", "section": "Other obligations", "category": "child_support", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "alimony", "display_name": "Alimony", "section": "Other obligations", "category": "alimony", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "tax_payment_plans", "display_name": "Tax payment plans", "section": "Other obligations", "category": "tax_payment_plans", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "family_support", "display_name": "Family support", "section": "Other obligations", "category": "family_support", "is_debt": False, "is_essential": True, "is_adjustable": False, "benchmark_key": ""},
    {"field_id": "memberships", "display_name": "Memberships", "section": "Other obligations", "category": "memberships", "is_debt": False, "is_essential": False, "is_adjustable": True, "benchmark_key": ""},
)

FIELDS_BY_ID = {field["field_id"]: field for field in CANONICAL_FIELDS}
FIELDS_BY_SECTION: Dict[str, Tuple[Dict, ...]] = {
    section: tuple(field for field in CANONICAL_FIELDS if field["section"] == section)
    for section in ("Housing", "Transportation", "Living expenses", "Debt payments", "Other obligations")
}

# Values with one clear meaning can migrate automatically. The old combined housing field stays
# unresolved: deciding whether it was rent or a mortgage cannot be inferred safely.
LEGACY_FIELD_MAP = {
    "Electricity": "electricity", "Water": "water_sewer", "Internet": "internet",
    "Car payment": "vehicle_loan_payment", "Auto loan": "vehicle_loan_payment",
    "Fuel": "fuel", "Auto insurance": "auto_insurance", "Maintenance": "vehicle_maintenance",
    "Public transportation": "public_transportation", "Groceries": "groceries", "Phone": "mobile_phone",
    "Subscriptions": "subscriptions", "Entertainment": "entertainment", "Medical": "medical_expenses",
    "Childcare": "childcare", "Credit-card minimums": "credit_card_minimums",
    "Student loans": "student_loan_payments", "Personal loans": "personal_loan_payments",
    "Medical debt payments": "medical_debt_payments", "Other debt": "other_required_debt",
}
AMBIGUOUS_LEGACY_FIELDS = {"Rent or mortgage"}


def make_expense(field_id: str, amount: float) -> Dict:
    field = FIELDS_BY_ID[field_id]
    return {**field, "name": field["display_name"], "amount": amount}


def audit_field_catalog(fields: Iterable[Dict] = CANONICAL_FIELDS) -> List[str]:
    """Return all catalog integrity failures; an empty list is a valid catalog."""
    rows = list(fields)
    failures = []
    for key in ("field_id", "display_name", "category"):
        duplicates = [item for item, count in Counter(row[key] for row in rows).items() if count > 1]
        if duplicates:
            failures.append(f"Duplicate {key}: {', '.join(duplicates)}")
    for row in rows:
        if row["category"] in {"mortgage", "vehicle_loan", "credit_card", "student_loan", "personal_loan", "medical_debt", "other_debt"} and not row["is_debt"]:
            failures.append(f"Debt category omitted from DTI: {row['field_id']}")
        if row["is_debt"] and row["category"] not in {"mortgage", "vehicle_loan", "credit_card", "student_loan", "personal_loan", "medical_debt", "other_debt"}:
            failures.append(f"Non-debt category included in DTI: {row['field_id']}")
    return failures


def migrate_legacy_expenses(expenses: Iterable[Dict]) -> Tuple[List[Dict], List[str]]:
    """Map safe legacy labels once and explicitly flag values that need user review."""
    migrated, notices = [], []
    seen = set()
    for item in expenses:
        name = item.get("name", "")
        amount = item.get("amount", 0.0)
        if name in AMBIGUOUS_LEGACY_FIELDS:
            notices.append("Review the legacy 'Rent or mortgage' amount and enter it once as Rent or Mortgage payment.")
            continue
        field_id = LEGACY_FIELD_MAP.get(name)
        if not field_id:
            notices.append(f"Review legacy field: {name}.")
            continue
        if field_id in seen:
            notices.append(f"Review duplicate legacy values mapped to {FIELDS_BY_ID[field_id]['display_name']}; they were not summed.")
            continue
        seen.add(field_id)
        migrated.append(make_expense(field_id, amount))
    return migrated, notices
