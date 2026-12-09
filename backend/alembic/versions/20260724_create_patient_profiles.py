"""create patient profiles table

Revision ID: 20260724_patient_profiles
Revises: 20260724_add_doctor_audit_logs_phase4
Create Date: 2026-07-24 00:00:00.000000

"""

from alembic import op
import sqlalchemy as sa


revision = "20260724_patient_profiles"
down_revision = "20260724_add_doctor_audit_logs_phase4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "patient_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("patient_id", sa.Integer(), nullable=True),
        sa.Column("patient_code", sa.String(length=64), nullable=False),
        sa.Column("full_name", sa.String(length=255), nullable=False),
        sa.Column("mobile", sa.String(length=20), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("otp_verification", sa.Boolean(), nullable=False),
        sa.Column("referring_doctor_id", sa.Integer(), nullable=True),
        sa.Column("family_members_json", sa.JSON(), nullable=False),
        sa.Column("password", sa.String(length=255), nullable=False),
        sa.Column("otp_code", sa.String(length=8), nullable=True),
        sa.Column("otp_expires_at", sa.DateTime(), nullable=True),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("family_group", sa.String(length=64), nullable=True),
        sa.Column("wallet_balance", sa.Float(), nullable=False),
        sa.Column("cashback_percent", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["patient_id"], ["customers.id"]),
        sa.ForeignKeyConstraint(["referring_doctor_id"], ["staff.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_patient_profiles_id", "patient_profiles", ["id"])
    op.create_index(
        "ix_patient_profiles_patient_id",
        "patient_profiles",
        ["patient_id"],
        unique=True,
    )
    op.create_index(
        "ix_patient_profiles_patient_code",
        "patient_profiles",
        ["patient_code"],
        unique=True,
    )
    op.create_index(
        "ix_patient_profiles_mobile",
        "patient_profiles",
        ["mobile"],
        unique=True,
    )
    op.create_index(
        "ix_patient_profiles_referring_doctor_id",
        "patient_profiles",
        ["referring_doctor_id"],
    )
    op.create_index("ix_patient_profiles_family_group", "patient_profiles", ["family_group"])


def downgrade() -> None:
    op.drop_index("ix_patient_profiles_family_group", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_referring_doctor_id", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_mobile", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_patient_code", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_patient_id", table_name="patient_profiles")
    op.drop_index("ix_patient_profiles_id", table_name="patient_profiles")
    op.drop_table("patient_profiles")
