from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20261110_add_customer_company_scope.py"
)


def _load_migration():
    spec = spec_from_file_location("customer_company_scope_migration_test", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_customer_company_scope_migration_adds_nullable_foreign_keys():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE companies (id INTEGER PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE brands (id INTEGER PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE customers (id INTEGER PRIMARY KEY, first_name TEXT)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()

        columns = {column["name"] for column in inspect(connection).get_columns("customers")}
        assert {"company_id", "brand_id"} <= columns
        foreign_keys = {
            (foreign_key["constrained_columns"][0], foreign_key["referred_table"])
            for foreign_key in inspect(connection).get_foreign_keys("customers")
        }
        assert ("company_id", "companies") in foreign_keys
        assert ("brand_id", "brands") in foreign_keys


def test_customer_company_scope_migration_downgrade_preserves_customer_data():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE companies (id INTEGER PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE brands (id INTEGER PRIMARY KEY)"))
        connection.execute(text("CREATE TABLE customers (id INTEGER PRIMARY KEY, first_name TEXT)"))
        connection.execute(text("INSERT INTO customers (id, first_name) VALUES (1, 'Customer')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.downgrade()

        assert {column["name"] for column in inspect(connection).get_columns("customers")} == {
            "id",
            "first_name",
        }
        assert connection.execute(text("SELECT first_name FROM customers WHERE id = 1")).scalar_one() == "Customer"
