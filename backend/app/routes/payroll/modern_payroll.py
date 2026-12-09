from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, DailyEntry, User
from app.models.analytics import DailyAnalyticsSnapshot
from app.models.payroll.models import (
    PayrollRun,
    PayrollRunStatus,
    Payslip,
    PayslipDeduction,
    PayslipEarning,
    SalaryStructure,
)
from app.services.payroll import PayrollCalculator
from app.utils.guards import (
    CompanyCeoContext,
    OutletManagerContext,
    company_ceo_context,
    outlet_manager_context,
)


router = APIRouter(tags=["Payroll Foundation"])

_ZERO = Decimal("0.00")


class SalaryStructurePayload(BaseModel):
    basic_salary: Decimal = Field(ge=0)
    hra: Decimal = Field(default=Decimal("0"), ge=0)
    other_allowances: Decimal = Field(default=Decimal("0"), ge=0)
    pf_applicable: bool = True
    esi_applicable: bool = True
    pt_state: str | None = Field(default=None, min_length=2, max_length=64)


class PayrollRunPayload(BaseModel):
    month: int = Field(ge=1, le=12)
    year: int = Field(ge=2000, le=2200)


def _period(month: int | None, year: int | None) -> tuple[int, int, date, date]:
    today = date.today()
    selected_month = month or today.month
    selected_year = year or today.year
    start = date(selected_year, selected_month, 1)
    if selected_month == 12:
        end = date(selected_year + 1, 1, 1)
    else:
        end = date(selected_year, selected_month + 1, 1)
    return selected_month, selected_year, start, end


def _staff_for_outlet(db: Session, context: OutletManagerContext) -> list[User]:
    return (
        db.query(User)
        .filter(
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
        .order_by(User.display_name, User.username)
        .all()
    )


def _money(value: object) -> float:
    return float(value or _ZERO)


def _revenue_by_outlet(
    db: Session,
    company_id: int,
    outlet_ids: list[int],
    period_start: date,
    period_end: date,
) -> tuple[dict[int, Decimal], dict[int, str]]:
    if not outlet_ids:
        return {}, {}

    snapshot_rows = (
        db.query(
            DailyAnalyticsSnapshot.branch_id,
            func.sum(DailyAnalyticsSnapshot.total_revenue),
        )
        .join(Branch, Branch.id == DailyAnalyticsSnapshot.branch_id)
        .filter(
            Branch.company_id == company_id,
            DailyAnalyticsSnapshot.branch_id.in_(outlet_ids),
            DailyAnalyticsSnapshot.date >= period_start,
            DailyAnalyticsSnapshot.date < period_end,
        )
        .group_by(DailyAnalyticsSnapshot.branch_id)
        .all()
    )
    revenue = {
        int(outlet_id): Decimal(str(amount or 0))
        for outlet_id, amount in snapshot_rows
    }
    sources = {outlet_id: "daily_analytics_snapshots" for outlet_id in revenue}

    missing_outlets = [outlet_id for outlet_id in outlet_ids if outlet_id not in revenue]
    if missing_outlets:
        start_datetime = datetime.combine(period_start, datetime.min.time())
        end_datetime = datetime.combine(period_end, datetime.min.time())
        entry_rows = (
            db.query(DailyEntry.branch_id, func.sum(DailyEntry.total_amount))
            .join(Branch, Branch.id == DailyEntry.branch_id)
            .filter(
                Branch.company_id == company_id,
                DailyEntry.branch_id.in_(missing_outlets),
                DailyEntry.entry_date >= start_datetime,
                DailyEntry.entry_date < end_datetime,
            )
            .group_by(DailyEntry.branch_id)
            .all()
        )
        for outlet_id, amount in entry_rows:
            revenue[int(outlet_id)] = Decimal(str(amount or 0))
            sources[int(outlet_id)] = "daily_entries"
    return revenue, sources


def _labor_cost_outlets(
    db: Session,
    company_id: int,
    outlets: list[Branch],
    month: int,
    year: int,
    period_start: date,
    period_end: date,
) -> dict[str, object]:
    outlet_ids = [outlet.id for outlet in outlets]
    revenue, revenue_sources = _revenue_by_outlet(
        db, company_id, outlet_ids, period_start, period_end
    )
    runs = (
        db.query(PayrollRun)
        .filter(
            PayrollRun.company_id == company_id,
            PayrollRun.branch_id.in_(outlet_ids),
            PayrollRun.month == month,
            PayrollRun.year == year,
        )
        .order_by(PayrollRun.id.desc())
        .all()
    )
    latest_run_by_outlet: dict[int, PayrollRun] = {}
    for run in runs:
        if run.branch_id not in latest_run_by_outlet:
            latest_run_by_outlet[run.branch_id] = run

    rows = []
    for outlet in outlets:
        run = latest_run_by_outlet.get(outlet.id)
        total_ctc = _ZERO
        payslips = []
        if run:
            payslips = (
                db.query(Payslip, User)
                .join(User, User.id == Payslip.user_id)
                .filter(
                    Payslip.payroll_run_id == run.id,
                    User.company_id == company_id,
                    func.coalesce(User.outlet_id, User.branch_id) == outlet.id,
                )
                .order_by(User.display_name, User.username)
                .all()
            )
            total_ctc = sum(
                (Decimal(str(payslip.total_ctc or 0)) for payslip, _ in payslips),
                _ZERO,
            )

        outlet_revenue = revenue.get(outlet.id)
        percent = (
            round(float(total_ctc / outlet_revenue * 100), 2)
            if run and outlet_revenue and outlet_revenue > 0
            else None
        )
        rows.append(
            {
                "outlet_id": outlet.id,
                "outlet_name": outlet.name,
                "payroll_run_id": run.id if run else None,
                "payroll_status": (
                    getattr(run.status, "value", run.status) if run else None
                ),
                "total_ctc": _money(total_ctc),
                "total_gross": _money(
                    sum(
                        (Decimal(str(item.total_gross or 0)) for item, _ in payslips),
                        _ZERO,
                    )
                ),
                "total_net_pay": _money(
                    sum(
                        (Decimal(str(item.net_pay or 0)) for item, _ in payslips),
                        _ZERO,
                    )
                ),
                "revenue": _money(outlet_revenue) if outlet_revenue is not None else None,
                "revenue_source": revenue_sources.get(outlet.id),
                "labor_cost_percent": percent,
                "staff": [
                    {
                        "user_id": user.id,
                        "employee_code": user.employee_code,
                        "name": user.display_name or user.username,
                        "total_gross": _money(payslip.total_gross),
                        "net_pay": _money(payslip.net_pay),
                        "total_ctc": _money(payslip.total_ctc),
                    }
                    for payslip, user in payslips
                ],
            }
        )

    total_ctc = sum((Decimal(str(row["total_ctc"])) for row in rows), _ZERO)
    available_revenue = sum(
        (
            Decimal(str(row["revenue"]))
            for row in rows
            if row["revenue"] is not None
        ),
        _ZERO,
    )
    revenue_coverage = sum(row["revenue"] is not None for row in rows)
    payroll_coverage = sum(row["payroll_run_id"] is not None for row in rows)
    company_percent = (
        round(float(total_ctc / available_revenue * 100), 2)
        if (
            available_revenue > 0
            and revenue_coverage == len(rows)
            and payroll_coverage == len(rows)
            and rows
        )
        else None
    )
    return {
        "month": month,
        "year": year,
        "total_ctc": _money(total_ctc),
        "revenue": _money(available_revenue) if revenue_coverage else None,
        "labor_cost_percent": company_percent,
        "revenue_coverage": {"available_outlets": revenue_coverage, "total_outlets": len(rows)},
        "payroll_coverage": {"available_outlets": payroll_coverage, "total_outlets": len(rows)},
        "outlets": rows,
    }


@router.get("/manager/payroll/salary-structures")
def list_manager_salary_structures(
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = _staff_for_outlet(db, context)
    structures = {
        row.user_id: row
        for row in db.query(SalaryStructure)
        .filter(
            SalaryStructure.company_id == context.company_id,
            SalaryStructure.user_id.in_([user.id for user in staff] or [-1]),
        )
        .all()
    }
    return {
        "items": [
            {
                "user_id": user.id,
                "employee_code": user.employee_code,
                "name": user.display_name or user.username,
                "basic_salary": _money(
                    structures[user.id].basic_salary
                    if user.id in structures
                    else user.monthly_salary
                ),
                "hra": _money(structures[user.id].hra if user.id in structures else 0),
                "other_allowances": _money(
                    structures[user.id].other_allowances if user.id in structures else 0
                ),
                "pf_applicable": (
                    structures[user.id].pf_applicable if user.id in structures else True
                ),
                "esi_applicable": (
                    structures[user.id].esi_applicable if user.id in structures else True
                ),
                "pt_state": (
                    structures[user.id].pt_state
                    if user.id in structures
                    else context.outlet.state
                ),
                "configured": user.id in structures,
            }
            for user in staff
        ]
    }


@router.put("/manager/payroll/staff/{staff_user_id}/salary-structure")
def upsert_manager_salary_structure(
    staff_user_id: int,
    payload: SalaryStructurePayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    staff = (
        db.query(User)
        .filter(
            User.id == staff_user_id,
            User.company_id == context.company_id,
            User.is_staff.is_(True),
            User.is_active.is_(True),
            User.is_deleted.is_(False),
            func.coalesce(User.outlet_id, User.branch_id) == context.outlet_id,
        )
        .first()
    )
    if staff is None:
        raise HTTPException(status_code=404, detail="Staff member not found in this outlet")

    pt_state = (payload.pt_state or context.outlet.state or "").strip()
    if len(pt_state) < 2:
        raise HTTPException(status_code=422, detail="A PT state is required for this salary structure")

    structure = (
        db.query(SalaryStructure)
        .filter(
            SalaryStructure.company_id == context.company_id,
            SalaryStructure.user_id == staff_user_id,
        )
        .first()
    )
    if structure is None:
        structure = SalaryStructure(
            company_id=context.company_id,
            user_id=staff_user_id,
            basic_salary=payload.basic_salary,
            pt_state=pt_state,
        )
        db.add(structure)

    structure.basic_salary = payload.basic_salary
    structure.hra = payload.hra
    structure.other_allowances = payload.other_allowances
    structure.pf_applicable = payload.pf_applicable
    structure.esi_applicable = payload.esi_applicable
    structure.pt_state = pt_state
    db.commit()
    db.refresh(structure)
    return {"message": "Salary structure saved", "user_id": staff_user_id}


@router.post("/manager/payroll/run", status_code=status.HTTP_201_CREATED)
def create_manager_payroll_run(
    payload: PayrollRunPayload,
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    existing = (
        db.query(PayrollRun)
        .filter(
            PayrollRun.company_id == context.company_id,
            PayrollRun.branch_id == context.outlet_id,
            PayrollRun.month == payload.month,
            PayrollRun.year == payload.year,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A payroll run already exists for this outlet and period",
        )

    staff = _staff_for_outlet(db, context)
    if not staff:
        raise HTTPException(status_code=409, detail="No active staff are assigned to this outlet")

    staff_ids = [user.id for user in staff]
    structures = {
        row.user_id: row
        for row in db.query(SalaryStructure)
        .filter(
            SalaryStructure.company_id == context.company_id,
            SalaryStructure.user_id.in_(staff_ids),
        )
        .all()
    }
    missing = [user for user in staff if user.id not in structures]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Configure salary structures for {len(missing)} staff member(s) before running payroll",
        )

    _, _, period_start, period_end = _period(payload.month, payload.year)
    run = PayrollRun(
        company_id=context.company_id,
        branch_id=context.outlet_id,
        month=payload.month,
        year=payload.year,
        status=PayrollRunStatus.DRAFT,
    )
    db.add(run)
    db.flush()

    total_gross = _ZERO
    total_deductions = _ZERO
    total_net = _ZERO
    total_ctc = _ZERO
    try:
        calculator = PayrollCalculator(db)
        for user in staff:
            structure = structures[user.id]
            calculation = calculator.calculate(structure, period_start, period_end)
            payslip = Payslip(
                payroll_run_id=run.id,
                user_id=user.id,
                total_gross=calculation.total_gross,
                total_deductions=calculation.total_deductions,
                net_pay=calculation.net_pay,
                employer_pf=calculation.employer_pf,
                employer_esi=calculation.employer_esi,
                gratuity_accrual=calculation.gratuity_accrual,
                total_ctc=calculation.total_ctc,
                status="pending",
            )
            db.add(payslip)
            db.flush()
            payslip.pdf_url = f"/api/staff/me/payslips/{payslip.id}/pdf"
            for earning_type, amount in calculation.earnings.items():
                db.add(
                    PayslipEarning(
                        payslip_id=payslip.id,
                        type=earning_type,
                        amount=amount,
                        source_reference=(
                            f"overtime_hours={calculation.overtime_hours}"
                            if earning_type == "overtime"
                            else None
                        ),
                    )
                )
            for deduction_type, amount in calculation.deductions.items():
                db.add(
                    PayslipDeduction(
                        payslip_id=payslip.id,
                        type=deduction_type,
                        amount=amount,
                        calculation_rule_applied=calculation.calculation_rules.get(
                            deduction_type,
                            {},
                        ),
                    )
                )
            total_gross += calculation.total_gross
            total_deductions += calculation.total_deductions
            total_net += calculation.net_pay
            total_ctc += calculation.total_ctc

        run.total_gross_pay = total_gross
        run.total_deductions = total_deductions
        run.total_net_pay = total_net
        db.commit()
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    db.refresh(run)
    return {
        "payroll_run": {
            "id": run.id,
            "company_id": run.company_id,
            "outlet_id": run.branch_id,
            "month": run.month,
            "year": run.year,
            "status": getattr(run.status, "value", run.status),
            "staff_count": len(staff),
            "total_gross": _money(total_gross),
            "total_deductions": _money(total_deductions),
            "total_net_pay": _money(total_net),
            "total_ctc": _money(total_ctc),
        }
    }


@router.get("/manager/payroll/labor-cost")
def get_manager_labor_cost(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2200),
    context: OutletManagerContext = Depends(outlet_manager_context),
    db: Session = Depends(get_db),
):
    month, year, period_start, period_end = _period(month, year)
    data = _labor_cost_outlets(
        db,
        context.company_id,
        [context.outlet],
        month,
        year,
        period_start,
        period_end,
    )
    return {**data, "outlet_id": context.outlet_id}


@router.get("/company-ceo/payroll/labor-cost")
def get_company_labor_cost(
    month: int | None = Query(default=None, ge=1, le=12),
    year: int | None = Query(default=None, ge=2000, le=2200),
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    month, year, period_start, period_end = _period(month, year)
    outlets = (
        db.query(Branch)
        .filter(Branch.company_id == context.company_id, Branch.is_deleted.is_(False))
        .order_by(Branch.name)
        .all()
    )
    return _labor_cost_outlets(
        db,
        context.company_id,
        outlets,
        month,
        year,
        period_start,
        period_end,
    )
