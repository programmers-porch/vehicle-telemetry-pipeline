import json
import random
from datetime import datetime, timezone
from unittest.mock import MagicMock

import generator as gen
import s3_uploader

REQUIRED_FIELDS = {
    "vehicle_id", "timestamp", "speed_kmh", "latitude", "longitude",
    "fuel_percent", "battery_percent", "engine_temperature_c", "rpm",
}
TS = datetime(2026, 11, 7, 12, 45, 0, tzinfo=timezone.utc)


def _batch(seed=1, rate=0.0):
    rng = random.Random(seed)
    return gen.generate_batch(gen.initial_fleet(rng), rng, TS, rate)


def test_batch_has_one_reading_per_vehicle():
    batch = _batch()
    assert [r["vehicle_id"] for r in batch] == gen.VEHICLE_IDS


def test_reading_schema_and_timestamp_format():
    for r in _batch():
        assert set(r) == REQUIRED_FIELDS
        assert r["timestamp"] == "2026-11-07T12:45:00Z"


def test_normal_readings_are_within_valid_ranges():
    rng = random.Random(7)
    fleet = gen.initial_fleet(rng)
    for _ in range(200):
        for r in gen.generate_batch(fleet, rng, TS, anomaly_rate=0.0):
            assert 0 <= r["speed_kmh"] <= 130
            assert -90 <= r["latitude"] <= 90
            assert -180 <= r["longitude"] <= 180
            assert 0 <= r["fuel_percent"] <= 100
            assert 0 <= r["battery_percent"] <= 100
            assert 60 <= r["engine_temperature_c"] <= 120
            assert 700 <= r["rpm"] <= 6500


def test_seed_is_reproducible():
    assert _batch(seed=42) == _batch(seed=42)


def test_output_is_json_serializable():
    json.dumps(_batch())


def test_anomaly_rate_one_makes_every_reading_abnormal():
    rng = random.Random(3)
    fleet = gen.initial_fleet(rng)
    for _ in range(20):
        for r in gen.generate_batch(fleet, rng, TS, anomaly_rate=1.0):
            abnormal = (
                r["speed_kmh"] < 0
                or abs(r["latitude"]) > 90
                or abs(r["longitude"]) > 180
                or r["rpm"] > 6500
                or r["fuel_percent"] > 100
                or r["battery_percent"] > 100
                or r["engine_temperature_c"] > 120
            )
            assert abnormal, r


def test_each_anomaly_type_produces_expected_violation():
    rng = random.Random(0)
    base = _batch()[0]
    checks = {
        "negative_speed": lambda r: r["speed_kmh"] < 0,
        "invalid_gps": lambda r: abs(r["latitude"]) > 90 or abs(r["longitude"]) > 180,
        "rpm_too_high": lambda r: r["rpm"] > 8000,
        "fuel_over_100": lambda r: r["fuel_percent"] > 100,
        "battery_over_100": lambda r: r["battery_percent"] > 100,
        "extreme_engine_temp": lambda r: r["engine_temperature_c"] > 125,
    }
    assert set(checks) == set(gen.ANOMALY_TYPES)
    for kind, check in checks.items():
        assert check(gen.inject_anomaly(base, rng, kind)), kind


def test_inject_anomaly_does_not_mutate_input():
    base = _batch()[0]
    snapshot = dict(base)
    gen.inject_anomaly(base, random.Random(1), "negative_speed")
    assert base == snapshot


def test_unknown_anomaly_raises():
    try:
        gen.inject_anomaly(_batch()[0], random.Random(1), "nope")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_s3_key_format():
    assert gen.build_s3_key(TS) == "raw/2026/11/07/telemetry_124500.json"


def test_write_batch_to_file(tmp_path):
    batch = _batch()
    path = gen.write_batch_to_file(batch, TS, tmp_path)
    assert path == tmp_path / "raw/2026/11/07/telemetry_124500.json"
    assert json.loads(path.read_text()) == batch


def test_cli_writes_files(tmp_path):
    assert gen.main(["--batches", "2", "--output-dir", str(tmp_path), "--seed", "1"]) == 0
    assert len(list(tmp_path.rglob("telemetry_*.json"))) == 2


def test_uploader_calls_put_object_with_expected_args():
    s3 = MagicMock()
    batch = _batch()
    key = s3_uploader.upload_batch(s3, "my-bucket", batch, TS)
    assert key == "raw/2026/11/07/telemetry_124500.json"
    kwargs = s3.put_object.call_args.kwargs
    assert kwargs["Bucket"] == "my-bucket"
    assert kwargs["Key"] == key
    assert json.loads(kwargs["Body"]) == batch
