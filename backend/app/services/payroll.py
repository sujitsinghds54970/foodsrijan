from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Iterable

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.attendance import ManagedAttendanceRecord
from app.models.payroll.models import SalaryStructure, StatutoryRule


_CENT = Decimal("0.01")
_ZERO = Decimal("0")


def _decimal(value: object, field_name: str) -> Decimal:
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} must be a valid decimal number") from exc
    if not result.is_finite():
        raise ValueError(f"{field_name} must be finite")
    return result


def _money(value: Decimal) -> Decimal:
    return value.quantize(_CENT, rounding=ROUND_HALF_UP)


def _nonnegative(value: object, field_name: str) -> Decimal:
    result = _decimal(value, field_name)
    if result < _ZERO:
        raise ValueError(f"{field_name} cannot be negative")
    return result


def _rate(value: object, field_name: str) -> Decimal:
    result = _nonnegative(value, field_name)
    if result > Decimal("1"):
        raise ValueError(f"{field_name} must be a fraction between zero and one")
    return result


@dataclass(frozen=True)
class PayrollCalculation:
    overtime_hours: Decimal
    overtime_rate: Decimal
    overtime_amount: Decimal
    fixed_wages: Decimal
    statutory_basic: Decimal
    pf_wage: Decimal
    total_gross: Decimal
    total_deductions: Decimal
    net_pay: Decimal
    employee_pf: Decimal
    employee_esi: Decimal
    professional_tax: Decimal
    tds: Decimal
    advance_deduction: Decimal
    employer_pf: Decimal
    employer_esi: Decimal
    gratuity_accrual: Decimal
    total_ctc: Decimal
    earnings: dict[str, Decimal]
    deductions: dict[str, Decimal]
    calculation_rules: dict[str, dict[str, object]]


class PayrollCalculator:
    """Calculates monthly payroll using effective-dated, database-configured rules."""

    def __init__(self, db: Session):
        self.db = db

    def calculate(
        self,
        structure: SalaryStructure,
        period_start: date,
        period_end: date,
        *,
        incentive: Decimal | int | str = _ZERO,
        tips: Decimal | int | str = _ZERO,
        advance_deduction: Decimal | int | str = _ZERO,
    ) -> PayrollCalculation:
        if period_end <= period_start:
            raise ValueError("period_end must be later than period_start")

        rules = (
            self.db.query(StatutoryRule)
            .filter(
                func.lower(StatutoryRule.state) == structure.pt_state.strip().lower(),
                StatutoryRule.effective_date < period_end,
            )
            .order_by(StatutoryRule.effective_date.desc(), StatutoryRule.id.desc())
            .first()
        )
        if rules is None:
            raise ValueError(
                f"No statutory rule is configured for state {structure.pt_state!r} "
                f"before {period_end.isoformat()}"
            )

        attendance = (
            self.db.query(ManagedAttendanceRecord)
            .filter(
                ManagedAttendanceRecord.company_id == structure.company_id,
                ManagedAttendanceRecord.staff_id == structure.user_id,
                ManagedAttendanceRecord.work_date >= period_start,
                ManagedAttendanceRecord.work_date < period_end,
                ManagedAttendanceRecord.review_status == "valid",
                ManagedAttendanceRecord.clock_out.is_not(None),
            )
            .order_by(ManagedAttendanceRecord.work_date, ManagedAttendanceRecord.id)
            .all()
        )
        return self.calculate_from_records(
            structure,
            attendance,
            rules,
            incentive=incentive,
            tips=tips,
            advance_deduction=advance_deduction,
        )

    @staticmethod
    def calculate_from_records(
        structure: SalaryStructure,
        attendance: Iterable[ManagedAttendanceRecord],
        rules: StatutoryRule,
        *,
        incentive: Decimal | int | str = _ZERO,
        tips: Decimal | int | str = _ZERO,
        advance_deduction: Decimal | int | str = _ZERO,
    ) -> PayrollCalculation:
        if structure.pt_state.strip().lower() != rules.state.strip().lower():
            raise ValueError("Salary structure state does not match the statutory rule state")

        basic = _nonnegative(structure.basic_salary, "basic_salary")
        hra = _nonnegative(structure.hra, "hra")
        other_allowances = _nonnegative(structure.other_allowances, "other_allowances")
        incentive_amount = _nonnegative(incentive, "incentive")
        tips_amount = _nonnegative(tips, "tips")
        advance_amount = _nonnegative(advance_deduction, "advance_deduction")

        regular_hours = _nonnegative(rules.regular_hours_per_day, "regular_hours_per_day")
        divisor_days = _nonnegative(rules.monthly_divisor_days, "monthly_divisor_days")
        overtime_multiplier = _nonnegative(rules.overtime_multiplier, "overtime_multiplier")
        if regular_hours == _ZERO or divisor_days == _ZERO:
            raise ValueError("Overtime divisor and normal hours must be greater than zero")

        overtime_hours = PayrollCalculator._overtime_hours(attendance, regular_hours)
        fixed_wages = basic + hra + other_allowances
        overtime_rate = fixed_wages / divisor_days / regular_hours * overtime_multiplier
        overtime_amount = _money(overtime_hours * overtime_rate)

        allowance_ratio = _rate(rules.allowance_wage_cap_ratio, "allowance_wage_cap_ratio")
        total_allowances = hra + other_allowances
        allowance_excess = max(_ZERO, total_allowances - fixed_wages * allowance_ratio)
        statutory_basic = basic + allowance_excess
        pf_ceiling = (
            _nonnegative(rules.pf_wage_ceiling, "pf_wage_ceiling")
            if rules.pf_wage_ceiling is not None
            else None
        )
        pf_wage = min(statutory_basic, pf_ceiling) if pf_ceiling is not None else statutory_basic

        gross = _money(fixed_wages + overtime_amount + incentive_amount + tips_amount)
        esi_ceiling = _nonnegative(rules.esi_wage_ceiling, "esi_wage_ceiling")
        esi_eligible = bool(structure.esi_applicable) and gross <= esi_ceiling
        esi_wage = gross if esi_eligible else _ZERO

        employee_pf = (
            _money(pf_wage * _rate(rules.pf_employee_rate, "pf_employee_rate"))
            if structure.pf_applicable
            else _ZERO
        )
        employer_pf = (
            _money(pf_wage * _rate(rules.pf_employer_rate, "pf_employer_rate"))
            if structure.pf_applicable
            else _ZERO
        )
        employee_esi = (
            _money(esi_wage * _rate(rules.esi_employee_rate, "esi_employee_rate"))
            if esi_eligible
            else _ZERO
        )
        employer_esi = (
            _money(esi_wage * _rate(rules.esi_employer_rate, "esi_employer_rate"))
            if esi_eligible
            else _ZERO
        )
        professional_tax = PayrollCalculator._professional_tax(gross, rules.pt_slabs)
        tds = _money(gross * _rate(rules.tds_rate, "tds_rate"))
        gratuity_accrual = _money(
            statutory_basic * _rate(rules.gratuity_accrual_rate, "gratuity_accrual_rate")
        )

        deductions = {
            "pf": employee_pf,
            "esi": employee_esi,
            "pt": professional_tax,
            "tds": tds,
            "advance": _money(advance_amount),
        }
        pf_rate = _rate(rules.pf_employee_rate, "pf_employee_rate")
        esi_rate = _rate(rules.esi_employee_rate, "esi_employee_rate")
        tds_rate = _rate(rules.tds_rate, "tds_rate")
        calculation_rules = {
            "pf": {
                "applicable": bool(structure.pf_applicable),
                "wage": str(pf_wage),
                "employee_rate": str(pf_rate),
                "wage_ceiling": str(pf_ceiling) if pf_ceiling is not None else None,
                "allowance_wage_cap_ratio": str(allowance_ratio),
            },
            "esi": {
                "applicable": esi_eligible,
                "wage": str(esi_wage),
                "employee_rate": str(esi_rate),
                "wage_ceiling": str(esi_ceiling),
            },
            "pt": {"gross": str(gross), "slabs": rules.pt_slabs},
            "tds": {"gross": str(gross), "rate": str(tds_rate)},
            "advance": {"deduction": str(_money(advance_amount))},
        }
        total_deductions = _money(sum(deductions.values(), _ZERO))
        total_ctc = _money(gross + employer_pf + employer_esi + gratuity_accrual)

        earnings = {
            "basic": _money(basic),
            "hra": _money(hra),
            "allowance": _money(other_allowances),
            "overtime": overtime_amount,
            "incentive": _money(incentive_amount),
            "tips": _money(tips_amount),
        }
        return PayrollCalculation(
            overtime_hours=overtime_hours,
            overtime_rate=overtime_rate,
            overtime_amount=overtime_amount,
            fixed_wages=_money(fixed_wages),
            statutory_basic=_money(statutory_basic),
            pf_wage=_money(pf_wage),
            total_gross=gross,
            total_deductions=total_deductions,
            net_pay=_money(gross - total_deductions),
            employee_pf=employee_pf,
            employee_esi=employee_esi,
            professional_tax=professional_tax,
            tds=tds,
            advance_deduction=_money(advance_amount),
            employer_pf=employer_pf,
            employer_esi=employer_esi,
            gratuity_accrual=gratuity_accrual,
            total_ctc=total_ctc,
            earnings=earnings,
            deductions=deductions,
            calculation_rules=calculation_rules,
        )

    @staticmethod
    def _overtime_hours(
        attendance: Iterable[ManagedAttendanceRecord],
        regular_hours_per_day: Decimal,
    ) -> Decimal:
        worked_by_day: dict[date, Decimal] = {}
        for record in attendance:
            if record.review_status != "valid" or record.clock_out is None:
                continue
            if record.clock_out < record.clock_in:
                raise ValueError(f"Attendance record {record.id} clocks out before clock-in")
            elapsed_seconds = Decimal(str((record.clock_out - record.clock_in).total_seconds()))
            worked_by_day[record.work_date] = elapsed_seconds / Decimal("3600")
        total_overtime = sum(
            (max(hours - regular_hours_per_day, _ZERO) for hours in worked_by_day.values()),
            _ZERO,
        )
        return total_overtime.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)

    @staticmethod
    def _professional_tax(gross: Decimal, slabs: object) -> Decimal:
        if not isinstance(slabs, list):
            raise ValueError("pt_slabs must be a JSON array")

        applicable: list[tuple[Decimal, Decimal]] = []
        for index, slab in enumerate(slabs):
            if not isinstance(slab, dict) or "min_salary" not in slab or "amount" not in slab:
                raise ValueError(f"Professional-tax slab {index} must define min_salary and amount")
            minimum = _nonnegative(slab["min_salary"], f"pt_slabs[{index}].min_salary")
            amount = _nonnegative(slab["amount"], f"pt_slabs[{index}].amount")
            maximum = slab.get("max_salary")
            if maximum is not None:
                upper_bound = _nonnegative(maximum, f"pt_slabs[{index}].max_salary")
                if upper_bound <= minimum:
                    raise ValueError(f"Professional-tax slab {index} max_salary must exceed min_salary")
                if gross >= upper_bound:
                    continue
            if gross >= minimum:
                applicable.append((minimum, amount))

        if not applicable:
            return _ZERO
        return _money(max(applicable, key=lambda slab: slab[0])[1])
