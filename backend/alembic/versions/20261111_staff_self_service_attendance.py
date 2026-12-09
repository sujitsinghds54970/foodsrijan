"""Add profile photo alignment and geotagged attendance punch evidence.

Revision ID: 20261111_staff_selfie
Revises: 20261111_reconcile_staff_profile_columns
"""
from alembic import op
import sqlalchemy as sa


revision = "20261111_staff_selfie"
down_revision = "20261111_reconcile_staff_profile_columns"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing_columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("managed_attendance_records")
    }
    for column in (
        sa.Column("in_selfie_url", sa.String(length=2048), nullable=True),
        sa.Column("out_selfie_url", sa.String(length=2048), nullable=True),
        sa.Column("in_distance_meters", sa.Float(), nullable=True),
        sa.Column("out_distance_meters", sa.Float(), nullable=True),
    ):
        if column.name not in existing_columns:
            op.add_column("managed_attendance_records", column)

    if "attendance_punch_records" not in sa.inspect(op.get_bind()).get_table_names():
        op.create_table(
            "attendance_punch_records",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
            sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
            sa.Column(
                "attendance_id",
                sa.Integer(),
                sa.ForeignKey("managed_attendance_records.id"),
                nullable=True,
            ),
            sa.Column("punch_type", sa.String(length=3), nullable=False),
            sa.Column("timestamp", sa.DateTime(), nullable=False),
            sa.Column("latitude", sa.Float(), nullable=False),
            sa.Column("longitude", sa.Float(), nullable=False),
            sa.Column("distance_from_outlet", sa.Float(), nullable=False),
            sa.Column("selfie_url", sa.String(length=2048), nullable=False),
            sa.Column("status", sa.String(length=8), nullable=False),
            sa.Column("rejection_reason", sa.String(length=255), nullable=True),
            sa.CheckConstraint("punch_type IN ('in', 'out')", name="ck_attendance_punch_type"),
            sa.CheckConstraint("status IN ('valid', 'rejected')", name="ck_attendance_punch_status"),
            sa.CheckConstraint("distance_from_outlet >= 0", name="ck_attendance_punch_distance"),
        )
    op.create_index(
        "ix_attendance_punch_scope_time",
        "attendance_punch_records",
        ["company_id", "outlet_id", "timestamp"],
    )
    op.create_index(
        "ix_attendance_punch_user_time",
        "attendance_punch_records",
        ["user_id", "timestamp"],
    )


def downgrade() -> None:
    if "attendance_punch_records" in sa.inspect(op.get_bind()).get_table_names():
        op.drop_index("ix_attendance_punch_user_time", table_name="attendance_punch_records")
        op.drop_index("ix_attendance_punch_scope_time", table_name="attendance_punch_records")
        op.drop_table("attendance_punch_records")
    existing_columns = {
        column["name"]
        for column in sa.inspect(op.get_bind()).get_columns("managed_attendance_records")
    }
    for column_name in (
        "out_distance_meters",
        "in_distance_meters",
        "out_selfie_url",
        "in_selfie_url",
    ):
        if column_name in existing_columns:
            op.drop_column("managed_attendance_records", column_name)
