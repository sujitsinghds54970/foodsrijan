from datetime import date
from decimal import Decimal
from typing import Literal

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
