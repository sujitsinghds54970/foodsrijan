"""Add normalized Digital Reach entities.

Revision ID: 20261129_add_digital_reach
Revises: 20261127_phase_h_passkey_recovery_codes
"""

from alembic import op
import sqlalchemy as sa


revision = "20261129_add_digital_reach"
down_revision = "20261127_phase_h_passkey_recovery_codes"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "digital_assets",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("category", sa.String(40), nullable=False),
        sa.Column("platform", sa.String(80), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("public_handle", sa.String(254), nullable=True),
        sa.Column("official_url", sa.String(2048), nullable=True),
        sa.Column("login_identifier", sa.String(254), nullable=True),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("manager_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="not_connected"),
        sa.Column("credential_ref", sa.String(255), nullable=True),
        sa.Column("oauth_provider", sa.String(80), nullable=True),
        sa.Column("oauth_status", sa.String(32), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_digital_assets_company_scope", "digital_assets", ["company_id", "brand_id", "branch_id"])
    op.create_index("ix_digital_assets_status", "digital_assets", ["status"])

    op.create_table(
        "digital_team_assignments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("responsibility", sa.String(80), nullable=False),
        sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_digital_team_company_user", "digital_team_assignments", ["company_id", "user_id"])

    op.create_table(
        "digital_campaigns",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("objective", sa.String(80), nullable=False),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("budget_amount", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("actual_spend", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("attributable_revenue", sa.Numeric(18, 2), nullable=False, server_default="0"),
        sa.Column("starts_at", sa.Date(), nullable=True),
        sa.Column("ends_at", sa.Date(), nullable=True),
        sa.Column("approval_status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_digital_campaign_company_dates", "digital_campaigns", ["company_id", "starts_at", "ends_at"])

    op.create_table(
        "digital_content_items",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("channel", sa.String(80), nullable=False),
        sa.Column("format", sa.String(80), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="idea"),
        sa.Column("scheduled_at", sa.DateTime(), nullable=True),
        sa.Column("published_at", sa.DateTime(), nullable=True),
        sa.Column("content_body", sa.Text(), nullable=True),
        sa.Column("approval_status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("owner_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "digital_metric_observations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("digital_assets.id"), nullable=True),
        sa.Column("campaign_id", sa.Integer(), sa.ForeignKey("digital_campaigns.id"), nullable=True),
        sa.Column("source", sa.String(80), nullable=False),
        sa.Column("reporting_mode", sa.String(32), nullable=False, server_default="manual"),
        sa.Column("window_start", sa.Date(), nullable=True),
        sa.Column("window_end", sa.Date(), nullable=True),
        sa.Column("metrics", sa.JSON(), nullable=False),
        sa.Column("sync_status", sa.String(32), nullable=False, server_default="data_available"),
        sa.Column("sync_error", sa.Text(), nullable=True),
        sa.Column("observed_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_digital_metric_company_source", "digital_metric_observations", ["company_id", "source", "observed_at"])

    op.create_table(
        "digital_reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("asset_id", sa.Integer(), sa.ForeignKey("digital_assets.id"), nullable=True),
        sa.Column("platform", sa.String(80), nullable=False),
        sa.Column("external_review_id", sa.String(255), nullable=True),
        sa.Column("author_name", sa.String(160), nullable=True),
        sa.Column("rating", sa.Numeric(3, 1), nullable=True),
        sa.Column("review_text", sa.Text(), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="open"),
        sa.Column("response_text", sa.Text(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_digital_reviews_company_status", "digital_reviews", ["company_id", "status"])

    op.create_table(
        "digital_websites",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("domain", sa.String(253), nullable=True),
        sa.Column("template_key", sa.String(80), nullable=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="draft"),
        sa.Column("draft_content", sa.JSON(), nullable=True),
        sa.Column("published_content", sa.JSON(), nullable=True),
        sa.Column("draft_version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("published_version", sa.Integer(), nullable=True),
        sa.Column("domain_verified", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("verification_method", sa.String(40), nullable=True),
        sa.Column("deployment_history", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
    )

    op.create_table(
        "digital_approvals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("brand_id", sa.Integer(), sa.ForeignKey("brands.id"), nullable=True),
        sa.Column("entity_type", sa.String(80), nullable=False),
        sa.Column("entity_id", sa.Integer(), nullable=False),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("requester_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("approver_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("decision_reason", sa.Text(), nullable=True),
        sa.Column("requested_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("decided_at", sa.DateTime(), nullable=True),
    )


def downgrade():
    for table in (
        "digital_approvals",
        "digital_websites",
        "digital_reviews",
        "digital_metric_observations",
        "digital_content_items",
        "digital_campaigns",
        "digital_team_assignments",
        "digital_assets",
    ):
        op.drop_table(table)
