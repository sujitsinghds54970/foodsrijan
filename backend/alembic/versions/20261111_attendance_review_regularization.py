"""Flag location exceptions and add managed attendance regularizations.

Revision ID: 20261111_att_review
Revises: 20261111_staff_selfie
"""
from alembic import op
import sqlalchemy as sa


revision = "20261111_att_review"
down_revision = "20261111_staff_selfie"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("managed_attendance_records")}
    if "review_status" not in columns:
        op.add_column(
            "managed_attendance_records",
            sa.Column("review_status", sa.String(length=16), nullable=False, server_default="valid"),
        )

    punch_checks = {
        constraint["name"]
        for constraint in inspector.get_check_constraints("attendance_punch_records")
    }
    if "ck_attendance_punch_status" in punch_checks:
        op.drop_constraint("ck_attendance_punch_status", "attendance_punch_records", type_="check")
    op.create_check_constraint(
        "ck_attendance_punch_status",
        "attendance_punch_records",
        "status IN ('valid', 'flagged', 'rejected')",
    )

    if "managed_attendance_regularizations" not in inspector.get_table_names():
        op.create_table(
            "managed_attendance_regularizations",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id"), nullable=False),
            sa.Column("outlet_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=False),
            sa.Column("staff_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("work_date", sa.Date(), nullable=False),
            sa.Column("requested_clock_in", sa.DateTime(), nullable=True),
            sa.Column("requested_clock_out", sa.DateTime(), nullable=True),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
            sa.Column("reviewed_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("reviewed_at", sa.DateTime(), nullable=True),
            sa.Column("review_note", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.func.now()),
        )
    op.create_index(
        "ix_managed_attendance_regularization_scope_status",
        "managed_attendance_regularizations",
        ["company_id", "outlet_id", "status"],
    )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if "managed_attendance_regularizations" in inspector.get_table_names():
        op.drop_index(
            "ix_managed_attendance_regularization_scope_status",
            table_name="managed_attendance_regularizations",
        )
        op.drop_table("managed_attendance_regularizations")

    punch_checks = {
        constraint["name"]
        for constraint in sa.inspect(op.get_bind()).get_check_constraints("attendance_punch_records")
    }
    if "ck_attendance_punch_status" in punch_checks:
        op.drop_constraint("ck_attendance_punch_status", "attendance_punch_records", type_="check")
    op.create_check_constraint(
        "ck_attendance_punch_status",
        "attendance_punch_records",
        "status IN ('valid', 'rejected')",
    )
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("managed_attendance_records")}
    if "review_status" in columns:
        op.drop_column("managed_attendance_records", "review_status")
