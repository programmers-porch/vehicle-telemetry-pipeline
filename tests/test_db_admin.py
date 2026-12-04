"""db_admin tests. Need a real PostgreSQL (TEST_DB_HOST); they create and drop their OWN scratch database."""
import os
import uuid

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DB_HOST"), reason="TEST_DB_HOST not set")

import psycopg2  # noqa: E402

import db_admin  # noqa: E402


def _conn_args(dbname):
    return dict(
        host=os.environ["TEST_DB_HOST"], port=os.getenv("TEST_DB_PORT", "5432"), dbname=dbname,
        user=os.getenv("TEST_DB_USER", "postgres"), password=os.getenv("TEST_DB_PASSWORD", ""),
    )


@pytest.fixture
def scratch_db(monkeypatch):
    name = "admin_test_" + uuid.uuid4().hex[:8]
    admin = psycopg2.connect(**_conn_args(os.getenv("TEST_DB_NAME", "postgres")))
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f'CREATE DATABASE "{name}"')
    args = _conn_args(name)
    for k, v in {"DB_HOST": args["host"], "DB_PORT": str(args["port"]), "DB_NAME": name,
                 "DB_USER": args["user"], "DB_PASSWORD": args["password"]}.items():
        monkeypatch.setenv(k, v)
    yield name
    with admin.cursor() as cur:
        cur.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
    admin.close()


def test_status_on_empty_database_reports_missing_tables(scratch_db):
    out = db_admin.handler({})
    assert out["action"] == "status"
    assert out["row_counts"] == {"vehicles": None, "telemetry_readings": None, "alerts": None}
    assert "PostgreSQL" in out["server_version"] and out["database"] == scratch_db


def test_init_creates_schema_and_seeds_vehicles(scratch_db):
    out = db_admin.handler({"action": "init"})
    assert out["row_counts"] == {"vehicles": 5, "telemetry_readings": 0, "alerts": 0}
    assert out["latest_reading_at"] is None and out["alerts_by_type"] == []


def test_init_is_idempotent(scratch_db):
    db_admin.handler({"action": "init"})
    again = db_admin.handler({"action": "init"})
    assert again["row_counts"]["vehicles"] == 5


def test_status_sees_data_written_by_the_etl(scratch_db):
    import transformer
    import db as etl_db

    db_admin.handler({"action": "init"})
    good = {"vehicle_id": "VH001", "timestamp": "2026-11-07T12:45:00Z", "speed_kmh": 72.5, "latitude": 20.7,
            "longitude": 76.9, "fuel_percent": 67.4, "battery_percent": 81.2, "engine_temperature_c": 89.5, "rpm": 12000}
    conn = etl_db.connect()
    etl_db.save_results(conn, transformer.process_batch([good]))
    conn.close()
    out = db_admin.handler({"action": "status"})
    assert out["row_counts"]["telemetry_readings"] == 1
    assert out["latest_reading_at"].startswith("2026-11-07T12:45")
    assert out["alerts_by_type"] == [{"alert_type": "HIGH_RPM", "severity": "CRITICAL", "count": 1}]


def test_unknown_action_raises(scratch_db):
    with pytest.raises(ValueError):
        db_admin.handler({"action": "drop_everything"})


def test_output_never_contains_the_password(scratch_db, monkeypatch):
    monkeypatch.setenv("DB_PASSWORD", os.getenv("TEST_DB_PASSWORD", ""))
    assert "password" not in str(db_admin.handler({})).lower()
