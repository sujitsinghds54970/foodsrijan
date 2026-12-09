"""Add company-scoped Academy automation rules.

Revision ID: 20261115_academy_auto
Revises: 20261114_academy_mgr
"""
from alembic import op
import sqlalchemy as sa


revision = "20261115_academy_auto"
down_revision = "20261114_academy_mgr"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "training_automation_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("role_name", sa.String(length=80), nullable=False),
        sa.Column(
            "program_id",
            sa.Integer(),
            sa.ForeignKey("training_programs.id"),
            nullable=False,
        ),
        sa.Column("due_days", sa.Integer(), nullable=False, server_default="30"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "due_days BETWEEN 0 AND 365",
            name="ck_training_automation_due_days",
        ),
        sa.UniqueConstraint(
            "company_id",
            "role_name",
            name="uq_training_automation_company_role",
        ),
    )
    op.create_index(
        "ix_training_automation_rules_company_id",
        "training_automation_rules",
        ["company_id"],
    )
    op.create_index(
        "ix_training_automation_rules_program_id",
        "training_automation_rules",
        ["program_id"],
    )
    op.create_index(
        "ix_training_automation_company_active",
        "training_automation_rules",
        ["company_id", "is_active"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_training_automation_company_active",
        table_name="training_automation_rules",
    )
    op.drop_index(
        "ix_training_automation_rules_program_id",
        table_name="training_automation_rules",
    )
    op.drop_index(
        "ix_training_automation_rules_company_id",
        table_name="training_automation_rules",
    )
    op.drop_table("training_automation_rules")
