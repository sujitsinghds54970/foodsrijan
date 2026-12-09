"""Add manager practical sign-off audit data.

Revision ID: 20261114_academy_mgr
Revises: 20261113_academy
"""
from alembic import op
import sqlalchemy as sa


revision = "20261114_academy_mgr"
down_revision = "20261113_academy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "training_employee_competencies",
        sa.Column("assessed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.add_column(
        "training_employee_competencies",
        sa.Column(
            "assessment_checklist",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
    )
    op.add_column(
        "training_employee_competencies",
        sa.Column("is_signed_off", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.create_index(
        "ix_training_employee_competencies_assessed_by",
        "training_employee_competencies",
        ["assessed_by"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_training_employee_competencies_assessed_by",
        table_name="training_employee_competencies",
    )
    op.drop_column("training_employee_competencies", "is_signed_off")
    op.drop_column("training_employee_competencies", "assessment_checklist")
    op.drop_column("training_employee_competencies", "assessed_by")
