from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text


MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20261111_reconcile_staff_profile_columns.py"
)


def _load_migration():
    spec = spec_from_file_location("staff_profile_column_migration_test", MIGRATION_PATH)
    migration = module_from_spec(spec)
    spec.loader.exec_module(migration)
    return migration


def test_staff_profile_column_migration_renames_legacy_columns_and_preserves_rows():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(
            text(
                "CREATE TABLE staff_profiles ("
                "id INTEGER PRIMARY KEY, staff_id VARCHAR(30) NOT NULL UNIQUE)"
            )
        )
        connection.execute(
            text(
                "CREATE TABLE staff_attendance_logs ("
                "id INTEGER PRIMARY KEY, staff_profile_id INTEGER NOT NULL "
                "REFERENCES staff_profiles(id))"
            )
        )
        connection.execute(text("INSERT INTO staff_profiles (id, staff_id) VALUES (1, 'OUTLET-EMP-1')"))
        connection.execute(
            text("INSERT INTO staff_attendance_logs (id, staff_profile_id) VALUES (1, 1)")
        )

        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            migration.upgrade()

        profile_columns = {column["name"] for column in inspect(connection).get_columns("staff_profiles")}
        attendance_columns = {
            column["name"] for column in inspect(connection).get_columns("staff_attendance_logs")
        }
        assert "staff_employee_id" in profile_columns
        assert "staff_id" not in profile_columns
        assert "StaffEmployee_profile_id" in attendance_columns
        assert "staff_profile_id" not in attendance_columns
        assert connection.execute(
            text("SELECT staff_employee_id FROM staff_profiles WHERE id = 1")
        ).scalar_one() == "OUTLET-EMP-1"
        assert connection.execute(
            text('SELECT "StaffEmployee_profile_id" FROM staff_attendance_logs WHERE id = 1')
        ).scalar_one() == 1
        assert inspect(connection).get_foreign_keys("staff_attendance_logs")[0]["referred_table"] == "staff_profiles"


def test_staff_profile_column_migration_downgrade_preserves_rows():
    migration = _load_migration()
    engine = create_engine("sqlite:///:memory:")

    with engine.begin() as connection:
        connection.execute(
            text(
                'CREATE TABLE staff_profiles ('
                'id INTEGER PRIMARY KEY, staff_employee_id VARCHAR(30) NOT NULL UNIQUE)'
            )
        )
        connection.execute(
            text(
                'CREATE TABLE staff_attendance_logs ('
                'id INTEGER PRIMARY KEY, "StaffEmployee_profile_id" INTEGER NOT NULL '
                'REFERENCES staff_profiles(id))'
            )
        )
        connection.execute(
            text("INSERT INTO staff_profiles (id, staff_employee_id) VALUES (1, 'OUTLET-EMP-1')")
        )
        connection.execute(
            text('INSERT INTO staff_attendance_logs (id, "StaffEmployee_profile_id") VALUES (1, 1)')
        )

        with Operations.context(MigrationContext.configure(connection)):
            migration.downgrade()

        assert connection.execute(
            text("SELECT staff_id FROM staff_profiles WHERE id = 1")
        ).scalar_one() == "OUTLET-EMP-1"
        assert connection.execute(
            text("SELECT staff_profile_id FROM staff_attendance_logs WHERE id = 1")
        ).scalar_one() == 1
