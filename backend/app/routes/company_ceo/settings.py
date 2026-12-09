from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Company
from app.services.audit_service import write_ceo_audit
from app.services.file_storage import save_upload
from app.utils.guards import CompanyCeoContext, company_ceo_context


router = APIRouter(prefix="/company-ceo/settings", tags=["Company CEO Settings"])

SETTING_FIELDS = (
    "name",
    "tagline",
    "description",
    "logo_url",
    "banner_url",
    "website_url",
    "linkedin_url",
    "instagram_url",
    "facebook_url",
    "twitter_url",
    "youtube_url",
)
URL_FIELDS = (
    "logo_url",
    "banner_url",
    "website_url",
    "linkedin_url",
    "instagram_url",
    "facebook_url",
    "twitter_url",
    "youtube_url",
)


class CompanySettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=150)
    tagline: str | None = Field(default=None, max_length=255)
    description: str | None = Field(default=None, max_length=10000)
    logo_url: str | None = Field(default=None, max_length=2048)
    banner_url: str | None = Field(default=None, max_length=2048)
    website_url: str | None = Field(default=None, max_length=2048)
    linkedin_url: str | None = Field(default=None, max_length=2048)
    instagram_url: str | None = Field(default=None, max_length=2048)
    facebook_url: str | None = Field(default=None, max_length=2048)
    twitter_url: str | None = Field(default=None, max_length=2048)
    youtube_url: str | None = Field(default=None, max_length=2048)

    @model_validator(mode="after")
    def require_changes(self):
        if not self.model_fields_set:
            raise ValueError("Provide at least one company setting to update.")
        return self

    @field_validator("name", "tagline", "description", mode="before")
    @classmethod
    def trim_text(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator(*URL_FIELDS)
    @classmethod
    def validate_urls(cls, value: str | None, info):
        if value is None or value == "":
            return value
        if info.field_name in {"logo_url", "banner_url"} and value.startswith("/uploads/"):
            return value
        parsed = urlsplit(value)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("URLs must use http or https.")
        if parsed.hostname.lower() in {"localhost", "127.0.0.1"}:
            raise ValueError("Localhost URLs cannot be saved as company settings.")
        return value


def _serialize_company(company: Company) -> dict[str, Any]:
    return {field: getattr(company, field) for field in SETTING_FIELDS}


@router.get("")
def get_company_settings(context: CompanyCeoContext = Depends(company_ceo_context)):
    return {"company": _serialize_company(context.company)}


@router.put("")
def update_company_settings(
    payload: CompanySettingsUpdate,
    request: Request,
    context: CompanyCeoContext = Depends(company_ceo_context),
    db: Session = Depends(get_db),
):
    changes = payload.model_dump(exclude_unset=True)
    new_name = changes.get("name")
    if new_name is not None:
        if not new_name:
            raise HTTPException(status_code=422, detail="Company name cannot be empty.")
        duplicate = (
            db.query(Company.id)
            .filter(func.lower(Company.name) == new_name.lower(), Company.id != context.company_id)
            .first()
        )
        if duplicate:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="That company name is already in use.")

    for field, value in changes.items():
        if field in {"logo_url", "banner_url"} and value and value.startswith("/uploads/"):
            category = "company-logos" if field == "logo_url" else "company-banners"
            if not value.startswith(f"/uploads/{category}/{context.company_id}/"):
                raise HTTPException(status_code=422, detail=f"{field} must reference this company's uploaded asset.")
        if field in URL_FIELDS and value == "":
            value = None
        setattr(context.company, field, value)

    write_ceo_audit(
        db,
        context.user,
        request,
        "company.settings.updated",
        {"company_id": context.company_id, "updated_fields": sorted(changes)},
    )
    db.commit()
    db.refresh(context.company)
    return {"company": _serialize_company(context.company)}


@router.post("/logo")
async def upload_company_logo(
    file: UploadFile = File(...),
    context: CompanyCeoContext = Depends(company_ceo_context),
):
    asset = await save_upload(file, "company-logos", context.company_id)
    return {"asset": asset}


@router.post("/banner")
async def upload_company_banner(
    file: UploadFile = File(...),
    context: CompanyCeoContext = Depends(company_ceo_context),
):
    asset = await save_upload(file, "company-banners", context.company_id)
    return {"asset": asset}
