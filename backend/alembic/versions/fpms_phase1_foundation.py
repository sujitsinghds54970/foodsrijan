"""Create FPMS Phase 1 performance tables.

Revision ID: fpms_phase1_foundation
Revises: 20261117_invoice_schema_compatibility
"""
from alembic import op
import sqlalchemy as sa


revision = "fpms_phase1_foundation"
down_revision = "20261117_invoice_schema_compatibility"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "performance_cycles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("role_name", sa.String(length=80), nullable=True),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.CheckConstraint("end_date >= start_date", name="ck_performance_cycle_dates"),
        sa.CheckConstraint(
            "status IN ('active', 'closed')",
            name="ck_performance_cycle_status",
        ),
    )
    op.create_index(
        "ix_performance_cycles_company_id",
        "performance_cycles",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_cycles_outlet_id",
        "performance_cycles",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_cycles_scope_status",
        "performance_cycles",
        ["company_id", "outlet_id", "role_name", "status", "start_date"],
    )

    op.create_table(
        "performance_role_kpis",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("kpi_name", sa.String(length=120), nullable=False),
        sa.Column("weight_percentage", sa.Numeric(5, 2), nullable=False),
        sa.Column("target_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.CheckConstraint(
            "weight_percentage BETWEEN 0 AND 100",
            name="ck_performance_kpi_weight_range",
        ),
        sa.CheckConstraint("target_value > 0", name="ck_performance_kpi_target_positive"),
        sa.UniqueConstraint(
            "company_id",
            "outlet_id",
            "role_name",
            "kpi_name",
            name="uq_performance_kpi_scope_role_name",
        ),
    )
    op.create_index(
        "ix_performance_role_kpis_company_id",
        "performance_role_kpis",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_role_kpis_outlet_id",
        "performance_role_kpis",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_role_kpis_scope_role",
        "performance_role_kpis",
        ["company_id", "outlet_id", "role_name"],
    )

    op.create_table(
        "performance_employee_goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("target_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("current_value", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("deadline", sa.Date(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("target_value > 0", name="ck_performance_goal_target_positive"),
        sa.CheckConstraint(
            "current_value >= 0",
            name="ck_performance_goal_current_nonnegative",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'achieved', 'missed')",
            name="ck_performance_goal_status",
        ),
    )
    op.create_index(
        "ix_performance_employee_goals_company_id",
        "performance_employee_goals",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_employee_goals_outlet_id",
        "performance_employee_goals",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_employee_goals_user_id",
        "performance_employee_goals",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_goals_staff_status",
        "performance_employee_goals",
        ["company_id", "outlet_id", "user_id", "status"],
    )

    op.create_table(
        "performance_daily_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("sales_handled", sa.Numeric(14, 2), nullable=False, server_default="0"),
        sa.Column("covers_handled", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("hours_worked", sa.Numeric(8, 2), nullable=False, server_default="0"),
        sa.Column("ticket_time_mins", sa.Numeric(8, 2), nullable=False, server_default="0"),
        sa.Column("order_accuracy_pct", sa.Numeric(5, 2), nullable=False, server_default="0"),
        sa.CheckConstraint(
            "sales_handled >= 0",
            name="ck_performance_sales_nonnegative",
        ),
        sa.CheckConstraint(
            "covers_handled >= 0",
            name="ck_performance_covers_nonnegative",
        ),
        sa.CheckConstraint(
            "hours_worked >= 0",
            name="ck_performance_hours_nonnegative",
        ),
        sa.CheckConstraint(
            "ticket_time_mins >= 0",
            name="ck_performance_ticket_time_nonnegative",
        ),
        sa.CheckConstraint(
            "order_accuracy_pct BETWEEN 0 AND 100",
            name="ck_performance_accuracy_range",
        ),
        sa.UniqueConstraint(
            "company_id",
            "outlet_id",
            "user_id",
            "date",
            name="uq_performance_snapshot_staff_day",
        ),
    )
    op.create_index(
        "ix_performance_daily_snapshots_company_id",
        "performance_daily_snapshots",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_daily_snapshots_outlet_id",
        "performance_daily_snapshots",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_daily_snapshots_user_id",
        "performance_daily_snapshots",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_daily_snapshots_date",
        "performance_daily_snapshots",
        ["date"],
    )
    op.create_index(
        "ix_performance_snapshots_staff_date",
        "performance_daily_snapshots",
        ["company_id", "outlet_id", "user_id", "date"],
    )

    op.create_table(
        "performance_employee_scorecards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "cycle_id",
            sa.Integer(),
            sa.ForeignKey("performance_cycles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("overall_score", sa.Numeric(8, 2), nullable=True),
        sa.Column("kpi_breakdown", sa.JSON(), nullable=False, server_default="[]"),
        sa.Column("manager_remarks", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="draft"),
        sa.CheckConstraint(
            "status IN ('draft', 'finalized')",
            name="ck_performance_scorecard_status",
        ),
        sa.UniqueConstraint(
            "company_id",
            "outlet_id",
            "user_id",
            "cycle_id",
            name="uq_performance_scorecard_staff_cycle",
        ),
    )
    op.create_index(
        "ix_performance_employee_scorecards_company_id",
        "performance_employee_scorecards",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_employee_scorecards_outlet_id",
        "performance_employee_scorecards",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_employee_scorecards_user_id",
        "performance_employee_scorecards",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_employee_scorecards_cycle_id",
        "performance_employee_scorecards",
        ["cycle_id"],
    )
    op.create_index(
        "ix_performance_scorecards_scope_role",
        "performance_employee_scorecards",
        ["company_id", "outlet_id", "role_name", "cycle_id"],
    )

    op.create_table(
        "performance_coaching_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("manager_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("feedback_type", sa.String(length=16), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("follow_up_date", sa.Date(), nullable=True),
        sa.CheckConstraint(
            "feedback_type IN ('positive', 'constructive')",
            name="ck_performance_coaching_feedback_type",
        ),
    )
    op.create_index(
        "ix_performance_coaching_records_company_id",
        "performance_coaching_records",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_coaching_records_outlet_id",
        "performance_coaching_records",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_coaching_records_user_id",
        "performance_coaching_records",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_coaching_records_date",
        "performance_coaching_records",
        ["date"],
    )
    op.create_index(
        "ix_performance_coaching_staff_date",
        "performance_coaching_records",
        ["company_id", "outlet_id", "user_id", "date"],
    )

    op.create_table(
        "performance_recognition_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("awarded_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("badge_name", sa.String(length=120), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
    )
    op.create_index(
        "ix_performance_recognition_records_company_id",
        "performance_recognition_records",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_recognition_records_outlet_id",
        "performance_recognition_records",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_recognition_records_user_id",
        "performance_recognition_records",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_recognition_records_date",
        "performance_recognition_records",
        ["date"],
    )
    op.create_index(
        "ix_performance_recognition_staff_date",
        "performance_recognition_records",
        ["company_id", "outlet_id", "user_id", "date"],
    )

    op.create_table(
        "performance_peer_feedback",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("given_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("feedback_text", sa.Text(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
    )
    op.create_index(
        "ix_performance_peer_feedback_company_id",
        "performance_peer_feedback",
        ["company_id"],
    )
    op.create_index(
        "ix_performance_peer_feedback_outlet_id",
        "performance_peer_feedback",
        ["outlet_id"],
    )
    op.create_index(
        "ix_performance_peer_feedback_user_id",
        "performance_peer_feedback",
        ["user_id"],
    )
    op.create_index(
        "ix_performance_peer_feedback_date",
        "performance_peer_feedback",
        ["date"],
    )
    op.create_index(
        "ix_performance_peer_feedback_staff_date",
        "performance_peer_feedback",
        ["company_id", "outlet_id", "user_id", "date"],
    )


def downgrade() -> None:
    for index_name in (
        "ix_performance_peer_feedback_staff_date",
        "ix_performance_peer_feedback_date",
        "ix_performance_peer_feedback_user_id",
        "ix_performance_peer_feedback_outlet_id",
        "ix_performance_peer_feedback_company_id",
    ):
        op.drop_index(index_name, table_name="performance_peer_feedback")
    op.drop_table("performance_peer_feedback")

    for index_name in (
        "ix_performance_recognition_staff_date",
        "ix_performance_recognition_records_date",
        "ix_performance_recognition_records_user_id",
        "ix_performance_recognition_records_outlet_id",
        "ix_performance_recognition_records_company_id",
    ):
        op.drop_index(index_name, table_name="performance_recognition_records")
    op.drop_table("performance_recognition_records")

    for index_name in (
        "ix_performance_coaching_staff_date",
        "ix_performance_coaching_records_date",
        "ix_performance_coaching_records_user_id",
        "ix_performance_coaching_records_outlet_id",
        "ix_performance_coaching_records_company_id",
    ):
        op.drop_index(index_name, table_name="performance_coaching_records")
    op.drop_table("performance_coaching_records")

    for index_name in (
        "ix_performance_scorecards_scope_role",
        "ix_performance_employee_scorecards_cycle_id",
        "ix_performance_employee_scorecards_user_id",
        "ix_performance_employee_scorecards_outlet_id",
        "ix_performance_employee_scorecards_company_id",
    ):
        op.drop_index(index_name, table_name="performance_employee_scorecards")
    op.drop_table("performance_employee_scorecards")

    for index_name in (
        "ix_performance_snapshots_staff_date",
        "ix_performance_daily_snapshots_date",
        "ix_performance_daily_snapshots_user_id",
        "ix_performance_daily_snapshots_outlet_id",
        "ix_performance_daily_snapshots_company_id",
    ):
        op.drop_index(index_name, table_name="performance_daily_snapshots")
    op.drop_table("performance_daily_snapshots")

    for index_name in (
        "ix_performance_goals_staff_status",
        "ix_performance_employee_goals_user_id",
        "ix_performance_employee_goals_outlet_id",
        "ix_performance_employee_goals_company_id",
    ):
        op.drop_index(index_name, table_name="performance_employee_goals")
    op.drop_table("performance_employee_goals")

    for index_name in (
        "ix_performance_role_kpis_scope_role",
        "ix_performance_role_kpis_outlet_id",
        "ix_performance_role_kpis_company_id",
    ):
        op.drop_index(index_name, table_name="performance_role_kpis")
    op.drop_table("performance_role_kpis")

    for index_name in (
        "ix_performance_cycles_scope_status",
        "ix_performance_cycles_outlet_id",
        "ix_performance_cycles_company_id",
    ):
        op.drop_index(index_name, table_name="performance_cycles")
    op.drop_table("performance_cycles")
