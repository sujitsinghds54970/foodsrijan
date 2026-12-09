import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "fpms_phase1_foundation.py"
)


def test_performance_migration_creates_scoped_tables():
    spec = importlib.util.spec_from_file_location(
        "fpms_phase1_foundation",
        MIGRATION_PATH,
    )
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = sa.create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE companies (id INTEGER PRIMARY KEY)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE branches (id INTEGER PRIMARY KEY)"
        )
        connection.exec_driver_sql(
            "CREATE TABLE users (id INTEGER PRIMARY KEY)"
        )
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        tables = set(sa.inspect(connection).get_table_names())
        columns = {
            column["name"]
            for column in sa.inspect(connection).get_columns(
                "performance_daily_snapshots"
            )
        }

    assert {
        "performance_cycles",
        "performance_role_kpis",
        "performance_employee_goals",
        "performance_daily_snapshots",
        "performance_employee_scorecards",
        "performance_coaching_records",
        "performance_recognition_records",
        "performance_peer_feedback",
    } <= tables
    assert {"company_id", "outlet_id", "role_name", "user_id", "date"} <= columns
