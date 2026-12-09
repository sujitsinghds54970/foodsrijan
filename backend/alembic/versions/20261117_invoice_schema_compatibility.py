"""Add invoice columns expected by the billing ORM.

Revision ID: 20261117_invoice_schema_compatibility
Revises: 20261116_academy_engagement
"""
from alembic import op
import sqlalchemy as sa


revision = "20261117_invoice_schema_compatibility"
down_revision = "20261116_academy_engagement"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("invoices", sa.Column("final_amount", sa.Float(), nullable=True))
    op.add_column("invoices", sa.Column("paid_date", sa.DateTime(), nullable=True))
    op.add_column("invoices", sa.Column("terms", sa.Text(), nullable=True))
    op.add_column("invoices", sa.Column("referred_by", sa.String(), nullable=True))

    op.execute(
        "UPDATE invoices SET final_amount = total_amount "
        "WHERE final_amount IS NULL"
    )
    op.execute(
        "UPDATE invoices SET paid_date = payment_date "
        "WHERE paid_date IS NULL AND payment_date IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("invoices", "referred_by")
    op.drop_column("invoices", "terms")
    op.drop_column("invoices", "paid_date")
    op.drop_column("invoices", "final_amount")
