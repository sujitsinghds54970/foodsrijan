from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20261110_add_branch_code.py"
)


def _load_migration():
    spec = spec_from_file_location("branch_code_migration_test", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_branch_code_migration_backfills_existing_rows_and_is_idempotent():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE branches ("
                "id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL)"
            )
        )
        connection.execute(text("INSERT INTO branches (id, name) VALUES (1, 'First'), (7, 'Second')"))

        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()

        rows = connection.execute(
            text("SELECT id, branch_code FROM branches ORDER BY id")
        ).all()
        assert rows == [(1, "BR-1"), (7, "BR-7")]

        columns = {column["name"]: column for column in inspect(connection).get_columns("branches")}
        assert columns["branch_code"]["nullable"] is False
        assert "ix_branches_branch_code" in {
            index["name"] for index in inspect(connection).get_indexes("branches")
        }


def test_branch_code_migration_downgrade_removes_only_added_column():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE branches ("
                "id INTEGER PRIMARY KEY, name VARCHAR(100) NOT NULL)"
            )
        )
        connection.execute(text("INSERT INTO branches (id, name) VALUES (1, 'First')"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.downgrade()

        assert {column["name"] for column in inspect(connection).get_columns("branches")} == {
            "id",
            "name",
        }
        assert connection.execute(text("SELECT name FROM branches WHERE id = 1")).scalar_one() == "First"
