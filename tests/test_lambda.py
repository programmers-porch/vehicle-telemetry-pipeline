import json

import pytest

import db
import lambda_function as lf

GOOD = {
    "vehicle_id": "VH001", "timestamp": "2026-11-07T12:45:00Z", "speed_kmh": 72.5,
    "latitude": 20.7327, "longitude": 76.9972, "fuel_percent": 67.4,
    "battery_percent": 81.2, "engine_temperature_c": 89.5, "rpm": 2140,
}


def s3_event(key="raw/2026/11/07/telemetry_124500.json", bucket="b", name="ObjectCreated:Put"):
    return {"Records": [{"eventName": name, "s3": {"bucket": {"name": bucket}, "object": {"key": key}}}]}


class FakeBody:
    def __init__(self, data):
        self._d = data

    def read(self):
        return self._d


class FakeS3:
    def __init__(self, objects=None, error=None):
        self.objects, self.error, self.calls = objects or {}, error, []

    def get_object(self, Bucket, Key):
        self.calls.append((Bucket, Key))
        if self.error:
            raise self.error
        return {"Body": FakeBody(self.objects[(Bucket, Key)])}


class S3Error(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


class FakeConn:
    def __init__(self):
        self.closed = False

    def close(self):
        self.closed = True


@pytest.fixture
def wire(monkeypatch):
    """Install fake S3 + DB; returns a dict capturing what was saved."""
    captured = {"saved": [], "conn": FakeConn()}

    def install(s3):
        monkeypatch.setattr(lf, "get_s3_client", lambda: s3)
        monkeypatch.setattr(lf, "get_connection", lambda: captured["conn"])

        def fake_save(conn, results):
            captured["saved"].extend(results)
            return db.SaveStats(inserted=sum(r.reading is not None for r in results),
                                alerts_inserted=sum(len(r.alerts) for r in results if r.reading))

        monkeypatch.setattr(lf.db, "save_results", fake_save)
        return captured

    return install


# ---------- event parsing ----------
def test_parse_s3_event_extracts_bucket_and_key():
    assert lf.parse_s3_event(s3_event()) == [("b", "raw/2026/11/07/telemetry_124500.json")]


def test_parse_s3_event_decodes_url_encoded_key():
    assert lf.parse_s3_event(s3_event(key="raw/a+b%3D1/x.json")) == [("b", "raw/a b=1/x.json")]


def test_parse_s3_event_multiple_records():
    ev = s3_event()
    ev["Records"].append(s3_event(key="raw/other.json", bucket="b2")["Records"][0])
    assert len(lf.parse_s3_event(ev)) == 2


def test_parse_s3_event_ignores_non_created_events():
    assert lf.parse_s3_event(s3_event(name="ObjectRemoved:Delete")) == []


@pytest.mark.parametrize("bad", [None, {}, {"Records": []}, {"Records": "x"}, {"Records": [{"s3": {}}]}, "str"])
def test_parse_s3_event_invalid_raises(bad):
    with pytest.raises(lf.InvalidEventError):
        lf.parse_s3_event(bad)


# ---------- body parsing ----------
def test_parse_body_list_and_single_object():
    assert lf.parse_telemetry_body(json.dumps([GOOD]).encode()) == [GOOD]
    assert lf.parse_telemetry_body(json.dumps(GOOD).encode()) == [GOOD]


@pytest.mark.parametrize("body", [b"{not json", b"\xff\xfe", b'"a string"', b"42"])
def test_parse_body_invalid_raises(body):
    with pytest.raises(lf.InvalidPayloadError):
        lf.parse_telemetry_body(body)


# ---------- handler ----------
def test_handler_happy_path(wire):
    bad = dict(GOOD, vehicle_id="VH002", speed_kmh=-5)
    hot = dict(GOOD, vehicle_id="VH003", rpm=12000)
    s3 = FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): json.dumps([GOOD, bad, hot]).encode()})
    cap = wire(s3)
    out = lf.lambda_handler(s3_event())
    assert out["files_processed"] == 1 and out["records_total"] == 3
    assert out["records_accepted"] == 2 and out["records_rejected"] == 1
    assert out["inserted"] == 2 and out["alerts"] == 1
    assert len(cap["saved"]) == 3
    assert cap["conn"].closed


def test_handler_invalid_event_does_not_raise(wire):
    wire(FakeS3())
    assert lf.lambda_handler({"nope": 1})["error"] == "INVALID_EVENT"


def test_handler_invalid_json_is_permanent_not_raised(wire):
    cap = wire(FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): b"{broken"}))
    out = lf.lambda_handler(s3_event())
    assert out["files_failed"] == 1 and out["files_processed"] == 0
    assert cap["saved"] == []


def test_handler_missing_object_is_permanent(wire):
    wire(FakeS3(error=S3Error("NoSuchKey")))
    assert lf.lambda_handler(s3_event())["files_failed"] == 1


def test_handler_transient_s3_error_is_raised_for_retry(wire):
    wire(FakeS3(error=S3Error("ServiceUnavailable")))
    with pytest.raises(lf.S3ReadError):
        lf.lambda_handler(s3_event())


def test_handler_db_failure_is_raised_and_connection_closed(wire, monkeypatch):
    cap = wire(FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): json.dumps([GOOD]).encode()}))

    def boom(conn, results):
        raise db.DatabaseError("db down")

    monkeypatch.setattr(lf.db, "save_results", boom)
    with pytest.raises(db.DatabaseError):
        lf.lambda_handler(s3_event())
    assert cap["conn"].closed


def test_handler_db_connect_failure_is_raised(wire, monkeypatch):
    wire(FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): json.dumps([GOOD]).encode()}))

    def no_conn():
        raise db.DatabaseError("cannot connect")

    monkeypatch.setattr(lf, "get_connection", no_conn)
    with pytest.raises(db.DatabaseError):
        lf.lambda_handler(s3_event())


def test_handler_empty_array_is_ok(wire):
    wire(FakeS3({("b", "raw/2026/11/07/telemetry_124500.json"): b"[]"}))
    out = lf.lambda_handler(s3_event())
    assert out["files_processed"] == 1 and out["records_total"] == 0
