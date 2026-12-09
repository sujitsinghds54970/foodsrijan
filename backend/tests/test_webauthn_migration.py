from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20261110_add_webauthn_credentials.py"
)


def _load_migration():
    spec = spec_from_file_location("webauthn_migration_test", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_webauthn_migration_creates_and_drops_tables():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE users (id INTEGER PRIMARY KEY)"))
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()

        assert {"webauthn_credentials", "webauthn_challenges"} <= set(inspect(connection).get_table_names())
        assert "credential_id" in {
            column["name"] for column in inspect(connection).get_columns("webauthn_credentials")
        }

        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()
        assert "webauthn_credentials" not in inspect(connection).get_table_names()
        assert "webauthn_challenges" not in inspect(connection).get_table_names()
