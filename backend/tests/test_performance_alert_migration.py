import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


MIGRATION_PATH = (
    Path(__file__).parents[1]
    / "alembic"
    / "versions"
    / "fpms_phase5_alerts_feedback.py"
)


def test_performance_alert_migration_creates_alert_and_feedback_tables():
    spec = importlib.util.spec_from_file_location(
        "fpms_phase5_alerts_feedback",
        MIGRATION_PATH,
    )
    assert spec and spec.loader
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)

    engine = sa.create_engine("sqlite://")
    with engine.begin() as connection:
        connection.exec_driver_sql("CREATE TABLE companies (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE branches (id INTEGER PRIMARY KEY)")
        connection.exec_driver_sql("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration.upgrade()

        inspector = sa.inspect(connection)
        tables = set(inspector.get_table_names())
        alert_indexes = {
            index["name"] for index in inspector.get_indexes("performance_coaching_alerts")
        }
        feedback_columns = {
            column["name"]
            for column in inspector.get_columns("performance_guest_feedback")
        }

    assert {
        "performance_coaching_alerts",
        "performance_guest_feedback",
    } <= tables
    assert "ux_performance_pending_alert_staff_metric" in alert_indexes
    assert {"company_id", "outlet_id", "user_id", "csat_score", "comment", "date"} <= feedback_columns
