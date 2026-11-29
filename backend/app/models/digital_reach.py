from sqlalchemy import (
    Column, Date, DateTime, DECIMAL, ForeignKey, Index, Integer,
    JSON, String, Text, Boolean,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.database import Base


class DigitalAsset(Base):
    __tablename__ = "digital_assets"
    __table_args__ = (
        Index("ix_digital_assets_company_scope", "company_id", "brand_id", "branch_id"),
        Index("ix_digital_assets_status", "status"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    category = Column(String(40), nullable=False)
    platform = Column(String(80), nullable=False)
    name = Column(String(160), nullable=False)
    public_handle = Column(String(254), nullable=True)
    official_url = Column(String(2048), nullable=True)
    login_identifier = Column(String(254), nullable=True)
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    manager_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    status = Column(String(32), nullable=False, default="not_connected")
    credential_ref = Column(String(255), nullable=True)
    oauth_provider = Column(String(80), nullable=True)
    oauth_status = Column(String(32), nullable=True)
    account_metadata = Column("metadata", JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())

    company = relationship("Company")
    brand = relationship("Brand")
    branch = relationship("Branch")
    owner = relationship("User", foreign_keys=[owner_user_id])
    manager = relationship("User", foreign_keys=[manager_user_id])


class DigitalTeamAssignment(Base):
    __tablename__ = "digital_team_assignments"
    __table_args__ = (Index("ix_digital_team_company_user", "company_id", "user_id"),)

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    responsibility = Column(String(80), nullable=False)
    escalation_level = Column(Integer, nullable=False, default=1)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class DigitalCampaign(Base):
    __tablename__ = "digital_campaigns"
    __table_args__ = (Index("ix_digital_campaign_company_dates", "company_id", "starts_at", "ends_at"),)

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    name = Column(String(160), nullable=False)
    objective = Column(String(80), nullable=False)
    channel = Column(String(80), nullable=False)
    status = Column(String(32), nullable=False, default="draft")
    budget_amount = Column(DECIMAL(18, 2), nullable=False, default=0)
    actual_spend = Column(DECIMAL(18, 2), nullable=False, default=0)
    attributable_revenue = Column(DECIMAL(18, 2), nullable=False, default=0)
    starts_at = Column(Date, nullable=True)
    ends_at = Column(Date, nullable=True)
    approval_status = Column(String(32), nullable=False, default="draft")
    created_by = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class DigitalContentItem(Base):
    __tablename__ = "digital_content_items"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    title = Column(String(200), nullable=False)
    channel = Column(String(80), nullable=False)
    format = Column(String(80), nullable=True)
    status = Column(String(32), nullable=False, default="idea")
    scheduled_at = Column(DateTime, nullable=True)
    published_at = Column(DateTime, nullable=True)
    content_body = Column(Text, nullable=True)
    approval_status = Column(String(32), nullable=False, default="draft")
    owner_user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class DigitalMetricObservation(Base):
    __tablename__ = "digital_metric_observations"
    __table_args__ = (
        Index("ix_digital_metric_company_source", "company_id", "source", "observed_at"),
    )

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("digital_assets.id"), nullable=True)
    campaign_id = Column(Integer, ForeignKey("digital_campaigns.id"), nullable=True)
    source = Column(String(80), nullable=False)
    reporting_mode = Column(String(32), nullable=False, default="manual")
    window_start = Column(Date, nullable=True)
    window_end = Column(Date, nullable=True)
    metrics = Column(JSON, nullable=False, default=dict)
    sync_status = Column(String(32), nullable=False, default="data_available")
    sync_error = Column(Text, nullable=True)
    observed_at = Column(DateTime, nullable=False, server_default=func.now())


class DigitalReview(Base):
    __tablename__ = "digital_reviews"
    __table_args__ = (Index("ix_digital_reviews_company_status", "company_id", "status"),)

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    asset_id = Column(Integer, ForeignKey("digital_assets.id"), nullable=True)
    platform = Column(String(80), nullable=False)
    external_review_id = Column(String(255), nullable=True)
    author_name = Column(String(160), nullable=True)
    rating = Column(DECIMAL(3, 1), nullable=True)
    review_text = Column(Text, nullable=True)
    status = Column(String(32), nullable=False, default="open")
    response_text = Column(Text, nullable=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())


class DigitalWebsite(Base):
    __tablename__ = "digital_websites"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    branch_id = Column(Integer, ForeignKey("branches.id"), nullable=True)
    name = Column(String(160), nullable=False)
    domain = Column(String(253), nullable=True)
    template_key = Column(String(80), nullable=True)
    status = Column(String(32), nullable=False, default="draft")
    draft_content = Column(JSON, nullable=True)
    published_content = Column(JSON, nullable=True)
    draft_version = Column(Integer, nullable=False, default=1)
    published_version = Column(Integer, nullable=True)
    domain_verified = Column(Boolean, nullable=False, default=False)
    verification_method = Column(String(40), nullable=True)
    deployment_history = Column(JSON, nullable=True)
    created_at = Column(DateTime, nullable=False, server_default=func.now())
    updated_at = Column(DateTime, nullable=False, server_default=func.now(), onupdate=func.now())


class DigitalApproval(Base):
    __tablename__ = "digital_approvals"

    id = Column(Integer, primary_key=True)
    company_id = Column(Integer, ForeignKey("companies.id"), nullable=False)
    brand_id = Column(Integer, ForeignKey("brands.id"), nullable=True)
    entity_type = Column(String(80), nullable=False)
    entity_id = Column(Integer, nullable=False)
    action = Column(String(80), nullable=False)
    status = Column(String(32), nullable=False, default="pending")
    requester_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    approver_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    decision_reason = Column(Text, nullable=True)
    requested_at = Column(DateTime, nullable=False, server_default=func.now())
    decided_at = Column(DateTime, nullable=True)
