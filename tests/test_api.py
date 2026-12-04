"""API tests.

Part 1 needs no database (dependency overrides / monkeypatching).
Part 2 runs against a real PostgreSQL when TEST_DB_HOST is set (tables are TRUNCATED - test DB only).
"""
import os
from datetime import datetime, timedelta, timezone

import psycopg2
import pytest
from fastapi.testclient import TestClient

import app as api_app
import database
import models

app = api_app.app
NOW = datetime(2026, 11, 7, 12, 0, tzinfo=timezone.utc)


class NoDb:
    """Stand-in connection for tests that must not touch a database."""


@pytest.fixture
def client():
    app.dependency_overrides[database.get_db] = lambda: NoDb()
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


# =============== Part 1: no database ===============
def test_health_ok(client, monkeypatch):
    class C:
        def close(self):
            pass

    monkeypatch.setattr(database, "connect", lambda: C())
    monkeypatch.setattr(models, "ping", lambda conn: None)
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok", "database": "up"}


def test_health_reports_503_when_db_down(client, monkeypatch):
    def down():
        raise database.DatabaseUnavailable("nope")

    monkeypatch.setattr(database, "connect", down)
    r = client.get("/health")
    assert r.status_code == 503 and r.json() == {"status": "degraded", "database": "down"}


def test_vehicle_unknown_returns_404(client, monkeypatch):
    monkeypatch.setattr(models, "get_vehicle", lambda conn, vid: None)
    r = client.get("/api/vehicles/VH999")
    assert r.status_code == 404 and "VH999" in r.json()["detail"]


@pytest.mark.parametrize("path", ["/api/vehicles/VH999/telemetry", "/api/vehicles/VH999/alerts"])
def test_sub_resources_of_unknown_vehicle_return_404(client, monkeypatch, path):
    monkeypatch.setattr(models, "vehicle_exists", lambda conn, vid: False)
    assert client.get(path).status_code == 404


@pytest.mark.parametrize("vid", ["abc", "VH1", "vh001", "VH0011", "1;%20DROP%20TABLE%20vehicles"])
@pytest.mark.parametrize("suffix", ["", "/telemetry", "/alerts"])
def test_malformed_vehicle_id_is_422(client, vid, suffix):
    # The DB stand-in would raise (500) if validation let the request through.
    assert client.get(f"/api/vehicles/{vid}{suffix}").status_code == 422


@pytest.mark.parametrize("qs", ["limit=0", "limit=501", "limit=abc", "offset=-1"])
def test_pagination_bounds_validated(client, qs):
    assert client.get(f"/api/alerts?{qs}").status_code == 422
    assert client.get(f"/api/vehicles?{qs}").status_code == 422


def test_invalid_severity_and_alert_type_rejected(client):
    assert client.get("/api/alerts?severity=URGENT").status_code == 422
    assert client.get("/api/alerts?alert_type=low_fuel;drop").status_code == 422


def test_start_after_end_is_422(client, monkeypatch):
    monkeypatch.setattr(models, "vehicle_exists", lambda c, v: True)
    r = client.get("/api/vehicles/VH001/telemetry?start=2026-11-08T00:00:00Z&end=2026-11-07T00:00:00Z")
    assert r.status_code == 422


def test_bad_datetime_is_422(client):
    assert client.get("/api/vehicles/VH001/telemetry?start=yesterday").status_code == 422


def test_database_error_returns_503_without_leaking_details(client, monkeypatch):
    def boom(conn, limit, offset):
        raise psycopg2.OperationalError("password authentication failed for user secret_user")

    monkeypatch.setattr(models, "list_vehicles", boom)
    r = client.get("/api/vehicles")
    assert r.status_code == 503
    assert "secret_user" not in r.text and r.json() == {"detail": "Database error"}


def test_database_unavailable_returns_503(monkeypatch):
    def down():
        raise database.DatabaseUnavailable("missing environment variable 'DB_PASSWORD'")

    monkeypatch.setattr(database, "connect", down)
    r = TestClient(app, raise_server_exceptions=False).get("/api/vehicles")
    assert r.status_code == 503 and "DB_PASSWORD" not in r.text


def test_openapi_and_docs_available(client):
    spec = client.get("/openapi.json").json()
    for path in ["/health", "/api/vehicles", "/api/vehicles/{vehicle_id}", "/api/vehicles/{vehicle_id}/telemetry",
                 "/api/alerts", "/api/vehicles/{vehicle_id}/alerts"]:
        assert path in spec["paths"], path
    assert client.get("/docs").status_code == 200


# =============== Part 2: real PostgreSQL ===============
needs_db = pytest.mark.skipif(not os.getenv("TEST_DB_HOST"), reason="TEST_DB_HOST not set")


@pytest.fixture
def real(monkeypatch):
    for k, v in {
        "DB_HOST": os.environ.get("TEST_DB_HOST", ""),
        "DB_PORT": os.getenv("TEST_DB_PORT", "5432"),
        "DB_NAME": os.getenv("TEST_DB_NAME", "telemetry_test"),
        "DB_USER": os.getenv("TEST_DB_USER", "postgres"),
        "DB_PASSWORD": os.getenv("TEST_DB_PASSWORD", ""),
    }.items():
        monkeypatch.setenv(k, v)
    conn = psycopg2.connect(
        host=os.environ["DB_HOST"], port=os.environ["DB_PORT"], dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"], password=os.environ["DB_PASSWORD"],
    )
    with conn.cursor() as cur:
        cur.execute("TRUNCATE alerts, telemetry_readings RESTART IDENTITY CASCADE")
        cur.execute("DELETE FROM vehicles WHERE vehicle_id NOT IN ('VH001','VH002','VH003','VH004','VH005')")
        for i in range(25):  # VH001: 25 readings, one per minute
            cur.execute(
                "INSERT INTO telemetry_readings (vehicle_id, recorded_at, speed_kmh, latitude, longitude, "
                "fuel_percent, battery_percent, engine_temperature_c, rpm) VALUES ('VH001',%s,%s,20.5,76.5,60,80,90,2000)",
                (NOW + timedelta(minutes=i), 50 + i),
            )
        cur.execute("INSERT INTO alerts (vehicle_id, reading_id, alert_type, severity, message) "
                    "VALUES ('VH001', 1, 'HIGH_RPM', 'CRITICAL', 'RPM 12000')")
        cur.execute("INSERT INTO alerts (vehicle_id, reading_id, alert_type, severity, message) "
                    "VALUES ('VH001', 2, 'LOW_FUEL', 'INFO', 'Fuel at 24%')")
        cur.execute("INSERT INTO alerts (vehicle_id, reading_id, alert_type, severity, message) "
                    "VALUES ('VH002', NULL, 'INVALID_GPS', 'WARNING', 'Invalid GPS')")
    conn.commit()
    conn.close()
    yield TestClient(app, raise_server_exceptions=False)


@needs_db
def test_real_health(real):
    assert real.get("/health").json() == {"status": "ok", "database": "up"}


@needs_db
def test_real_list_vehicles(real):
    body = real.get("/api/vehicles").json()
    assert body["total"] == 5 and [v["vehicle_id"] for v in body["items"]] == ["VH001", "VH002", "VH003", "VH004", "VH005"]
    page = real.get("/api/vehicles?limit=2&offset=4").json()
    assert page["total"] == 5 and [v["vehicle_id"] for v in page["items"]] == ["VH005"]


@needs_db
def test_real_vehicle_detail(real):
    r = real.get("/api/vehicles/VH001")
    assert r.status_code == 200
    body = r.json()
    assert body["manufacturer"] == "Tata" and body["reading_count"] == 25 and body["alert_count"] == 2
    assert body["last_reading_at"].startswith("2026-11-07T12:24")
    empty = real.get("/api/vehicles/VH003").json()
    assert empty["reading_count"] == 0 and empty["last_reading_at"] is None


@needs_db
def test_real_unknown_vehicle_404(real):
    assert real.get("/api/vehicles/VH999").status_code == 404
    assert real.get("/api/vehicles/VH999/telemetry").status_code == 404
    assert real.get("/api/vehicles/VH999/alerts").status_code == 404


@needs_db
def test_real_telemetry_newest_first_and_paginated(real):
    p1 = real.get("/api/vehicles/VH001/telemetry?limit=10").json()
    assert p1["total"] == 25 and len(p1["items"]) == 10
    times = [i["recorded_at"] for i in p1["items"]]
    assert times == sorted(times, reverse=True)
    p3 = real.get("/api/vehicles/VH001/telemetry?limit=10&offset=20").json()
    assert len(p3["items"]) == 5
    all_ids = {i["reading_id"] for o in (0, 10, 20) for i in real.get(f"/api/vehicles/VH001/telemetry?limit=10&offset={o}").json()["items"]}
    assert len(all_ids) == 25  # no overlap / gaps across pages


@needs_db
def test_real_telemetry_time_filter(real):
    r = real.get("/api/vehicles/VH001/telemetry?start=2026-11-07T12:10:00Z&end=2026-11-07T12:14:00Z").json()
    assert r["total"] == 5
    assert real.get("/api/vehicles/VH001/telemetry?start=2030-01-01T00:00:00Z").json() == {
        "items": [], "total": 0, "limit": 50, "offset": 0}


@needs_db
def test_real_telemetry_fields(real):
    item = real.get("/api/vehicles/VH001/telemetry?limit=1").json()["items"][0]
    assert set(item) == {"reading_id", "vehicle_id", "recorded_at", "speed_kmh", "latitude", "longitude",
                         "fuel_percent", "battery_percent", "engine_temperature_c", "rpm"}
    assert item["speed_kmh"] == 74.0 and item["rpm"] == 2000


@needs_db
def test_real_alerts_all_and_filters(real):
    assert real.get("/api/alerts").json()["total"] == 3
    assert real.get("/api/alerts?severity=CRITICAL").json()["total"] == 1
    assert real.get("/api/alerts?alert_type=LOW_FUEL").json()["items"][0]["vehicle_id"] == "VH001"
    assert real.get("/api/alerts?vehicle_id=VH002").json()["items"][0]["reading_id"] is None
    assert real.get("/api/alerts?severity=CRITICAL&alert_type=LOW_FUEL").json()["total"] == 0


@needs_db
def test_real_vehicle_alerts(real):
    body = real.get("/api/vehicles/VH001/alerts").json()
    assert body["total"] == 2 and {a["alert_type"] for a in body["items"]} == {"HIGH_RPM", "LOW_FUEL"}
    assert real.get("/api/vehicles/VH003/alerts").json()["total"] == 0  # exists, no alerts -> 200 empty
    assert real.get("/api/vehicles/VH001/alerts?severity=INFO").json()["total"] == 1


@needs_db
def test_real_api_connection_is_read_only(real):
    conn = database.connect()
    try:
        with conn.cursor() as cur:
            with pytest.raises(psycopg2.errors.ReadOnlySqlTransaction):
                cur.execute("DELETE FROM alerts")
    finally:
        conn.close()


# =============== Part 3: optional API-key authentication (no database) ===============
@pytest.fixture
def secured(monkeypatch):
    monkeypatch.setenv("API_KEY", "s3cret-test-key")
    monkeypatch.setattr(models, "list_vehicles", lambda conn, limit, offset: ([], 0))
    app.dependency_overrides[database.get_db] = lambda: NoDb()
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides.clear()


def test_auth_disabled_when_api_key_unset(client, monkeypatch):
    monkeypatch.delenv("API_KEY", raising=False)
    monkeypatch.setattr(models, "list_vehicles", lambda conn, limit, offset: ([], 0))
    assert client.get("/api/vehicles").status_code == 200


def test_missing_key_is_401(secured):
    r = secured.get("/api/vehicles")
    assert r.status_code == 401 and r.json() == {"detail": "Invalid or missing API key"}
    assert r.headers["www-authenticate"] == "ApiKey"


def test_wrong_key_is_401_and_not_echoed(secured):
    r = secured.get("/api/vehicles", headers={"X-API-Key": "wrong-key"})
    assert r.status_code == 401 and "wrong-key" not in r.text and "s3cret-test-key" not in r.text


def test_correct_key_is_accepted(secured):
    r = secured.get("/api/vehicles", headers={"X-API-Key": "s3cret-test-key"})
    assert r.status_code == 200 and r.json()["total"] == 0


@pytest.mark.parametrize("path", ["/api/alerts", "/api/vehicles/VH001", "/api/vehicles/VH001/telemetry", "/api/vehicles/VH001/alerts"])
def test_every_api_route_requires_the_key(secured, path):
    assert secured.get(path).status_code == 401


def test_health_stays_open_when_key_is_set(secured, monkeypatch):
    def down():
        raise database.DatabaseUnavailable("x")

    monkeypatch.setattr(database, "connect", down)
    assert secured.get("/health").status_code == 503  # reached the handler, not blocked by auth (401)


def test_openapi_advertises_the_key_scheme(secured):
    assert "APIKeyHeader" in secured.get("/openapi.json").text
