"""Add branch scope to activity logs."""

from alembic import op
import sqlalchemy as sa

revision = "20261110_add_activity_logs_branch_id"
down_revision = "20260930_managed_attendance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("activity_logs"):
        raise RuntimeError("Cannot add branch_id: activity_logs table does not exist.")
    if "branch_id" not in {column["name"] for column in inspector.get_columns("activity_logs")}:
        op.add_column(
            "activity_logs",
            sa.Column("branch_id", sa.Integer(), sa.ForeignKey("branches.id"), nullable=True),
        )


def downgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if inspector.has_table("activity_logs") and "branch_id" in {
        column["name"] for column in inspector.get_columns("activity_logs")
    }:
        op.drop_column("activity_logs", "branch_id")
