from __future__ import annotations

from io import BytesIO
from datetime import date, datetime, timedelta
from typing import Any, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, User
from app.models.attendance import ManagedAttendanceRecord
from app.models.ceo import CeoAuditLog
from app.models.hr import StaffAttendanceLog, StaffProfile, StaffRequest, StaffTask
from app.models.workforce import Task
from app.models.payroll.models import (
    AdvanceRequest,
    PayrollRun,
    PayrollTransaction,
    Payslip,
    PayslipDeduction,
    PayslipEarning,
)
from app.services.executive_metrics import ResolvedScope, envelope
from app.services.file_storage import save_upload
from app.services.outlet_service import emit, write_audit
from app.services.staff_service import get_staff_profile, serialize_staff, sync_staff_profile, update_staff
from app.utils.guards import StaffContext, staff_context


router = APIRouter(prefix="/staff", tags=["Staff Self Service"])


class StaffSelfUpdatePayload(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    display_name: str | None = Field(default=None, max_length=150)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, min_length=10, max_length=20)
    profile_photo_url: str | None = Field(default=None, max_length=2048)
    alternate_phone: str | None = Field(default=None, max_length=20)
    date_of_birth: date | None = None
    gender: str | None = Field(default=None, max_length=32)
    blood_group: str | None = Field(default=None, max_length=10)
    marital_status: str | None = Field(default=None, max_length=32)
    current_address: str | None = None
    permanent_address: str | None = None
    emergency_contact_name: str | None = Field(default=None, max_length=150)
    emergency_contact_phone: str | None = Field(default=None, max_length=20)
    emergency_contact_relation: str | None = Field(default=None, max_length=100)
    bank_account_name: str | None = Field(default=None, max_length=255)
    bank_account_number: str | None = None
    ifsc_code: str | None = None
    bank_name: str | None = Field(default=None, max_length=255)
    branch_name: str | None = Field(default=None, max_length=255)
    upi_id: str | None = None
    qualifications: list[Any] | None = None
    certifications: list[Any] | None = None
    experience_years: float | None = Field(default=None, ge=0)
    previous_employer: str | None = Field(default=None, max_length=255)
    skills: list[Any] | None = None
    shift_preference: str | None = Field(default=None, max_length=100)
    weekly_off_day: str | None = Field(default=None, max_length=20)
    staff_role: str | None = None
    salary_type: str | None = None
    monthly_salary: float | None = None
    daily_wage: float | None = None
    hourly_rate: float | None = None
    employment_type: str | None = None
    company_id: int | None = None
    outlet_id: int | None = None
    employee_code: str | None = None
    manager_id: int | None = None


class StaffRequestCreatePayload(BaseModel):
    type: str = Field(..., min_length=2, max_length=40)
    reason: str = Field(..., min_length=3, max_length=2000)


def _scope(context: StaffContext) -> ResolvedScope:
    return ResolvedScope(
        level="branch",
        company_ids=(context.company_id,),
        company_id=context.company_id,
        branch_id=context.outlet_id,
    )


def _envelope(
    data: Any,
    context: StaffContext,
    *,
    source_status: str = "complete",
    sources: list[str] | None = None,
    missing_sources: list[str] | None = None,
) -> dict[str, Any]:
    return envelope(
        data,
        _scope(context),
        source_status=source_status,
        sources=sources or ["users"],
        missing_sources=missing_sources or [],
        ttl_seconds=60,
    )


def _own_profile_or_404(db: Session, user: User) -> StaffProfile:
    profile = get_staff_profile(db, user.id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Staff profile not found")
    return profile


def _outlet_payload(outlet: Branch) -> dict[str, Any]:
    return {
        "id": outlet.id,
        "name": outlet.name,
        "code": outlet.code,
        "city": outlet.city,
        "state": outlet.state,
        "status": outlet.status,
        "outlet_type": outlet.outlet_type,
        "address_line_1": outlet.address_line_1,
        "address_line_2": outlet.address_line_2,
        "outlet_phone": outlet.outlet_phone,
        "outlet_email": outlet.outlet_email,
        "opening_time": outlet.opening_time,
        "closing_time": outlet.closing_time,
        "logo_url": outlet.logo_url,
    }


@router.get("/me")
def get_me(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    _own_profile_or_404(db, context.user)
    return _envelope({"staff": serialize_staff(context.user, masked=False, include_private_email=True)}, context, sources=["users"])


@router.put("/me")
def update_me(
    payload: StaffSelfUpdatePayload,
    request: Request,
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="At least one profile field must be provided")
    updated = update_staff(db, context.user, request, context.user, changes, self_service=True)
    return _envelope({"staff": serialize_staff(updated, masked=False, include_private_email=True)}, context, sources=["users", "staff_profiles", "ceo_audit_logs"])


@router.post("/me/photo")
async def upload_my_photo(
    request: Request,
    file: UploadFile = File(...),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    _own_profile_or_404(db, context.user)
    asset = await save_upload(file, "staff-photos", context.user.id)
    context.user.profile_photo_url = asset["url"]
    sync_staff_profile(db, context.user, context.user.id)
    write_audit(
        db,
        context.user,
        request,
        "staff.updated",
        resource_type="user",
        resource_id=context.user.id,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        changes={"fields": ["profile_photo_url"]},
        extra={"self_service": True, "asset": {"url": asset["url"], "filename": asset["filename"]}},
    )
    db.commit()
    return _envelope({"staff": serialize_staff(context.user, masked=False, include_private_email=True), "asset": asset}, context, sources=["users", "ceo_audit_logs"])


@router.get("/me/outlet")
def get_my_outlet(
    context: StaffContext = Depends(staff_context),
):
    return _envelope({"outlet": _outlet_payload(context.outlet)}, context, sources=["branches"])


@router.get("/me/dashboard")
def get_my_dashboard(
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    profile = _own_profile_or_404(db, context.user)
    today_start = datetime.combine(date.today(), datetime.min.time())
    tomorrow = today_start + timedelta(days=1)
    month_start = date.today().replace(day=1)
    month_start_dt = datetime.combine(month_start, datetime.min.time())
    month_end_dt = datetime.combine((month_start + timedelta(days=32)).replace(day=1), datetime.min.time())

    today_log = (
        db.query(StaffAttendanceLog)
        .filter(
            StaffAttendanceLog.StaffEmployee_profile_id == profile.id,
            StaffAttendanceLog.attendance_date >= today_start,
            StaffAttendanceLog.attendance_date < tomorrow,
        )
        .order_by(StaffAttendanceLog.attendance_date.desc(), StaffAttendanceLog.id.desc())
        .first()
    )
    my_tasks_today = (
        db.query(StaffTask)
        .filter(
            StaffTask.branch_id == context.outlet_id,
            or_(StaffTask.assigned_to == context.user.id, StaffTask.StaffEmployee_profile_id == profile.id),
            or_(
                StaffTask.deadline.is_(None),
                func.date(StaffTask.deadline) == date.today().isoformat(),
                func.date(StaffTask.due_date) == date.today().isoformat(),
            ),
        )
        .order_by(StaffTask.deadline.asc().nullslast(), StaffTask.due_date.asc().nullslast(), StaffTask.id.desc())
        .all()
    )
    attendance_rows = (
        db.query(StaffAttendanceLog)
        .filter(
            StaffAttendanceLog.StaffEmployee_profile_id == profile.id,
            StaffAttendanceLog.attendance_date >= month_start_dt,
            StaffAttendanceLog.attendance_date < month_end_dt,
        )
        .all()
    )
    present_rows = sum(1 for row in attendance_rows if str(getattr(row.status, "value", row.status) or "").lower() in {"present", "late"})
    attendance_pct = round((present_rows / len(attendance_rows)) * 100, 2) if attendance_rows else None
    pending_requests = (
        db.query(func.count(StaffRequest.id))
        .filter(StaffRequest.staff_id == context.user.id, StaffRequest.status == "pending")
        .scalar()
        or 0
    )
    payslip_txn = (
        db.query(PayrollTransaction, PayrollRun)
        .join(PayrollRun, PayrollRun.id == PayrollTransaction.payroll_run_id)
        .filter(PayrollTransaction.staff_id == profile.id, PayrollRun.branch_id == context.outlet_id)
        .order_by(PayrollRun.year.desc(), PayrollRun.month.desc(), PayrollRun.id.desc())
        .first()
    )
    source_status = "complete"
    missing_sources: list[str] = []
    last_payslip_date = None
    if payslip_txn:
        _, payroll_run = payslip_txn
        last_payslip_date = payroll_run.created_at.isoformat() if payroll_run.created_at else None
    else:
        source_status = "partial"
        missing_sources.append("payroll_transactions")
    return _envelope(
        {
            "dashboard": {
                "today_shift": {
                    "attendance_date": today_log.attendance_date.isoformat() if today_log and today_log.attendance_date else None,
                    "clock_in_time": today_log.clock_in_time.isoformat() if today_log and today_log.clock_in_time else None,
                    "clock_out_time": today_log.clock_out_time.isoformat() if today_log and today_log.clock_out_time else None,
                    "status": str(getattr(today_log.status, "value", today_log.status) or "").lower() if today_log else None,
                },
                "my_tasks_today": [
                    {
                        "id": row.id,
                        "title": row.title or row.task_name,
                        "status": row.status,
                        "priority": row.priority,
                        "deadline": row.deadline.isoformat() if row.deadline else None,
                        "due_date": row.due_date.isoformat() if row.due_date else None,
                    }
                    for row in my_tasks_today
                ],
                "attendance_month_percentage": attendance_pct,
                "pending_requests_count": int(pending_requests),
                "last_payslip_date": last_payslip_date,
                "rating": None,
            }
        },
        context,
        source_status=source_status,
        sources=["staff_attendance_logs", "staff_tasks", "staff_requests", "payroll_transactions"],
        missing_sources=missing_sources,
    )


@router.get("/me/attendance")
def get_my_attendance(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    profile = _own_profile_or_404(db, context.user)
    query = (
        db.query(StaffAttendanceLog)
        .filter(StaffAttendanceLog.StaffEmployee_profile_id == profile.id, StaffAttendanceLog.branch_id == context.outlet_id)
    )
    total = query.count()
    rows = query.order_by(StaffAttendanceLog.attendance_date.desc(), StaffAttendanceLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return _envelope(
        {
            "items": [
                {
                    "id": row.id,
                    "attendance_date": row.attendance_date.isoformat() if row.attendance_date else None,
                    "clock_in_time": row.clock_in_time.isoformat() if row.clock_in_time else None,
                    "clock_out_time": row.clock_out_time.isoformat() if row.clock_out_time else None,
                    "status": str(getattr(row.status, "value", row.status) or "").lower(),
                    "task": row.task,
                }
                for row in rows
            ],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        context,
        source_status="empty" if not rows else "complete",
        sources=["staff_attendance_logs"],
    )


@router.get("/me/tasks")
def get_my_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Task)
        .filter_by(
            company_id=context.company_id,
            outlet_id=context.outlet_id,
            assigned_to=context.user.id,
        )
    )
    total = query.count()
    rows = query.order_by(Task.due_date.asc().nullslast(), Task.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return _envelope(
        {
            "items": [
                {
                    "id": row.id,
                    "title": row.title,
                    "description": row.description,
                    "status": row.status,
                    "priority": row.priority,
                    "deadline": row.due_date.isoformat() if row.due_date else None,
                    "due_date": row.due_date.isoformat() if row.due_date else None,
                    "proof_required": row.proof_required,
                    "proof_photo_url": row.proof_photo_url,
                    "blocked_reason": row.blocked_reason,
                    "completed_at": row.completed_at.isoformat() if row.completed_at else None,
                }
                for row in rows
            ],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        context,
        source_status="empty" if not rows else "complete",
        sources=["tasks"],
    )


@router.put("/me/tasks/{task_id}/status")
async def update_my_task_status(
    task_id: int,
    request: Request,
    status_value: Literal["in_progress", "completed", "blocked"] = Form(..., alias="status"),
    blocked_reason: str | None = Form(default=None, max_length=4000),
    proof_photo: UploadFile | None = File(default=None),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    task = db.query(Task).filter_by(
        id=task_id,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        assigned_to=context.user.id,
    ).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    if task.status == "completed":
        raise HTTPException(status_code=409, detail="Completed tasks cannot be changed")
    clean_blocked_reason = (blocked_reason or "").strip()
    if status_value == "blocked" and len(clean_blocked_reason) < 3:
        raise HTTPException(status_code=422, detail="A reason is required when reporting a blocked task")
    if status_value == "completed" and task.proof_required and proof_photo is None:
        raise HTTPException(status_code=422, detail="A proof photo is required to complete this task")
    if proof_photo is not None:
        asset = await save_upload(proof_photo, "task-proofs", task.id)
        task.proof_photo_url = str(asset["url"])
    task.status = status_value
    task.blocked_reason = clean_blocked_reason or None if status_value == "blocked" else None
    task.completed_at = datetime.utcnow() if status_value == "completed" else None
    write_audit(
        db, context.user, request, "workforce.task_status_updated",
        resource_type="tasks", resource_id=task.id,
        company_id=context.company_id, outlet_id=context.outlet_id,
        changes={"status": task.status, "has_proof": bool(task.proof_photo_url)},
    )
    db.commit()
    db.refresh(task)
    emit(
        "workforce.task_status_updated", context.user,
        company_id=context.company_id, outlet_id=context.outlet_id,
        resource_type="tasks", resource_id=task.id,
        data={"status": task.status, "assigned_to": task.assigned_to},
    )
    return _envelope({
        "task": {
            "id": task.id, "status": task.status, "proof_photo_url": task.proof_photo_url,
            "blocked_reason": task.blocked_reason,
            "completed_at": task.completed_at.isoformat() if task.completed_at else None,
        },
    }, context, sources=["tasks"])


@router.get("/me/payslips")
def get_my_payslips(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    query = (
        db.query(Payslip, PayrollRun)
        .join(PayrollRun, PayrollRun.id == Payslip.payroll_run_id)
        .filter(
            Payslip.user_id == context.user.id,
            PayrollRun.company_id == context.company_id,
        )
    )
    total = query.count()
    rows = (
        query.order_by(PayrollRun.year.desc(), PayrollRun.month.desc(), Payslip.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return _envelope(
        {
            "items": [
                {
                    "id": payslip.id,
                    "payroll_run_id": run.id,
                    "label": f"{date(run.year, run.month, 1):%B %Y}",
                    "month": run.month,
                    "year": run.year,
                    "status": getattr(run.status, "value", run.status),
                    "total_gross": float(payslip.total_gross or 0),
                    "total_deductions": float(payslip.total_deductions or 0),
                    "net_pay": float(payslip.net_pay or 0),
                    "total_ctc": float(payslip.total_ctc or 0),
                    "generated_at": payslip.created_at.isoformat() if payslip.created_at else None,
                    "pdf_url": f"/api/staff/me/payslips/{payslip.id}/pdf",
                }
                for payslip, run in rows
            ],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        context,
        source_status="empty" if not rows else "complete",
        sources=["payslips", "payroll_runs"],
        missing_sources=[] if rows else ["payslips"],
    )


def _owned_payslip(
    db: Session,
    context: StaffContext,
    payslip_id: int,
) -> tuple[Payslip, PayrollRun]:
    row = (
        db.query(Payslip, PayrollRun)
        .join(PayrollRun, PayrollRun.id == Payslip.payroll_run_id)
        .filter(
            Payslip.id == payslip_id,
            Payslip.user_id == context.user.id,
            PayrollRun.company_id == context.company_id,
        )
        .first()
    )
    if row is None:
        raise HTTPException(status_code=404, detail="Payslip not found")
    return row


def _payslip_details(
    db: Session,
    context: StaffContext,
    payslip_id: int,
) -> dict[str, Any]:
    payslip, run = _owned_payslip(db, context, payslip_id)
    period_start = date(run.year, run.month, 1)
    period_end = (
        date(run.year + 1, 1, 1)
        if run.month == 12
        else date(run.year, run.month + 1, 1)
    )
    attendance = (
        db.query(ManagedAttendanceRecord)
        .filter(
            ManagedAttendanceRecord.company_id == context.company_id,
            ManagedAttendanceRecord.staff_id == context.user.id,
            ManagedAttendanceRecord.work_date >= period_start,
            ManagedAttendanceRecord.work_date < period_end,
            ManagedAttendanceRecord.review_status == "valid",
            ManagedAttendanceRecord.clock_out.is_not(None),
        )
        .all()
    )
    worked_hours = sum(
        (record.clock_out - record.clock_in).total_seconds() / 3600
        for record in attendance
        if record.clock_out is not None
    )
    earnings = (
        db.query(PayslipEarning)
        .filter(PayslipEarning.payslip_id == payslip.id)
        .order_by(PayslipEarning.id)
        .all()
    )
    deductions = (
        db.query(PayslipDeduction)
        .filter(PayslipDeduction.payslip_id == payslip.id)
        .order_by(PayslipDeduction.id)
        .all()
    )
    overtime_earning = next(
        (earning for earning in earnings if earning.type == "overtime"),
        None,
    )
    overtime_hours = 0.0
    if overtime_earning and overtime_earning.source_reference:
        _, _, value = overtime_earning.source_reference.partition("=")
        if value:
            overtime_hours = float(value)
    run_status = getattr(run.status, "value", run.status)
    return {
        "id": payslip.id,
        "payroll_run_id": run.id,
        "month": run.month,
        "year": run.year,
        "label": f"{period_start:%B %Y}",
        "status": run_status,
        "total_gross": float(payslip.total_gross or 0),
        "total_deductions": float(payslip.total_deductions or 0),
        "net_pay": float(payslip.net_pay or 0),
        "employer_pf": float(payslip.employer_pf or 0),
        "employer_esi": float(payslip.employer_esi or 0),
        "gratuity_accrual": float(payslip.gratuity_accrual or 0),
        "total_ctc": float(payslip.total_ctc or 0),
        "generated_at": payslip.created_at.isoformat() if payslip.created_at else None,
        "pdf_url": f"/api/staff/me/payslips/{payslip.id}/pdf",
        "earnings": [
            {
                "type": earning.type,
                "amount": float(earning.amount or 0),
                "source_reference": earning.source_reference,
            }
            for earning in earnings
        ],
        "deductions": [
            {
                "type": deduction.type,
                "amount": float(deduction.amount or 0),
                "calculation_rule_applied": deduction.calculation_rule_applied,
            }
            for deduction in deductions
        ],
        "attendance_summary": {
            "days_worked": len(attendance),
            "hours_worked": round(worked_hours, 2),
            "overtime_hours": overtime_hours,
        },
    }


@router.get("/me/payslips/{payslip_id}")
def get_my_payslip(
    payslip_id: int,
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    return _envelope(
        _payslip_details(db, context, payslip_id),
        context,
        sources=["payslips", "payslip_earnings", "payslip_deductions", "attendance"],
    )


@router.get("/me/payslips/{payslip_id}/pdf")
def download_my_payslip(
    payslip_id: int,
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    detail = _payslip_details(db, context, payslip_id)
    buffer = BytesIO()
    document = canvas.Canvas(buffer, pagesize=A4)
    document.setTitle(f"Payslip {detail['label']}")
    document.setFont("Helvetica-Bold", 18)
    document.drawString(48, 790, "Payslip")
    document.setFont("Helvetica", 11)
    document.drawString(48, 768, f"Period: {detail['label']}")
    document.drawString(48, 750, f"Status: {detail['status']}")
    document.drawString(48, 724, f"Gross earnings: INR {detail['total_gross']:,.2f}")
    document.drawString(48, 706, f"Total deductions: INR {detail['total_deductions']:,.2f}")
    document.drawString(48, 688, f"Net pay: INR {detail['net_pay']:,.2f}")
    document.drawString(48, 670, f"Fully burdened CTC: INR {detail['total_ctc']:,.2f}")

    y = 632
    document.setFont("Helvetica-Bold", 12)
    document.drawString(48, y, "Earnings")
    y -= 18
    document.setFont("Helvetica", 10)
    for item in detail["earnings"]:
        document.drawString(54, y, item["type"].replace("_", " ").title())
        document.drawRightString(545, y, f"INR {item['amount']:,.2f}")
        y -= 16
    y -= 8
    document.setFont("Helvetica-Bold", 12)
    document.drawString(48, y, "Deductions")
    y -= 18
    document.setFont("Helvetica", 10)
    for item in detail["deductions"]:
        document.drawString(54, y, item["type"].replace("_", " ").title())
        document.drawRightString(545, y, f"INR {item['amount']:,.2f}")
        y -= 16
    y -= 8
    document.setFont("Helvetica-Bold", 12)
    document.drawString(48, y, "Attendance summary")
    y -= 18
    document.setFont("Helvetica", 10)
    document.drawString(54, y, f"Approved days worked: {detail['attendance_summary']['days_worked']}")
    y -= 16
    document.drawString(54, y, f"Approved hours worked: {detail['attendance_summary']['hours_worked']:.2f}")
    y -= 16
    document.drawString(54, y, f"Overtime hours: {detail['attendance_summary']['overtime_hours']:.2f}")
    document.showPage()
    document.save()
    buffer.seek(0)
    filename = f"payslip_{detail['year']}_{detail['month']:02}.pdf"
    return StreamingResponse(
        buffer,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/me/requests", status_code=status.HTTP_201_CREATED)
def create_my_request(
    payload: StaffRequestCreatePayload,
    request: Request,
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    row = StaffRequest(
        staff_id=context.user.id,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        type=payload.type.strip().lower(),
        reason=payload.reason.strip(),
        status="pending",
    )
    db.add(row)
    db.flush()
    write_audit(
        db,
        context.user,
        request,
        "staff.request_created",
        resource_type="staff_request",
        resource_id=row.id,
        company_id=context.company_id,
        outlet_id=context.outlet_id,
        changes={"fields": ["type", "reason", "status"]},
        extra={"request_type": row.type},
        response_status=201,
    )
    db.commit()
    db.refresh(row)
    return _envelope(
        {
            "request": {
                "id": row.id,
                "type": row.type,
                "reason": row.reason,
                "status": row.status,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
        },
        context,
        sources=["staff_requests", "ceo_audit_logs"],
    )


@router.get("/me/requests")
def get_my_requests(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    query = db.query(StaffRequest).filter(StaffRequest.staff_id == context.user.id).order_by(StaffRequest.created_at.desc(), StaffRequest.id.desc())
    total = query.count()
    rows = query.offset((page - 1) * page_size).limit(page_size).all()
    return _envelope(
        {
            "items": [
                {
                    "id": row.id,
                    "type": row.type,
                    "reason": row.reason,
                    "status": row.status,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                    "updated_at": row.updated_at.isoformat() if row.updated_at else None,
                }
                for row in rows
            ],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        context,
        source_status="empty" if not rows else "complete",
        sources=["staff_requests"],
    )


@router.get("/me/activity")
def get_my_activity(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    context: StaffContext = Depends(staff_context),
    db: Session = Depends(get_db),
):
    query = db.query(CeoAuditLog).filter(CeoAuditLog.user_id == context.user.id)
    total = query.count()
    rows = query.order_by(CeoAuditLog.created_at.desc(), CeoAuditLog.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return _envelope(
        {
            "items": [
                {
                    "id": row.id,
                    "action": row.action,
                    "endpoint": row.endpoint,
                    "http_method": row.http_method,
                    "response_status": row.response_status,
                    "metadata": row.request_meta,
                    "created_at": row.created_at.isoformat() if row.created_at else None,
                }
                for row in rows
            ],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        context,
        source_status="empty" if not rows else "complete",
        sources=["ceo_audit_logs"],
    )
