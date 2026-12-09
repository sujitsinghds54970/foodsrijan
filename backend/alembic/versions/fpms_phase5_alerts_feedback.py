"""Add performance anomaly alerts and guest feedback.

Revision ID: fpms_phase5_alerts_feedback
Revises: fpms_phase1_foundation
"""
from alembic import op
import sqlalchemy as sa


revision = "fpms_phase5_alerts_feedback"
down_revision = "fpms_phase1_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "performance_coaching_alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("metric_name", sa.String(length=16), nullable=False),
        sa.Column("drop_percentage", sa.Numeric(6, 2), nullable=False),
        sa.Column("baseline_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("recent_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("baseline_start_date", sa.Date(), nullable=False),
        sa.Column("baseline_end_date", sa.Date(), nullable=False),
        sa.Column("recent_start_date", sa.Date(), nullable=False),
        sa.Column("recent_end_date", sa.Date(), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False, server_default="detected"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("resolved_at", sa.DateTime(), nullable=True),
        sa.Column("resolved_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.CheckConstraint(
            "metric_name IN ('splh', 'cplh')",
            name="ck_performance_alert_metric",
        ),
        sa.CheckConstraint(
            "drop_percentage > 15 AND drop_percentage <= 100",
            name="ck_performance_alert_drop_range",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'resolved')",
            name="ck_performance_alert_status",
        ),
        sa.CheckConstraint(
            "source IN ('detected', 'simulated')",
            name="ck_performance_alert_source",
        ),
    )
    for column in ("company_id", "outlet_id", "user_id"):
        op.create_index(
            f"ix_performance_coaching_alerts_{column}",
            "performance_coaching_alerts",
            [column],
        )
    op.create_index(
        "ux_performance_pending_alert_staff_metric",
        "performance_coaching_alerts",
        ["company_id", "outlet_id", "user_id", "metric_name"],
        unique=True,
        postgresql_where=sa.text("status = 'pending'"),
        sqlite_where=sa.text("status = 'pending'"),
    )
    op.create_index(
        "ix_performance_alert_outlet_status",
        "performance_coaching_alerts",
        ["company_id", "outlet_id", "status", "created_at"],
    )

    op.create_table(
        "performance_guest_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("csat_score", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("date", sa.Date(), nullable=False),
        sa.CheckConstraint(
            "csat_score BETWEEN 1 AND 5",
            name="ck_performance_guest_feedback_csat_range",
        ),
    )
    for column in ("company_id", "user_id", "outlet_id", "date"):
        op.create_index(
            f"ix_performance_guest_feedback_{column}",
            "performance_guest_feedback",
            [column],
        )
    op.create_index(
        "ix_performance_guest_feedback_staff_date",
        "performance_guest_feedback",
        ["company_id", "outlet_id", "user_id", "date"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_performance_guest_feedback_staff_date",
        table_name="performance_guest_feedback",
    )
    for column in ("company_id", "user_id", "outlet_id", "date"):
        op.drop_index(
            f"ix_performance_guest_feedback_{column}",
            table_name="performance_guest_feedback",
        )
    op.drop_table("performance_guest_feedback")

    op.drop_index(
        "ix_performance_alert_outlet_status",
        table_name="performance_coaching_alerts",
    )
    op.drop_index(
        "ux_performance_pending_alert_staff_metric",
        table_name="performance_coaching_alerts",
    )
    for column in ("company_id", "outlet_id", "user_id"):
        op.drop_index(
            f"ix_performance_coaching_alerts_{column}",
            table_name="performance_coaching_alerts",
        )
    op.drop_table("performance_coaching_alerts")
