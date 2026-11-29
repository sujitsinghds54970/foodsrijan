from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, Type

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import (
    Brand,
    Branch,
    Company,
    DigitalApproval,
    DigitalAsset,
    DigitalCampaign,
    DigitalContentItem,
    DigitalMetricObservation,
    DigitalReview,
    DigitalTeamAssignment,
    DigitalWebsite,
    User,
)
from app.services.company_service import company_envelope
from app.services.audit_service import write_ceo_audit
from app.utils.auth_system import require_super_admin


router = APIRouter(prefix="/super-ceo/companies/{company_id}/digital-reach", tags=["Digital Reach"])


class RecordPayload(BaseModel):
    data: Dict[str, Any] = Field(default_factory=dict)


def _company(db: Session, company_id: int) -> Company:
    company = db.query(Company).filter(Company.id == company_id, Company.is_deleted.is_(False)).first()
    if not company:
        raise HTTPException(404, "Company not found")
    return company


def _validate_scope(db: Session, company: Company, data: Dict[str, Any]) -> None:
    brand_id = data.get("brand_id")
    branch_id = data.get("branch_id")
    if brand_id is not None:
        brand = db.query(Brand).filter(Brand.id == brand_id, Brand.company_id == company.id).first()
        if not brand:
            raise HTTPException(422, "Brand is outside the Company scope")
    if branch_id is not None:
        branch = db.query(Branch).filter(Branch.id == branch_id, Branch.company_id == company.id).first()
        if not branch:
            raise HTTPException(422, "Branch is outside the Company scope")


def _serialize(row: Any) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for column in row.__table__.columns:
        value = getattr(row, column.key)
        if isinstance(value, (datetime, date)):
            value = value.isoformat()
        elif isinstance(value, Decimal):
            value = str(value)
        result[column.key] = value
    return result


def _crud(
    model: Type[Any],
    db: Session,
    company: Company,
    payload: RecordPayload,
    request: Request,
    actor: User,
    *,
    section: str,
):
    data = payload.data
    _validate_scope(db, company, data)
    data["company_id"] = company.id
    if model is DigitalWebsite:
        data["domain_verified"] = False
        data["status"] = "draft"
        data["published_content"] = None
        data["published_version"] = None
        data["deployment_history"] = []
    for key in ("budget_amount", "actual_spend", "attributable_revenue", "rating"):
        if key in data and data[key] is not None:
            data[key] = Decimal(str(data[key]))
    row = model(**{key: value for key, value in data.items() if hasattr(model, key)})
    db.add(row)
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, f"digital_reach.{section}.created", {
        "company_id": company.id,
        "resource_type": section,
        "resource_id": row.id,
    })
    db.commit()
    singular = {"accounts": "account", "team": "assignment", "campaigns": "campaign",
                "content": "content_item", "metrics": "metric", "reviews": "review",
                "websites": "website", "approvals": "approval"}
    return company_envelope({singular.get(section, section): _serialize(row)}, company)


def _list(model: Type[Any], db: Session, company_id: int, page: int, page_size: int):
    query = db.query(model).filter(model.company_id == company_id)
    total = query.count()
    rows = query.order_by(model.id.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return rows, total


@router.get("/accounts")
def list_accounts(company_id: int, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100),
                  db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalAsset, db, company.id, page, page_size)
    return company_envelope({"accounts": [_serialize(row) for row in rows], "total": total, "page": page, "page_size": page_size}, company)


@router.post("/accounts")
def create_account(company_id: int, payload: RecordPayload, request: Request, db: Session = Depends(get_db),
                   actor: User = Depends(require_super_admin)):
    return _crud(DigitalAsset, db, _company(db, company_id), payload, request, actor, section="accounts")


@router.put("/accounts/{record_id}")
def update_account(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    row = db.query(DigitalAsset).filter(DigitalAsset.id == record_id, DigitalAsset.company_id == company.id).first()
    if not row:
        raise HTTPException(404, "Digital account not found")
    _validate_scope(db, company, payload.data)
    before = _serialize(row)
    for key, value in payload.data.items():
        if key in ("company_id",):
            continue
        if hasattr(row, key):
            setattr(row, key, value)
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, "digital_reach.accounts.updated", {"company_id": company.id, "resource_id": row.id, "before": before, "after": _serialize(row)})
    db.commit()
    return company_envelope({"account": _serialize(row)}, company)


@router.delete("/accounts/{record_id}")
def delete_account(company_id: int, record_id: int, request: Request, db: Session = Depends(get_db),
                   actor: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    row = db.query(DigitalAsset).filter(DigitalAsset.id == record_id, DigitalAsset.company_id == company.id).first()
    if not row:
        raise HTTPException(404, "Digital account not found")
    db.delete(row)
    db.commit()
    write_ceo_audit(db, actor, request, "digital_reach.accounts.deleted", {"company_id": company.id, "resource_id": record_id})
    db.commit()
    return company_envelope({"deleted": True, "account_id": record_id}, company)


@router.get("/team")
def list_team(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalTeamAssignment, db, company.id, 1, 100)
    return company_envelope({"team": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/team")
def create_team_assignment(company_id: int, payload: RecordPayload, request: Request,
                           db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalTeamAssignment, db, _company(db, company_id), payload, request, actor, section="team")


@router.get("/campaigns")
def list_campaigns(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalCampaign, db, company.id, 1, 100)
    return company_envelope({"campaigns": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/campaigns")
def create_campaign(company_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalCampaign, db, _company(db, company_id), payload, request, actor, section="campaigns")


@router.get("/content")
def list_content(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalContentItem, db, company.id, 1, 100)
    return company_envelope({"content": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/content")
def create_content(company_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalContentItem, db, _company(db, company_id), payload, request, actor, section="content")


@router.get("/metrics")
def list_metrics(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalMetricObservation, db, company.id, 1, 100)
    return company_envelope({"metrics": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/metrics")
def create_metric(company_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalMetricObservation, db, _company(db, company_id), payload, request, actor, section="metrics")


@router.get("/reviews")
def list_reviews(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalReview, db, company.id, 1, 100)
    return company_envelope({"reviews": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/reviews")
def create_review(company_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalReview, db, _company(db, company_id), payload, request, actor, section="reviews")


@router.get("/websites")
def list_websites(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalWebsite, db, company.id, 1, 100)
    return company_envelope({"websites": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/websites")
def create_website(company_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalWebsite, db, _company(db, company_id), payload, request, actor, section="websites")


@router.post("/websites/{record_id}/publish")
def publish_website(company_id: int, record_id: int, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    row = db.query(DigitalWebsite).filter(DigitalWebsite.id == record_id, DigitalWebsite.company_id == company.id).first()
    if not row:
        raise HTTPException(404, "Website not found")
    if not row.domain or not row.domain_verified:
        raise HTTPException(409, "Domain ownership must be verified before publishing")
    history = list(row.deployment_history or [])
    row.published_content = dict(row.draft_content or {})
    row.published_version = row.draft_version
    row.status = "published"
    history.append({"version": row.draft_version, "published_at": datetime.utcnow().isoformat(), "actor_id": actor.id})
    row.deployment_history = history
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, "digital_reach.websites.published", {"company_id": company.id, "resource_id": row.id, "version": row.published_version})
    db.commit()
    return company_envelope({"website": _serialize(row)}, company)


@router.post("/websites/{record_id}/verify-domain")
def request_domain_verification(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                                db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    row = db.query(DigitalWebsite).filter(DigitalWebsite.id == record_id, DigitalWebsite.company_id == company.id).first()
    if not row:
        raise HTTPException(404, "Website not found")
    method = payload.data.get("method")
    if method not in ("dns_txt", "http_file"):
        raise HTTPException(422, "Verification method must be dns_txt or http_file")
    row.verification_method = method
    row.domain_verified = False
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, "digital_reach.websites.domain_verification_requested", {
        "company_id": company.id,
        "resource_id": row.id,
        "method": method,
    })
    db.commit()
    return company_envelope({"website": _serialize(row), "verification": "pending_external_verification"}, company)


@router.get("/approvals")
def list_approvals(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalApproval, db, company.id, 1, 100)
    return company_envelope({"approvals": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/approvals")
def create_approval(company_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalApproval, db, _company(db, company_id), payload, request, actor, section="approvals")


@router.post("/approvals/{record_id}/decision")
def decide_approval(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    row = db.query(DigitalApproval).filter(DigitalApproval.id == record_id, DigitalApproval.company_id == company.id).first()
    if not row:
        raise HTTPException(404, "Approval not found")
    status_value = payload.data.get("status")
    if status_value not in ("approved", "rejected", "cancelled"):
        raise HTTPException(422, "Decision status must be approved, rejected, or cancelled")
    row.status = status_value
    row.approver_id = actor.id
    row.decision_reason = payload.data.get("decision_reason")
    row.decided_at = datetime.utcnow()
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, "digital_reach.approvals.decided", {"company_id": company.id, "resource_id": row.id, "status": status_value})
    db.commit()
    return company_envelope({"approval": _serialize(row)}, company)
