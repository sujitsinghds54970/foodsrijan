from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Any

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator, model_validator


class DigitalReachWorkflowInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)


class DigitalPropertyInput(DigitalReachWorkflowInput):
    name: str = Field(min_length=1, max_length=160)
    type: str = Field(min_length=1, max_length=80)
    url: AnyHttpUrl | None = None
    status: Literal["planned", "active", "paused", "retired"] | None = None
    owner: str | None = Field(default=None, max_length=160)

    @field_validator("url")
    @classmethod
    def reject_url_credentials(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value and (value.username or value.password):
            raise ValueError("URLs must not contain credentials")
        return value


class DigitalBudgetInput(DigitalReachWorkflowInput):
    campaign: str = Field(min_length=1, max_length=160)
    period: str = Field(min_length=1, max_length=40)
    allocated_amount: Decimal = Field(ge=0, max_digits=18, decimal_places=2)
    spent_amount: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    revenue_amount: Decimal | None = Field(default=None, ge=0, max_digits=18, decimal_places=2)
    currency: str = Field(min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        return value.upper()


class DigitalSeoInput(DigitalReachWorkflowInput):
    keyword: str = Field(min_length=1, max_length=200)
    page_url: AnyHttpUrl | None = None
    search_volume: int | None = Field(default=None, ge=0)
    rank: int | None = Field(default=None, ge=0)
    impressions: int | None = Field(default=None, ge=0)
    clicks: int | None = Field(default=None, ge=0)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("page_url")
    @classmethod
    def reject_url_credentials(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value and (value.username or value.password):
            raise ValueError("URLs must not contain credentials")
        return value


class DigitalCompetitorInput(DigitalReachWorkflowInput):
    name: str = Field(min_length=1, max_length=160)
    website: AnyHttpUrl | None = None
    observed_on: date | None = None
    strengths: str | None = Field(default=None, max_length=2000)
    opportunities: str | None = Field(default=None, max_length=2000)

    @field_validator("website")
    @classmethod
    def reject_url_credentials(cls, value: AnyHttpUrl | None) -> AnyHttpUrl | None:
        if value and (value.username or value.password):
            raise ValueError("URLs must not contain credentials")
        return value


class DigitalStrategyInput(DigitalReachWorkflowInput):
    title: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=1, max_length=2000)
    owner: str | None = Field(default=None, max_length=160)
    start_date: date | None = None
    due_date: date | None = None
    status: Literal["planned", "in_progress", "blocked", "complete"] = "planned"
    success_measure: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def validate_date_order(self) -> "DigitalStrategyInput":
        if self.start_date and self.due_date and self.due_date < self.start_date:
            raise ValueError("Target date must be on or after the start date")
        return self


class DigitalAccountInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    category: str = Field(min_length=1, max_length=40)
    platform: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=160)
    public_handle: str | None = Field(default=None, max_length=254)
    official_url: AnyHttpUrl | None = None
    login_identifier: str | None = Field(default=None, max_length=254)
    owner_user_id: int | None = Field(default=None, ge=1)
    manager_user_id: int | None = Field(default=None, ge=1)
    status: Literal["not_connected", "connected", "data_delayed", "permission_denied", "integration_error", "manual"] = "not_connected"
    credential_ref: str | None = Field(default=None, max_length=255)
    oauth_provider: str | None = Field(default=None, max_length=80)
    oauth_status: str | None = Field(default=None, max_length=32)
    metadata: dict[str, Any] | None = None


class DigitalTeamInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    user_id: int = Field(ge=1)
    responsibility: str = Field(min_length=1, max_length=80)
    escalation_level: int = Field(default=1, ge=1, le=5)
    is_active: bool = True


class DigitalCampaignInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=160)
    objective: str = Field(min_length=1, max_length=80)
    channel: str = Field(min_length=1, max_length=80)
    status: Literal["draft", "active", "paused", "completed", "cancelled"] = "draft"
    budget_amount: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=2)
    actual_spend: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=2)
    attributable_revenue: Decimal = Field(default=Decimal("0"), ge=0, max_digits=18, decimal_places=2)
    starts_at: date | None = None
    ends_at: date | None = None
    approval_status: Literal["draft", "pending", "approved", "rejected"] = "draft"

    @model_validator(mode="after")
    def validate_dates(self) -> "DigitalCampaignInput":
        if self.starts_at and self.ends_at and self.ends_at < self.starts_at:
            raise ValueError("End date must be on or after start date")
        return self


class DigitalContentInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    title: str = Field(min_length=1, max_length=200)
    channel: str = Field(min_length=1, max_length=80)
    format: str | None = Field(default=None, max_length=80)
    status: Literal["idea", "draft", "review", "approved", "scheduled", "published", "cancelled"] = "idea"
    scheduled_at: datetime | None = None
    published_at: datetime | None = None
    content_body: str | None = None
    approval_status: Literal["draft", "pending", "approved", "rejected"] = "draft"
    owner_user_id: int | None = Field(default=None, ge=1)


class DigitalMetricInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    asset_id: int | None = Field(default=None, ge=1)
    campaign_id: int | None = Field(default=None, ge=1)
    source: str = Field(min_length=1, max_length=80)
    reporting_mode: Literal["manual", "provider", "import"] = "manual"
    window_start: date | None = None
    window_end: date | None = None
    metrics: dict[str, Any]
    sync_status: Literal["data_available", "pending", "failed", "stale"] = "data_available"
    sync_error: str | None = None


class DigitalReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    asset_id: int | None = Field(default=None, ge=1)
    platform: str = Field(min_length=1, max_length=80)
    external_review_id: str | None = Field(default=None, max_length=255)
    author_name: str | None = Field(default=None, max_length=160)
    rating: Decimal | None = Field(default=None, ge=0, le=5, max_digits=3, decimal_places=1)
    review_text: str | None = None
    status: Literal["open", "responded", "resolved", "hidden"] = "open"
    response_text: str | None = None
    reviewed_at: datetime | None = None


class DigitalWebsiteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    branch_id: int | None = Field(default=None, ge=1)
    name: str = Field(min_length=1, max_length=160)
    domain: str | None = Field(default=None, max_length=253)
    template_key: str | None = Field(default=None, max_length=80)
    status: Literal["draft", "published", "archived"] = "draft"
    draft_content: dict[str, Any] | None = None
    draft_version: int = Field(default=1, ge=1)


class DigitalApprovalInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    brand_id: int | None = Field(default=None, ge=1)
    entity_type: str = Field(min_length=1, max_length=80)
    entity_id: int = Field(ge=1)
    action: str = Field(min_length=1, max_length=80)
    status: Literal["pending", "approved", "rejected", "cancelled"] = "pending"
