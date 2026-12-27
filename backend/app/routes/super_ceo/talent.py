from datetime import date, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Branch, Brand, Company, Department, User
from app.models.hr import StaffProfile
from app.services.executive_metrics import ResolvedScope, envelope
from app.services.audit_service import write_ceo_audit
from app.utils.auth_system import is_super_ceo_user, require_super_admin


router = APIRouter(prefix="/super-ceo/talent", tags=["Talent & HR"])


class AssignmentPayload(BaseModel):
    company_id: int | None = Field(default=None, ge=1)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    department: str | None = Field(default=None, min_length=1, max_length=120)
    staff_role: str | None = Field(default=None, min_length=1, max_length=40)
    reporting_manager_id: int | None = Field(default=None, ge=1)
    employment_type: str | None = Field(default=None, max_length=20)
    probation_end_date: date | None = None
    is_active: bool | None = None
    reason: str = Field(min_length=3, max_length=2000)


def _scope(db: Session, company_id: int | None, brand_id: int | None, branch_id: int | None) -> tuple[Company | None, Brand | None, Branch | None]:
    company = db.query(Company).filter(Company.id == company_id, Company.is_deleted.is_(False)).first() if company_id else None
    if company_id and not company:
        raise HTTPException(404, "Company not found")
    brand = db.query(Brand).filter(Brand.id == brand_id, Brand.company_id == company.id).first() if brand_id and company else None
    if brand_id and not brand:
        raise HTTPException(422, "Brand is outside the Company scope")
    branch = db.query(Branch).filter(
        Branch.id == branch_id,
        Branch.is_deleted.is_(False),
        Branch.company_id == company.id if company else True,
        Branch.brand_id == brand.id if brand else True,
    ).first() if branch_id else None
    if branch_id and not branch:
        raise HTTPException(422, "Branch is outside the selected Company/Brand scope")
    return company, brand, branch


def _profile_for_staff(db: Session, user: User) -> StaffProfile | None:
    return db.query(StaffProfile).filter(StaffProfile.user_id == user.id).first()


def _serialize_employee(db: Session, user: User) -> dict[str, Any]:
    profile = _profile_for_staff(db, user)
    branch = db.query(Branch).filter(Branch.id == user.branch_id).first() if user.branch_id else None
    company = db.query(Company).filter(Company.id == user.company_id).first() if user.company_id else None
    brand = db.query(Brand).filter(Brand.id == user.brand_id).first() if user.brand_id else None
    manager = db.query(User).filter(User.id == (profile.reporting_manager_id if profile else user.manager_id)).first()
    department_name = profile.department if profile and profile.department else None
    return {
        "id": user.id,
        "employee_code": user.employee_code,
        "staff_employee_id": profile.staff_employee_id if profile else None,
        "name": " ".join(part for part in ((user.first_name or ""), (user.last_name or "")) if part) or user.username,
        "username": user.username,
        "email": user.email,
        "designation": user.staff_role or user.role,
        "employment_type": user.employment_type,
        "joining_date": user.joining_date.isoformat() if user.joining_date else None,
        "probation_end_date": user.probation_end_date.isoformat() if user.probation_end_date else None,
        "is_active": bool(user.is_active and not user.is_deleted),
        "company": {"id": company.id, "name": company.name} if company else None,
        "brand": {"id": brand.id, "name": brand.name} if brand else None,
        "branch": {"id": branch.id, "name": branch.name} if branch else None,
        "department": department_name,
        "manager": {
            "id": manager.id,
            "name": " ".join(part for part in ((manager.first_name or ""), (manager.last_name or "")) if part) or manager.username,
        } if manager else None,
        "profile_status": profile.status.value if profile and getattr(profile.status, "value", None) else str(profile.status) if profile and profile.status else None,
    }


@router.get("/summary")
def talent_summary(
    company_id: int | None = None,
    brand_id: int | None = None,
    branch_id: int | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    _scope(db, company_id, brand_id, branch_id)
    query = db.query(User).filter(User.is_staff.is_(True), User.is_deleted.is_(False))
    if company_id:
        query = query.filter(or_(User.company_id == company_id, User.current_company_id == company_id))
    if brand_id:
        query = query.filter(User.brand_id == brand_id)
    if branch_id:
        query = query.filter(or_(User.branch_id == branch_id, User.outlet_id == branch_id))
    users = query.all()
    departments: dict[str, int] = {}
    for user in users:
        profile = _profile_for_staff(db, user)
        department = profile.department if profile and profile.department else "Unassigned"
        departments[department] = departments.get(department, 0) + 1
    active = sum(1 for user in users if user.is_active)
    scope = ResolvedScope("company", (company_id,) if company_id else (), company_id=company_id)
    return envelope(
        {
            "total_workforce": len(users),
            "active_employees": active,
            "inactive_employees": len(users) - active,
            "departments": [{"name": name, "count": count} for name, count in sorted(departments.items())],
            "pending_leave_approvals": 0,
            "attendance_exceptions": 0,
            "payroll_summary": {"available": False, "reason": "Payroll executive disclosure is restricted until an authorized payroll scope is defined."},
        },
        scope,
        sources=["users", "staff_profiles", "departments"],
        source_status="complete" if users else "empty",
        ttl_seconds=300,
    )


@router.get("/employees")
def talent_employees(
    company_id: int | None = None,
    brand_id: int | None = None,
    branch_id: int | None = None,
    department: str | None = Query(default=None, max_length=120),
    search: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    db: Session = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    _scope(db, company_id, brand_id, branch_id)
    query = db.query(User).filter(User.is_staff.is_(True), User.is_deleted.is_(False))
    if company_id:
        query = query.filter(or_(User.company_id == company_id, User.current_company_id == company_id))
    if brand_id:
        query = query.filter(User.brand_id == brand_id)
    if branch_id:
        query = query.filter(or_(User.branch_id == branch_id, User.outlet_id == branch_id))
    if search:
        term = f"%{search.strip()}%"
        query = query.filter(or_(User.first_name.ilike(term), User.last_name.ilike(term), User.username.ilike(term), User.email.ilike(term), User.employee_code.ilike(term)))
    if department:
        profile_ids = [
            profile.user_id
            for profile in db.query(StaffProfile).filter(StaffProfile.department.ilike(f"%{department.strip()}%")).all()
        ]
        query = query.filter(User.id.in_(profile_ids))
    total = query.count()
    users = query.order_by(User.first_name.asc(), User.last_name.asc(), User.id.asc()).offset((page - 1) * page_size).limit(page_size).all()
    scope = ResolvedScope("company", (company_id,) if company_id else (), company_id=company_id)
    return envelope(
        {
            "employees": [_serialize_employee(db, user) for user in users],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        scope,
        sources=["users", "staff_profiles", "departments"],
        source_status="complete" if total else "empty",
    )


@router.put("/employees/{employee_id}/assignment")
def update_employee_assignment(
    employee_id: int,
    payload: AssignmentPayload,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
):
    employee = db.query(User).filter(
        User.id == employee_id,
        User.is_staff.is_(True),
        User.is_deleted.is_(False),
    ).first()
    if not employee:
        raise HTTPException(404, "Employee not found")

    company, brand, branch = _scope(
        db,
        payload.company_id if payload.company_id is not None else employee.company_id,
        payload.brand_id if payload.brand_id is not None else employee.brand_id,
        payload.branch_id if payload.branch_id is not None else employee.branch_id,
    )

    if branch and branch.company_id != (company.id if company else employee.company_id):
        raise HTTPException(422, "Branch is outside the employee Company scope")
    if brand and branch and branch.brand_id != brand.id:
        raise HTTPException(422, "Branch is outside the selected Brand scope")

    if payload.reporting_manager_id is not None:
        manager = db.query(User).filter(
            User.id == payload.reporting_manager_id,
            User.is_active.is_(True),
            User.is_deleted.is_(False),
        ).first()
        if not manager:
            raise HTTPException(404, "Reporting manager not found")
        if employee.id == manager.id:
            raise HTTPException(422, "An employee cannot report to themselves")
        if payload.company_id is not None and manager.company_id not in (None, payload.company_id):
            raise HTTPException(422, "Reporting manager is outside the selected Company")
        manager_profile = _profile_for_staff(db, manager)
        if manager_profile and employee.branch_id and branch and manager_profile.branch_id != branch.id:
            raise HTTPException(422, "Reporting manager is outside the selected Branch")

    before = _serialize_employee(db, employee)
    if company:
        employee.company_id = company.id
        employee.current_company_id = company.id
    if brand:
        employee.brand_id = brand.id
    if branch:
        employee.branch_id = branch.id
        employee.outlet_id = branch.id
    if payload.staff_role is not None:
        employee.staff_role = payload.staff_role
    if payload.employment_type is not None:
        employee.employment_type = payload.employment_type
    if payload.probation_end_date is not None:
        employee.probation_end_date = payload.probation_end_date
    if payload.is_active is not None:
        employee.is_active = payload.is_active
        if not payload.is_active:
            employee.deactivated_at = datetime.utcnow()
            employee.deactivated_reason = payload.reason

    profile = _profile_for_staff(db, employee)
    if profile:
        if branch:
            profile.branch_id = branch.id
        if payload.department is not None:
            if payload.department.strip():
                department = db.query(Department).filter(
                    Department.company_id == employee.company_id,
                    Department.name.ilike(payload.department.strip()),
                    Department.is_active.is_(True),
                ).first()
                if not department:
                    raise HTTPException(422, "Department is outside the employee Company or is inactive")
                profile.department = department.name
        if payload.reporting_manager_id is not None:
            profile.reporting_manager_id = payload.reporting_manager_id
    elif payload.department is not None:
        raise HTTPException(409, "Employee personnel profile is not configured")

    db.commit()
    db.refresh(employee)
    after = _serialize_employee(db, employee)
    write_ceo_audit(db, actor, request, "talent.employee_assignment.updated", {
        "company_id": employee.company_id,
        "employee_id": employee.id,
        "reason": payload.reason,
        "before": before,
        "after": after,
    })
    db.commit()
    scope = ResolvedScope("company", (employee.company_id,) if employee.company_id else (), company_id=employee.company_id)
    return envelope({"employee": _serialize_employee(db, employee)}, scope)
