from datetime import date, datetime, timedelta
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.services.payroll import PayrollCalculator
from app.models.payroll.models import PayrollRun, PayrollRunStatus


def _salary(*, basic="15000", hra="0", allowances="0", pf=True, esi=True):
    return SimpleNamespace(
        basic_salary=Decimal(basic),
        hra=Decimal(hra),
        other_allowances=Decimal(allowances),
        pf_applicable=pf,
        esi_applicable=esi,
        pt_state="Maharashtra",
    )


def _rules(**overrides):
    values = {
        "state": "Maharashtra",
        "pf_employee_rate": Decimal("0.12"),
        "pf_employer_rate": Decimal("0.12"),
        "pf_wage_ceiling": Decimal("15000"),
        "esi_employee_rate": Decimal("0.0075"),
        "esi_employer_rate": Decimal("0.0325"),
        "esi_wage_ceiling": Decimal("21000"),
        "pt_slabs": [],
        "tds_rate": Decimal("0"),
        "allowance_wage_cap_ratio": Decimal("0.5"),
        "regular_hours_per_day": Decimal("8"),
        "monthly_divisor_days": Decimal("26"),
        "overtime_multiplier": Decimal("2"),
        "gratuity_accrual_rate": Decimal("0.0481"),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _attendance(hours, *, day=date(2026, 10, 1), review_status="valid", record_id=1):
    clock_in = datetime.combine(day, datetime.min.time())
    return SimpleNamespace(
        id=record_id,
        work_date=day,
        clock_in=clock_in,
        clock_out=clock_in + timedelta(hours=hours),
        review_status=review_status,
    )


def test_overtime_and_employee_cost_math_for_15000_basic_and_ten_hours():
    result = PayrollCalculator.calculate_from_records(
        _salary(),
        [_attendance(18)],
        _rules(),
    )

    assert result.overtime_hours == Decimal("10.00")
    assert result.overtime_rate == (
        Decimal("15000") / Decimal("26") / Decimal("8") * Decimal("2")
    )
    assert result.overtime_amount == Decimal("1442.31")
    assert result.total_gross == Decimal("16442.31")
    assert result.employee_pf == Decimal("1800.00")
    assert result.employee_esi == Decimal("123.32")
    assert result.total_deductions == Decimal("1923.32")
    assert result.net_pay == Decimal("14518.99")
    assert result.employer_pf == Decimal("1800.00")
    assert result.employer_esi == Decimal("534.38")
    assert result.gratuity_accrual == Decimal("721.50")
    assert result.total_ctc == Decimal("19498.19")


@pytest.mark.parametrize(
    ("salary", "employee_esi", "employer_esi"),
    [
        ("20000", Decimal("150.00"), Decimal("650.00")),
        ("22000", Decimal("0.00"), Decimal("0.00")),
    ],
)
def test_esi_wage_ceiling(salary, employee_esi, employer_esi):
    result = PayrollCalculator.calculate_from_records(
        _salary(basic=salary),
        [],
        _rules(),
    )

    assert result.employee_esi == employee_esi
    assert result.employer_esi == employer_esi


def test_fifty_percent_allowance_rule_reclassifies_excess_for_pf():
    result = PayrollCalculator.calculate_from_records(
        _salary(basic="10000", hra="5000", allowances="15000"),
        [],
        _rules(),
    )

    assert result.fixed_wages == Decimal("30000.00")
    assert result.statutory_basic == Decimal("15000.00")
    assert result.pf_wage == Decimal("15000.00")
    assert result.employee_pf == Decimal("1800.00")


def test_pt_uses_state_slabs_and_flagged_attendance_is_excluded():
    result = PayrollCalculator.calculate_from_records(
        _salary(basic="12000"),
        [
            _attendance(10),
            _attendance(12, day=date(2026, 10, 2), review_status="flagged", record_id=2),
        ],
        _rules(pt_slabs=[{"min_salary": 10000, "max_salary": None, "amount": 200}]),
    )

    assert result.overtime_hours == Decimal("2.00")
    assert result.professional_tax == Decimal("200.00")


def test_payroll_run_status_labels_match_the_existing_database_enum():
    assert PayrollRun.__table__.c.status.type.enums == [
        status.value for status in PayrollRunStatus
    ]
