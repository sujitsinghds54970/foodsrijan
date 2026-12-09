"""Add outlet tasks and company goals with progress history.

Revision ID: 20261111_workforce
Revises: 20261111_att_review
"""
from alembic import op
import sqlalchemy as sa


revision = "20261111_workforce"
down_revision = "20261111_att_review"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("assigned_to", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("due_date", sa.DateTime(), nullable=True),
        sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="pending"),
        sa.Column("proof_required", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("proof_photo_url", sa.String(length=2048), nullable=True),
        sa.Column("blocked_reason", sa.Text(), nullable=True),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint(
            "status IN ('pending', 'in_progress', 'completed', 'blocked')",
            name="ck_tasks_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="ck_tasks_priority",
        ),
    )
    op.create_index(
        "ix_tasks_outlet_status_due", "tasks",
        ["company_id", "outlet_id", "status", "due_date"],
    )
    op.create_index("ix_tasks_assignee_status", "tasks", ["assigned_to", "status"])

    op.create_table(
        "goals",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("assigned_to", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("metric_type", sa.String(length=40), nullable=False),
        sa.Column("target_value", sa.Float(), nullable=False),
        sa.Column("current_value", sa.Float(), nullable=False, server_default="0"),
        sa.Column("deadline", sa.Date(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("target_value > 0", name="ck_goals_target_positive"),
        sa.CheckConstraint("current_value >= 0", name="ck_goals_current_nonnegative"),
        sa.CheckConstraint(
            "status IN ('active', 'completed', 'cancelled')",
            name="ck_goals_status",
        ),
    )
    op.create_index(
        "ix_goals_company_status_deadline", "goals", ["company_id", "status", "deadline"],
    )
    op.create_index("ix_goals_assignee_status", "goals", ["assigned_to", "status"])

    op.create_table(
        "goal_progress_updates",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("goal_id", sa.Integer(), sa.ForeignKey("goals.id"), nullable=False),
        sa.Column("updated_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("current_value", sa.Float(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("proof_photo_url", sa.String(length=2048), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("current_value >= 0", name="ck_goal_updates_current_nonnegative"),
    )
    op.create_index(
        "ix_goal_progress_goal_created", "goal_progress_updates", ["goal_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_goal_progress_goal_created", table_name="goal_progress_updates")
    op.drop_table("goal_progress_updates")
    op.drop_index("ix_goals_assignee_status", table_name="goals")
    op.drop_index("ix_goals_company_status_deadline", table_name="goals")
    op.drop_table("goals")
    op.drop_index("ix_tasks_assignee_status", table_name="tasks")
    op.drop_index("ix_tasks_outlet_status_due", table_name="tasks")
    op.drop_table("tasks")
