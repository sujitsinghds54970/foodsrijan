"""Add branch profile fields required by the Company CEO workspace."""

from alembic import op
import sqlalchemy as sa

revision = "20261110_add_branch_workspace_fields"
down_revision = "20261110_add_branch_code"
branch_labels = None
depends_on = None


_BRANCH_FIELDS = (
    sa.Column("opening_hours", sa.String(length=500), nullable=True),
    sa.Column("facilities", sa.Text(), nullable=True),
    sa.Column("logo_url", sa.Text(), nullable=True),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("branches"):
        raise RuntimeError("Cannot add workspace fields: branches table does not exist.")

    existing_columns = {column["name"] for column in inspector.get_columns("branches")}
    for column in _BRANCH_FIELDS:
        if column.name not in existing_columns:
            op.add_column("branches", column)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("branches"):
        return

    existing_columns = {column["name"] for column in inspector.get_columns("branches")}
    for column_name in ("logo_url", "facilities", "opening_hours"):
        if column_name in existing_columns:
            op.drop_column("branches", column_name)
