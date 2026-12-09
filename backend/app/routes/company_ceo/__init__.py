from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Brand, Branch, Company, Department, User
from app.services import company_service
from app.services.executive_metrics import ResolvedScope, envelope
from app.services.staff_service import serialize_staff_list_item
from app.utils.auth_system import get_current_user
from app.utils.guards import CompanyCeoContext, company_ceo_context


router = APIRouter(prefix="/company-ceo", tags=["Company CEO"])


def require_company_ceo(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> tuple[User, Company]:
    if current_user.role.strip().lower() != "company_ceo" or not current_user.is_company_ceo:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Company CEO access required",
        )
    company_id = current_user.current_company_id or current_user.company_id
    if not company_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="An active company assignment is required",
        )
    company = (
        db.query(Company)
        .filter(
            Company.id == company_id,
            Company.is_active.is_(True),
            Company.is_deleted.is_(False),
        )
        .first()
    )
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="The assigned company is not active",
        )
    return current_user, company


def _company_ceo_envelope(data: Any, company: Company) -> dict[str, Any]:
    return envelope(
        data,
        ResolvedScope(
            level="company",
            company_ids=(company.id,),
            company_id=company.id,
        ),
        source_status="complete",
        sources=[
            "companies",
            "branches",
            "brands",
            "departments",
            "users",
            "ceo_audit_logs",
        ],
        ttl_seconds=120,
    )


@router.get("/staff")
def list_company_staff(
    search: str | None = Query(default=None, max_length=100),
    outlet_id: int | None = Query(default=None, ge=1),
    status_filter: str | None = Query(default=None, alias="status", pattern="^(active|inactive)$"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=100),
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    query = db.query(User).filter(
        User.company_id == context.company_id,
        User.is_staff.is_(True),
        User.is_deleted.is_(False),
    )
    if outlet_id is not None:
        outlet_exists = (
            db.query(Branch.id)
            .filter(
                Branch.id == outlet_id,
                Branch.company_id == context.company_id,
                Branch.is_deleted.is_(False),
            )
            .first()
        )
        if outlet_exists is None:
            raise HTTPException(status_code=404, detail="Outlet not found")
        query = query.filter(User.outlet_id == outlet_id)
    if status_filter == "active":
        query = query.filter(User.is_active.is_(True))
    elif status_filter == "inactive":
        query = query.filter(User.is_active.is_(False))
    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.first_name.ilike(term),
                User.last_name.ilike(term),
                User.display_name.ilike(term),
                User.phone.ilike(term),
                User.employee_code.ilike(term),
            )
        )

    total = query.count()
    rows = (
        query.order_by(User.first_name.asc(), User.last_name.asc(), User.id.asc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return envelope(
        {
            "items": [serialize_staff_list_item(row) for row in rows],
            "pagination": {"page": page, "page_size": page_size, "total": total},
        },
        ResolvedScope(
            level="company",
            company_ids=(context.company_id,),
            company_id=context.company_id,
        ),
        source_status="empty" if not rows else "complete",
        sources=["users"],
        ttl_seconds=60,
    )


@router.get("/workspace")
def get_company_ceo_workspace(
    context: tuple[User, Company] = Depends(require_company_ceo),
    db: Session = Depends(get_db),
):
    current_user, company = context
    branches = (
        db.query(Branch)
        .filter(Branch.company_id == company.id)
        .order_by(Branch.is_active.desc(), Branch.name.asc())
        .all()
    )
    brands = (
        db.query(Brand)
        .filter(Brand.company_id == company.id)
        .order_by(Brand.is_active.desc(), Brand.name.asc())
        .all()
    )
    departments = (
        db.query(Department)
        .filter(Department.company_id == company.id)
        .order_by(Department.is_active.desc(), Department.name.asc())
        .all()
    )
    active_users = (
        db.query(func.count(User.id))
        .filter(User.company_id == company.id, User.is_active.is_(True))
        .scalar()
        or 0
    )
    audit_events, audit_total = company_service.company_audit_events(
        db,
        company.id,
        page=1,
        page_size=20,
    )
    metrics = company_service.company_metrics(db, company)
    return _company_ceo_envelope(
        {
            "executive": company_service.serialize_ceo(current_user),
            "company": company_service.serialize_company(company),
            "metrics": {**metrics, "active_users": int(active_users)},
            "branches": [
                {
                    "id": branch.id,
                    "name": branch.name,
                    "branch_code": branch.branch_code,
                    "city": branch.city,
                    "state": branch.state,
                    "is_active": branch.is_active,
                }
                for branch in branches
            ],
            "brands": [
                {
                    "id": brand.id,
                    "name": brand.name,
                    "slug": brand.slug,
                    "description": brand.description,
                    "is_active": brand.is_active,
                }
                for brand in brands
            ],
            "departments": [
                {
                    "id": department.id,
                    "name": department.name,
                    "code": department.code,
                    "description": department.description,
                    "is_active": department.is_active,
                }
                for department in departments
            ],
            "audit": {"events": audit_events, "total": audit_total},
        },
        company,
    )


@router.get("/brands")
def list_company_ceo_brands(
    context: tuple[User, Company] = Depends(require_company_ceo),
    db: Session = Depends(get_db),
):
    _, company = context
    brands = (
        db.query(Brand)
        .filter(
            Brand.company_id == company.id,
            Brand.is_active.is_(True),
        )
        .order_by(Brand.name.asc())
        .all()
    )
    return _company_ceo_envelope(
        {
            "brands": [
                {
                    "id": brand.id,
                    "name": brand.name,
                    "slug": brand.slug,
                    "description": brand.description,
                    "is_active": brand.is_active,
                }
                for brand in brands
            ]
        },
        company,
    )
