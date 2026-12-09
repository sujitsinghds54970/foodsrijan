"""Add company and brand scope to customer records."""

from alembic import op
import sqlalchemy as sa

revision = "20261110_add_customer_company_scope"
down_revision = "20261110_add_branch_workspace_fields"
branch_labels = None
depends_on = None


_CUSTOMER_SCOPE_FIELDS = (
    sa.Column(
        "company_id",
        sa.Integer(),
        sa.ForeignKey("companies.id", name="fk_customers_company_id_companies"),
        nullable=True,
    ),
    sa.Column(
        "brand_id",
        sa.Integer(),
        sa.ForeignKey("brands.id", name="fk_customers_brand_id_brands"),
        nullable=True,
    ),
)


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("customers"):
        raise RuntimeError("Cannot add customer company scope: customers table does not exist.")

    existing_columns = {column["name"] for column in inspector.get_columns("customers")}
    missing_columns = [
        column for column in _CUSTOMER_SCOPE_FIELDS if column.name not in existing_columns
    ]
    if bind.dialect.name == "sqlite":
        if missing_columns:
            with op.batch_alter_table("customers") as batch_op:
                for column in missing_columns:
                    batch_op.add_column(column)
    else:
        for column in missing_columns:
            op.add_column("customers", column)


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("customers"):
        return

    existing_columns = {column["name"] for column in inspector.get_columns("customers")}
    columns_to_drop = [
        column_name
        for column_name in ("brand_id", "company_id")
        if column_name in existing_columns
    ]
    if bind.dialect.name == "sqlite":
        if columns_to_drop:
            with op.batch_alter_table("customers") as batch_op:
                for column_name in columns_to_drop:
                    batch_op.drop_column(column_name)
    else:
        for column_name in columns_to_drop:
            op.drop_column("customers", column_name)
