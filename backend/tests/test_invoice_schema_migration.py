import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "20261117_invoice_schema_compatibility.py"
)


def _load_migration():
    spec = importlib.util.spec_from_file_location(
        "invoice_schema_compatibility",
        MIGRATION_PATH,
    )
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_invoice_migration_adds_orm_columns_and_backfills_existing_rows():
    migration = _load_migration()
    engine = sa.create_engine("sqlite://")

    with engine.begin() as connection:
        connection.exec_driver_sql(
            """
            CREATE TABLE invoices (
                id INTEGER PRIMARY KEY,
                total_amount NUMERIC(12, 2) NOT NULL,
                payment_date DATETIME
            )
            """
        )
        connection.exec_driver_sql(
            "INSERT INTO invoices (id, total_amount, payment_date) "
            "VALUES (1, 125.50, '2026-11-10 12:00:00'), (2, 80.00, NULL)"
        )

        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        rows = connection.execute(
            sa.text(
                "SELECT id, final_amount, paid_date FROM invoices ORDER BY id"
            )
        ).all()
        columns = {
            column["name"]
            for column in sa.inspect(connection).get_columns("invoices")
        }

    assert rows == [
        (1, 125.5, "2026-11-10 12:00:00"),
        (2, 80.0, None),
    ]
    assert {"final_amount", "paid_date", "terms", "referred_by"} <= columns
