from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Type
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request
from pydantic import BaseModel, Field
from pydantic import ValidationError as PydanticValidationError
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
from app.schemas.digital_reach import (
    DigitalAccountInput,
    DigitalBudgetInput,
    DigitalApprovalInput,
    DigitalCampaignInput,
    DigitalCompetitorInput,
    DigitalContentInput,
    DigitalMetricInput,
    DigitalPropertyInput,
    DigitalReviewInput,
    DigitalSeoInput,
    DigitalStrategyInput,
    DigitalTeamInput,
    DigitalWebsiteInput,
)
from app.services.company_service import company_envelope
from app.services.audit_service import write_ceo_audit
from app.utils.auth_system import require_super_admin


router = APIRouter(prefix="/super-ceo/companies/{company_id}/digital-reach", tags=["Digital Reach"])


class RecordPayload(BaseModel):
    data: Dict[str, Any] = Field(default_factory=dict)


WORKFLOW_INPUTS = {
    "properties": DigitalPropertyInput,
    "budget": DigitalBudgetInput,
    "seo": DigitalSeoInput,
    "competitors": DigitalCompetitorInput,
    "strategy": DigitalStrategyInput,
}
WORKFLOW_SINGULARS = {
    "properties": "property",
    "budget": "budget",
    "seo": "seo_record",
    "competitors": "competitor",
    "strategy": "initiative",
}
MAX_WORKFLOW_RECORDS = 500

NORMALIZED_INPUTS = {
    "accounts": DigitalAccountInput,
    "team": DigitalTeamInput,
    "campaigns": DigitalCampaignInput,
    "content": DigitalContentInput,
    "metrics": DigitalMetricInput,
    "reviews": DigitalReviewInput,
    "websites": DigitalWebsiteInput,
    "approvals": DigitalApprovalInput,
}


def _validated_normalized_record(section: str, data: Dict[str, Any]) -> Dict[str, Any]:
    input_model = NORMALIZED_INPUTS.get(section)
    if input_model is None:
        raise HTTPException(404, "Digital Reach normalized section not found")
    try:
        return input_model.model_validate(data).model_dump(mode="json", exclude_none=True)
    except PydanticValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(include_context=False, include_input=False, include_url=False),
        ) from error


def _company(db: Session, company_id: int, *, for_update: bool = False) -> Company:
    query = db.query(Company).filter(Company.id == company_id, Company.is_deleted.is_(False))
    if for_update:
        query = query.with_for_update()
    company = query.first()
    if not company:
        raise HTTPException(404, "Company not found")
    return company


def _validate_scope(db: Session, company: Company, data: Dict[str, Any]) -> None:
    brand_id = data.get("brand_id")
    branch_id = data.get("branch_id")
    brand = None
    branch = None
    if brand_id is not None:
        brand = db.query(Brand).filter(Brand.id == brand_id, Brand.company_id == company.id).first()
        if not brand:
            raise HTTPException(422, "Brand is outside the Company scope")
    if branch_id is not None:
        branch = db.query(Branch).filter(Branch.id == branch_id, Branch.company_id == company.id).first()
        if not branch:
            raise HTTPException(422, "Branch is outside the Company scope")
    if brand and branch and branch.brand_id != brand.id:
        raise HTTPException(422, "Branch is outside the selected Brand scope")


def _serialize(row: Any) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for column in row.__table__.columns:
        attribute = row.__mapper__.get_property_by_column(column).key
        value = getattr(row, attribute)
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
    data = _validated_normalized_record(section, payload.data) if section in NORMALIZED_INPUTS else dict(payload.data)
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


def _update_normalized(
    model: Type[Any],
    db: Session,
    company_id: int,
    record_id: int,
    payload: RecordPayload,
    request: Request,
    actor: User,
    section: str,
):
    company = _company(db, company_id)
    row = db.query(model).filter(model.id == record_id, model.company_id == company.id).first()
    if not row:
        raise HTTPException(404, f"Digital Reach {section[:-1] if section.endswith('s') else section} not found")
    serialized = _serialize(row)
    allowed = set(NORMALIZED_INPUTS[section].model_fields)
    merged = {
        key: serialized.get(key)
        for key in allowed
        if key in serialized and serialized.get(key) is not None
    }
    merged.update(payload.data)
    merged.pop("company_id", None)
    data = _validated_normalized_record(section, merged)
    data.pop("company_id", None)
    _validate_scope(db, company, data)
    before = _serialize(row)
    for key in ("budget_amount", "actual_spend", "attributable_revenue", "rating"):
        if key in data and data[key] is not None:
            data[key] = Decimal(str(data[key]))
    for key, value in data.items():
        if hasattr(row, key):
            setattr(row, key, value)
    db.commit()
    db.refresh(row)
    write_ceo_audit(db, actor, request, f"digital_reach.{section}.updated", {
        "company_id": company.id,
        "resource_id": row.id,
        "before": before,
        "after": _serialize(row),
    })
    db.commit()
    singular = {
        "team": "assignment",
        "campaigns": "campaign",
        "content": "content_item",
        "metrics": "metric",
        "reviews": "review",
        "websites": "website",
        "approvals": "approval",
    }
    return company_envelope({singular[section]: _serialize(row)}, company)


def _delete_normalized(
    model: Type[Any],
    db: Session,
    company_id: int,
    record_id: int,
    request: Request,
    actor: User,
    section: str,
):
    company = _company(db, company_id)
    row = db.query(model).filter(model.id == record_id, model.company_id == company.id).first()
    if not row:
        raise HTTPException(404, f"Digital Reach {section[:-1] if section.endswith('s') else section} not found")
    db.delete(row)
    db.commit()
    write_ceo_audit(db, actor, request, f"digital_reach.{section}.deleted", {
        "company_id": company.id,
        "resource_id": record_id,
    })
    db.commit()
    return company_envelope({"deleted": True, "record_id": record_id}, company)


def _workflow_records(company: Company, section: str) -> list[dict[str, Any]]:
    metadata = company.company_metadata or {}
    if not isinstance(metadata, dict):
        raise HTTPException(409, "Company metadata is not a valid object")
    digital_reach = metadata.get("digital_reach", {})
    if not isinstance(digital_reach, dict):
        raise HTTPException(409, "Digital Reach metadata is not a valid object")
    records = digital_reach.get(section, [])
    if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
        raise HTTPException(409, f"Digital Reach {section} records are not a valid list")
    return [dict(record) for record in records]


def _validated_workflow_record(section: str, data: Dict[str, Any]) -> dict[str, Any]:
    input_model = WORKFLOW_INPUTS.get(section)
    if input_model is None:
        raise HTTPException(404, "Digital Reach workflow not found")
    try:
        return input_model.model_validate(data).model_dump(mode="json", exclude_none=True)
    except PydanticValidationError as error:
        raise HTTPException(
            status_code=422,
            detail=error.errors(include_context=False, include_input=False, include_url=False),
        ) from error


def _save_workflow_records(
    db: Session,
    company: Company,
    actor: User,
    request: Request,
    section: str,
    records: list[dict[str, Any]],
    action: str,
    audit_details: dict[str, Any],
) -> None:
    metadata = dict(company.company_metadata or {})
    digital_reach = dict(metadata.get("digital_reach") or {})
    digital_reach[section] = records
    metadata["digital_reach"] = digital_reach
    company.company_metadata = metadata
    write_ceo_audit(
        db,
        actor,
        request,
        f"digital_reach.{section}.{action}",
        {"company_id": company.id, **audit_details},
    )
    db.commit()


@router.get("/workflows/{section}")
def list_workflow_records(
    company_id: int,
    section: str,
    db: Session = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    if section not in WORKFLOW_INPUTS:
        raise HTTPException(404, "Digital Reach workflow not found")
    company = _company(db, company_id)
    records = _workflow_records(company, section)
    records = [
        {**record, "id": str(record.get("id") or f"legacy-{index}")}
        for index, record in enumerate(records)
    ]
    return company_envelope(
        {section: records, "total": len(records), "page": 1, "page_size": len(records)},
        company,
    )


@router.get("/workflow-scopes")
def list_workflow_scopes(
    company_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_super_admin),
):
    company = _company(db, company_id)
    brands = (
        db.query(Brand)
        .filter(Brand.company_id == company.id, Brand.is_active.is_(True))
        .order_by(Brand.name.asc(), Brand.id.asc())
        .all()
    )
    branches = (
        db.query(Branch)
        .filter(
            Branch.company_id == company.id,
            Branch.is_deleted.is_(False),
            Branch.is_active.is_(True),
        )
        .order_by(Branch.name.asc(), Branch.id.asc())
        .all()
    )
    return company_envelope(
        {
            "brands": [{"id": brand.id, "name": brand.name} for brand in brands],
            "branches": [
                {"id": branch.id, "name": branch.name, "brand_id": branch.brand_id}
                for branch in branches
            ],
        },
        company,
    )


@router.post("/workflows/{section}", status_code=201)
def create_workflow_record(
    company_id: int,
    section: str,
    payload: RecordPayload,
    request: Request,
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
):
    if section not in WORKFLOW_INPUTS:
        raise HTTPException(404, "Digital Reach workflow not found")
    company = _company(db, company_id, for_update=True)
    record = _validated_workflow_record(section, payload.data)
    _validate_scope(db, company, record)
    records = _workflow_records(company, section)
    if len(records) >= MAX_WORKFLOW_RECORDS:
        raise HTTPException(409, f"A Company may have at most {MAX_WORKFLOW_RECORDS} {section} records")
    timestamp = datetime.now(timezone.utc).isoformat()
    record.update({"id": uuid4().hex, "created_at": timestamp, "updated_at": timestamp})
    records = [
        {**item, "id": item.get("id") or uuid4().hex}
        for item in records
    ]
    records.append(record)
    _save_workflow_records(
        db,
        company,
        actor,
        request,
        section,
        records,
        "created",
        {"resource_id": record["id"], "after": record},
    )
    return company_envelope({WORKFLOW_SINGULARS[section]: record}, company)


@router.put("/workflows/{section}/{record_id}")
def update_workflow_record(
    company_id: int,
    section: str,
    payload: RecordPayload,
    request: Request,
    record_id: str = Path(min_length=1, max_length=80),
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
):
    if section not in WORKFLOW_INPUTS:
        raise HTTPException(404, "Digital Reach workflow not found")
    company = _company(db, company_id, for_update=True)
    records = _workflow_records(company, section)
    index = next(
        (
            i
            for i, record in enumerate(records)
            if str(record.get("id") or f"legacy-{i}") == record_id
        ),
        None,
    )
    if index is None:
        raise HTTPException(404, f"Digital Reach {section} record not found")
    record = _validated_workflow_record(section, payload.data)
    _validate_scope(db, company, record)
    before = records[index]
    timestamp = datetime.now(timezone.utc).isoformat()
    record.update(
        {
            "id": before.get("id") or uuid4().hex,
            "created_at": before.get("created_at") or timestamp,
            "updated_at": timestamp,
        }
    )
    records = [
        {**item, "id": item.get("id") or uuid4().hex}
        for item in records
    ]
    records[index] = record
    _save_workflow_records(
        db,
        company,
        actor,
        request,
        section,
        records,
        "updated",
        {"resource_id": record_id, "before": before, "after": record},
    )
    return company_envelope({WORKFLOW_SINGULARS[section]: record}, company)


@router.delete("/workflows/{section}/{record_id}")
def delete_workflow_record(
    company_id: int,
    section: str,
    request: Request,
    record_id: str = Path(min_length=1, max_length=80),
    db: Session = Depends(get_db),
    actor: User = Depends(require_super_admin),
):
    if section not in WORKFLOW_INPUTS:
        raise HTTPException(404, "Digital Reach workflow not found")
    company = _company(db, company_id, for_update=True)
    records = _workflow_records(company, section)
    index = next(
        (
            i
            for i, record in enumerate(records)
            if str(record.get("id") or f"legacy-{i}") == record_id
        ),
        None,
    )
    if index is None:
        raise HTTPException(404, f"Digital Reach {section} record not found")
    deleted = records.pop(index)
    _save_workflow_records(
        db,
        company,
        actor,
        request,
        section,
        [{**item, "id": item.get("id") or uuid4().hex} for item in records],
        "deleted",
        {"resource_id": record_id, "before": deleted},
    )
    return company_envelope({"deleted": True, "record_id": record_id}, company)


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
    serialized = _serialize(row)
    allowed = set(DigitalAccountInput.model_fields)
    merged = {
        key: serialized.get(key)
        for key in allowed
        if key in serialized and serialized.get(key) is not None
    }
    merged.update(payload.data)
    merged.pop("company_id", None)
    data = _validated_normalized_record("accounts", merged)
    data.pop("company_id", None)
    _validate_scope(db, company, data)
    before = _serialize(row)
    for key, value in data.items():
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


@router.put("/team/{record_id}")
def update_team_assignment(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                           db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalTeamAssignment, db, company_id, record_id, payload, request, actor, "team")


@router.delete("/team/{record_id}")
def delete_team_assignment(company_id: int, record_id: int, request: Request,
                           db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalTeamAssignment, db, company_id, record_id, request, actor, "team")


@router.get("/campaigns")
def list_campaigns(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalCampaign, db, company.id, 1, 100)
    return company_envelope({"campaigns": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/campaigns")
def create_campaign(company_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalCampaign, db, _company(db, company_id), payload, request, actor, section="campaigns")


@router.put("/campaigns/{record_id}")
def update_campaign(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalCampaign, db, company_id, record_id, payload, request, actor, "campaigns")


@router.delete("/campaigns/{record_id}")
def delete_campaign(company_id: int, record_id: int, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalCampaign, db, company_id, record_id, request, actor, "campaigns")


@router.get("/content")
def list_content(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalContentItem, db, company.id, 1, 100)
    return company_envelope({"content": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/content")
def create_content(company_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalContentItem, db, _company(db, company_id), payload, request, actor, section="content")


@router.put("/content/{record_id}")
def update_content(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalContentItem, db, company_id, record_id, payload, request, actor, "content")


@router.delete("/content/{record_id}")
def delete_content(company_id: int, record_id: int, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalContentItem, db, company_id, record_id, request, actor, "content")


@router.get("/metrics")
def list_metrics(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalMetricObservation, db, company.id, 1, 100)
    return company_envelope({"metrics": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/metrics")
def create_metric(company_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalMetricObservation, db, _company(db, company_id), payload, request, actor, section="metrics")


@router.put("/metrics/{record_id}")
def update_metric(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalMetricObservation, db, company_id, record_id, payload, request, actor, "metrics")


@router.delete("/metrics/{record_id}")
def delete_metric(company_id: int, record_id: int, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalMetricObservation, db, company_id, record_id, request, actor, "metrics")


@router.get("/reviews")
def list_reviews(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalReview, db, company.id, 1, 100)
    return company_envelope({"reviews": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/reviews")
def create_review(company_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalReview, db, _company(db, company_id), payload, request, actor, section="reviews")


@router.put("/reviews/{record_id}")
def update_review(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalReview, db, company_id, record_id, payload, request, actor, "reviews")


@router.delete("/reviews/{record_id}")
def delete_review(company_id: int, record_id: int, request: Request,
                  db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalReview, db, company_id, record_id, request, actor, "reviews")


@router.get("/websites")
def list_websites(company_id: int, db: Session = Depends(get_db), _: User = Depends(require_super_admin)):
    company = _company(db, company_id)
    rows, total = _list(DigitalWebsite, db, company.id, 1, 100)
    return company_envelope({"websites": [_serialize(row) for row in rows], "total": total}, company)


@router.post("/websites")
def create_website(company_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _crud(DigitalWebsite, db, _company(db, company_id), payload, request, actor, section="websites")


@router.put("/websites/{record_id}")
def update_website(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalWebsite, db, company_id, record_id, payload, request, actor, "websites")


@router.delete("/websites/{record_id}")
def delete_website(company_id: int, record_id: int, request: Request,
                   db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalWebsite, db, company_id, record_id, request, actor, "websites")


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


@router.put("/approvals/{record_id}")
def update_approval(company_id: int, record_id: int, payload: RecordPayload, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _update_normalized(DigitalApproval, db, company_id, record_id, payload, request, actor, "approvals")


@router.delete("/approvals/{record_id}")
def delete_approval(company_id: int, record_id: int, request: Request,
                    db: Session = Depends(get_db), actor: User = Depends(require_super_admin)):
    return _delete_normalized(DigitalApproval, db, company_id, record_id, request, actor, "approvals")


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
