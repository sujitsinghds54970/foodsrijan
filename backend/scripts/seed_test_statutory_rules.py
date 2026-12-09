"""Seed illustrative statutory rules for local payroll testing only."""
from __future__ import annotations

import argparse
from datetime import date
from decimal import Decimal

from sqlalchemy import func

from app.database import SessionLocal
from app.models.payroll.models import StatutoryRule


LOCAL_TEST_PT_SLABS = [
    {"min_salary": "10000.01", "max_salary": None, "amount": "200.00"}
]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", required=True, help="State name for the test rule")
    parser.add_argument(
        "--effective-date",
        type=date.fromisoformat,
        default=date.today(),
        help="Effective date in YYYY-MM-DD format (default: today)",
    )
    args = parser.parse_args()
    state = args.state.strip()
    if len(state) < 2:
        parser.error("--state must contain at least two characters")

    with SessionLocal() as db:
        existing = (
            db.query(StatutoryRule)
            .filter(
                func.lower(StatutoryRule.state) == state.lower(),
                StatutoryRule.effective_date == args.effective_date,
            )
            .first()
        )
        if existing:
            print(f"Rule already exists for {state} on {args.effective_date}; unchanged.")
            return

        db.add(
            StatutoryRule(
                state=state,
                effective_date=args.effective_date,
                pf_employee_rate=Decimal("0.12"),
                pf_employer_rate=Decimal("0.12"),
                pf_wage_ceiling=Decimal("15000"),
                esi_employee_rate=Decimal("0.0075"),
                esi_employer_rate=Decimal("0.0325"),
                esi_wage_ceiling=Decimal("21000"),
                pt_slabs=LOCAL_TEST_PT_SLABS,
                tds_rate=Decimal("0"),
                allowance_wage_cap_ratio=Decimal("0.5"),
                regular_hours_per_day=Decimal("8"),
                monthly_divisor_days=Decimal("26"),
                overtime_multiplier=Decimal("2"),
                gratuity_accrual_rate=Decimal("0.0481"),
            )
        )
        db.commit()
        print(
            f"Seeded illustrative LOCAL TEST rules for {state} "
            f"effective {args.effective_date}; verify statutory values before real payroll."
        )


if __name__ == "__main__":
    main()
