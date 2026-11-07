"""Integration tests against a REAL PostgreSQL. Skipped unless TEST_DB_HOST is set.

  TEST_DB_HOST=127.0.0.1 TEST_DB_PORT=54329 TEST_DB_NAME=telemetry_test TEST_DB_USER=postgres pytest tests/test_db_integration.py

The target database must already have etl/schema.sql applied. Tables are TRUNCATED between tests,
so NEVER point this at a database holding data you care about.
"""
import json
import os
import random
from datetime import datetime, timedelta, timezone

import pytest

pytestmark = pytest.mark.skipif(not os.getenv("TEST_DB_HOST"), reason="TEST_DB_HOST not set")

import db  # noqa: E402
import generator as gen  # noqa: E402
import lambda_function as lf  # noqa: E402
from transformer import process_batch  # noqa: E402
from test_lambda import FakeS3, GOOD, s3_event  # noqa: E402


@pytest.fixture
def conn(monkeypatch):
    for k, v in {
        "DB_HOST": os.environ["TEST_DB_HOST"],
        "DB_PORT": os.getenv("TEST_DB_PORT", "5432"),
        "DB_NAME": os.getenv("TEST_DB_NAME", "telemetry_test"),
        "DB_USER": os.getenv("TEST_DB_USER", "postgres"),
        "DB_PASSWORD": os.getenv("TEST_DB_PASSWORD", ""),
    }.items():
        monkeypatch.setenv(k, v)
    c = db.connect()
    with c.cursor() as cur:
        cur.execute("TRUNCATE alerts, telemetry_readings RESTART IDENTITY CASCADE")
        cur.execute("DELETE FROM vehicles WHERE vehicle_id NOT IN ('VH001','VH002','VH003','VH004','VH005')")
    c.commit()
    yield c
    c.close()


def count(conn, table):
    with conn.cursor() as cur:
        cur.execute(f"SELECT count(*) FROM {table}")
        return cur.fetchone()[0]


def test_save_valid_reading(conn):
    stats = db.save_results(conn, process_batch([GOOD]))
    assert (stats.inserted, stats.duplicates) == (1, 0)
    assert count(conn, "telemetry_readings") == 1 and count(conn, "alerts") == 0


def test_duplicate_reading_skipped_and_not_realerted(conn):
    hot = dict(GOOD, rpm=12000)
    first = db.save_results(conn, process_batch([hot]))
    second = db.save_results(conn, process_batch([hot]))
    assert first.inserted == 1 and first.alerts_inserted == 1
    assert second.duplicates == 1 and second.inserted == 0 and second.alerts_inserted == 0
    assert count(conn, "telemetry_readings") == 1 and count(conn, "alerts") == 1


def test_alert_is_linked_to_reading(conn):
    db.save_results(conn, process_batch([dict(GOOD, rpm=12000)]))
    with conn.cursor() as cur:
        cur.execute("SELECT a.alert_type, a.severity, r.rpm FROM alerts a JOIN telemetry_readings r USING (reading_id)")
        assert cur.fetchall() == [("HIGH_RPM", "CRITICAL", 12000)]


def test_clamped_fuel_stored_as_100(conn):
    db.save_results(conn, process_batch([dict(GOOD, fuel_percent=140)]))
    with conn.cursor() as cur:
        cur.execute("SELECT fuel_percent FROM telemetry_readings")
        assert cur.fetchone()[0] == 100


def test_rejected_record_not_stored_but_invalid_gps_alert_is(conn):
    stats = db.save_results(conn, process_batch([dict(GOOD, latitude=200.0), dict(GOOD, vehicle_id="VH002", speed_kmh=-4)]))
    assert count(conn, "telemetry_readings") == 0
    assert stats.unlinked_alerts_inserted == 1
    with conn.cursor() as cur:
        cur.execute("SELECT vehicle_id, reading_id, alert_type FROM alerts")
        assert cur.fetchall() == [("VH001", None, "INVALID_GPS")]


def test_redelivered_invalid_gps_alert_is_not_duplicated(conn):
    batch = [dict(GOOD, latitude=200.0)]
    first = db.save_results(conn, process_batch(batch))
    second = db.save_results(conn, process_batch(batch))
    assert first.unlinked_alerts_inserted == 1 and second.unlinked_alerts_inserted == 0
    assert count(conn, "alerts") == 1
    # a different bad record (different timestamp) still gets its own alert
    db.save_results(conn, process_batch([dict(GOOD, latitude=200.0, timestamp="2026-11-07T13:00:00Z")]))
    assert count(conn, "alerts") == 2


def test_malformed_vehicle_id_never_reaches_vehicles_table(conn):
    db.save_results(conn, process_batch([dict(GOOD, vehicle_id="evil-id-that-is-way-too-long", latitude=999)]))
    assert count(conn, "alerts") == 0
    assert count(conn, "vehicles") == 5


def test_unknown_valid_vehicle_is_auto_registered(conn):
    db.save_results(conn, process_batch([dict(GOOD, vehicle_id="VH042")]))
    assert count(conn, "vehicles") == 6


def test_failure_rolls_back_whole_batch(conn):
    class Boom:
        status, alerts, raw = "accepted", [], {}
        reading = dict(GOOD, vehicle_id="VH002", speed_kmh="not-a-number-for-db")

    good = process_batch([GOOD])[0]
    with pytest.raises(db.DatabaseError):
        db.save_results(conn, [good, Boom()])
    assert count(conn, "telemetry_readings") == 0  # first insert rolled back too


def test_end_to_end_lambda_with_generator_data(conn):
    rng = random.Random(21)
    fleet = gen.initial_fleet(rng)
    t0 = datetime(2026, 11, 7, 12, 0, tzinfo=timezone.utc)
    batches = [gen.generate_batch(fleet, rng, t0 + timedelta(minutes=i), anomaly_rate=0.5) for i in range(20)]
    flat = [r for b in batches for r in b]
    expected = process_batch(flat)
    body = json.dumps(flat).encode()
    s3 = FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): body})
    import lambda_function

    lambda_function.get_s3_client = lambda: s3
    out = lf.lambda_handler(s3_event())
    assert out["records_total"] == 100
    assert out["records_accepted"] == sum(r.status == "accepted" for r in expected)
    assert out["records_rejected"] == sum(r.status == "rejected" for r in expected)
    assert count(conn, "telemetry_readings") == out["inserted"]
    # re-delivery of the same S3 event must not create duplicates
    again = lf.lambda_handler(s3_event())
    assert again["inserted"] == 0 and again["duplicates"] == out["inserted"]
    assert count(conn, "telemetry_readings") == out["inserted"]
