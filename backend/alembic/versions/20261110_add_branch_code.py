"""Add the branch code required by the branch model."""

from alembic import op
import sqlalchemy as sa

revision = "20261110_add_branch_code"
down_revision = "20261110_add_activity_logs_branch_id"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("branches"):
        raise RuntimeError("Cannot add branch_code: branches table does not exist.")

    columns = {column["name"]: column for column in inspector.get_columns("branches")}
    if "branch_code" not in columns:
        op.add_column("branches", sa.Column("branch_code", sa.String(length=20), nullable=True))

    op.execute(
        sa.text(
            "UPDATE branches "
            "SET branch_code = 'BR-' || CAST(id AS VARCHAR) "
            "WHERE branch_code IS NULL OR branch_code = ''"
        )
    )

    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("branches") as batch_op:
            batch_op.alter_column(
                "branch_code",
                existing_type=sa.String(length=20),
                nullable=False,
            )
    else:
        op.alter_column(
            "branches",
            "branch_code",
            existing_type=sa.String(length=20),
            nullable=False,
        )

    indexes = {index["name"] for index in inspector.get_indexes("branches")}
    if "ix_branches_branch_code" not in indexes:
        op.create_index("ix_branches_branch_code", "branches", ["branch_code"], unique=True)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("branches"):
        return

    indexes = {index["name"] for index in inspector.get_indexes("branches")}
    if "ix_branches_branch_code" in indexes:
        op.drop_index("ix_branches_branch_code", table_name="branches")

    columns = {column["name"] for column in inspector.get_columns("branches")}
    if "branch_code" not in columns:
        return
    if bind.dialect.name == "sqlite":
        with op.batch_alter_table("branches") as batch_op:
            batch_op.drop_column("branch_code")
    else:
        op.drop_column("branches", "branch_code")
