from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20261110_add_branch_workspace_fields.py"
)


def _load_migration():
    spec = spec_from_file_location("branch_workspace_fields_migration_test", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_branch_workspace_fields_migration_adds_legacy_schema_columns():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE branches (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()

        columns = {column["name"] for column in inspect(connection).get_columns("branches")}
        assert {"opening_hours", "facilities", "logo_url"} <= columns


def test_branch_workspace_fields_migration_downgrade_preserves_existing_data():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE branches (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"))
        connection.execute(text("INSERT INTO branches (id, name) VALUES (1, 'The Bowl')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.downgrade()

        assert {column["name"] for column in inspect(connection).get_columns("branches")} == {
            "id",
            "name",
        }
        assert connection.execute(text("SELECT name FROM branches WHERE id = 1")).scalar_one() == "The Bowl"
