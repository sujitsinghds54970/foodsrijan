"""Reconcile legacy staff profile column names with the ORM."""

from alembic import op
import sqlalchemy as sa


revision = "20261111_reconcile_staff_profile_columns"
down_revision = "20261110_add_webauthn_credentials"
branch_labels = None
depends_on = None


def _rename_column_if_needed(table_name: str, old_name: str, new_name: str) -> None:
    columns = {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table_name)}
    if new_name in columns:
        return
    if old_name not in columns:
        raise RuntimeError(
            f"Cannot reconcile {table_name}: neither {old_name} nor {new_name} exists"
        )
    op.alter_column(table_name, old_name, new_column_name=new_name)


def upgrade() -> None:
    _rename_column_if_needed("staff_profiles", "staff_id", "staff_employee_id")
    _rename_column_if_needed(
        "staff_attendance_logs",
        "staff_profile_id",
        "StaffEmployee_profile_id",
    )


def downgrade() -> None:
    _rename_column_if_needed("staff_attendance_logs", "StaffEmployee_profile_id", "staff_profile_id")
    _rename_column_if_needed("staff_profiles", "staff_employee_id", "staff_id")
