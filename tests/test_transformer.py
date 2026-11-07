import copy
from datetime import datetime, timezone

import pytest

import alerts as al
import validator as v
from config import Thresholds, load_thresholds
from transformer import ACCEPTED, REJECTED, process_batch, process_record, transform_record

GOOD = {
    "vehicle_id": "VH001",
    "timestamp": "2026-11-07T12:45:00Z",
    "speed_kmh": 72.5,
    "latitude": 20.7327,
    "longitude": 76.9972,
    "fuel_percent": 67.4,
    "battery_percent": 81.2,
    "engine_temperature_c": 89.5,
    "rpm": 2140,
}


def rec(**overrides):
    r = copy.deepcopy(GOOD)
    r.update(overrides)
    return r


def types(result):
    return {a["alert_type"] for a in result.alerts}


# ---------- validation ----------
def test_valid_telemetry_is_accepted_without_alerts():
    r = process_record(GOOD)
    assert r.status == ACCEPTED
    assert r.alerts == [] and r.modifications == [] and r.errors == []
    assert r.reading["recorded_at"] == datetime(2026, 11, 7, 12, 45, tzinfo=timezone.utc)


def test_invalid_speed_negative_is_rejected_with_reason():
    r = process_record(rec(speed_kmh=-12.3))
    assert r.status == REJECTED
    assert any(e.startswith("INVALID_SPEED") for e in r.errors)
    assert r.reading is None


def test_invalid_speed_above_physical_limit_rejected():
    assert process_record(rec(speed_kmh=999)).status == REJECTED


@pytest.mark.parametrize("lat,lon", [(91, 10), (-91, 10), (10, 181), (10, -181), (200.5, 399.2)])
def test_invalid_gps_rejected_and_alerted(lat, lon):
    r = process_record(rec(latitude=lat, longitude=lon))
    assert r.status == REJECTED
    assert any(e.startswith("INVALID_GPS") for e in r.errors)
    assert al.INVALID_GPS in types(r)


def test_gps_boundaries_are_valid():
    assert process_record(rec(latitude=90, longitude=-180)).status == ACCEPTED


@pytest.mark.parametrize("field", list(GOOD))
def test_missing_field_rejected(field):
    bad = copy.deepcopy(GOOD)
    del bad[field]
    r = process_record(bad)
    assert r.status == REJECTED
    assert any(e.startswith("MISSING_FIELD") for e in r.errors)


def test_null_field_counts_as_missing():
    assert process_record(rec(rpm=None)).status == REJECTED


@pytest.mark.parametrize("bad", ["72", True, float("nan"), float("inf"), [1]])
def test_non_numeric_values_rejected(bad):
    r = process_record(rec(speed_kmh=bad))
    assert r.status == REJECTED
    assert any(e.startswith("INVALID_TYPE") for e in r.errors)


def test_bad_vehicle_id_and_timestamp_rejected():
    assert any("INVALID_VEHICLE_ID" in e for e in process_record(rec(vehicle_id="car-1")).errors)
    assert any("INVALID_TIMESTAMP" in e for e in process_record(rec(timestamp="yesterday")).errors)


def test_non_dict_record_rejected():
    r = process_record("not a record")
    assert r.status == REJECTED and r.errors[0].startswith("INVALID_TYPE")


def test_all_errors_collected_not_just_first():
    r = process_record(rec(speed_kmh=-1, latitude=500, fuel_percent=-5))
    codes = {e.split(":")[0] for e in r.errors}
    assert {"INVALID_SPEED", "INVALID_GPS", "INVALID_FUEL"} <= codes


def test_naive_timestamp_assumed_utc():
    assert v.parse_timestamp("2026-11-07T12:45:00") == datetime(2026, 11, 7, 12, 45, tzinfo=timezone.utc)


# ---------- normalization ----------
def test_fuel_over_100_is_clamped_and_logged():
    r = process_record(rec(fuel_percent=137.9))
    assert r.status == ACCEPTED
    assert r.reading["fuel_percent"] == 100.0
    assert any("fuel" in m and "137.9" in m for m in r.modifications)


def test_battery_over_100_is_clamped_and_logged():
    r = process_record(rec(battery_percent=120.4))
    assert r.reading["battery_percent"] == 100.0
    assert any("battery" in m for m in r.modifications)


def test_values_at_100_not_modified():
    r = process_record(rec(fuel_percent=100, battery_percent=100))
    assert r.modifications == []


def test_transform_casts_rpm_to_int_and_rounds():
    reading, _ = transform_record(rec(rpm=2140.6, speed_kmh=72.54))
    assert reading["rpm"] == 2141 and isinstance(reading["rpm"], int)
    assert reading["speed_kmh"] == 72.5


# ---------- outliers & alerts ----------
def test_rpm_outlier_kept_and_alerted_critical():
    r = process_record(rec(rpm=12000))
    assert r.status == ACCEPTED
    (a,) = [x for x in r.alerts if x["alert_type"] == al.HIGH_RPM]
    assert a["severity"] == al.CRITICAL


def test_rpm_warning_level():
    (a,) = process_record(rec(rpm=6500)).alerts
    assert a["alert_type"] == al.HIGH_RPM and a["severity"] == al.WARNING


def test_rpm_beyond_sensor_limit_rejected():
    assert process_record(rec(rpm=50000)).status == REJECTED


def test_engine_temperature_alerts():
    assert process_record(rec(engine_temperature_c=108)).alerts[0]["severity"] == al.WARNING
    r = process_record(rec(engine_temperature_c=180))
    assert r.status == ACCEPTED and r.alerts[0]["alert_type"] == al.HIGH_ENGINE_TEMPERATURE
    assert r.alerts[0]["severity"] == al.CRITICAL


def test_overspeed_alerts():
    assert process_record(rec(speed_kmh=125)).alerts[0]["severity"] == al.WARNING
    assert process_record(rec(speed_kmh=160)).alerts[0]["severity"] == al.CRITICAL


@pytest.mark.parametrize("fuel,sev", [(24, al.INFO), (14, al.WARNING), (3, al.CRITICAL)])
def test_low_fuel_severity_levels(fuel, sev):
    (a,) = process_record(rec(fuel_percent=fuel)).alerts
    assert a["alert_type"] == al.LOW_FUEL and a["severity"] == sev


@pytest.mark.parametrize("batt,sev", [(29, al.INFO), (19, al.WARNING), (9, al.CRITICAL)])
def test_low_battery_severity_levels(batt, sev):
    (a,) = process_record(rec(battery_percent=batt)).alerts
    assert a["alert_type"] == al.LOW_BATTERY and a["severity"] == sev


def test_multiple_alerts_from_one_reading():
    r = process_record(rec(fuel_percent=2, battery_percent=5, rpm=9000, speed_kmh=155, engine_temperature_c=120))
    assert types(r) == {al.LOW_FUEL, al.LOW_BATTERY, al.HIGH_RPM, al.OVERSPEED, al.HIGH_ENGINE_TEMPERATURE}


def test_clamped_fuel_does_not_trigger_low_fuel():
    assert al.LOW_FUEL not in types(process_record(rec(fuel_percent=150)))


# ---------- configurable thresholds ----------
def test_custom_thresholds_change_behaviour():
    th = Thresholds(rpm_warning=2000, rpm_critical=2100)
    assert process_record(GOOD, th).alerts[0]["severity"] == al.CRITICAL


def test_env_override_of_thresholds():
    th = load_thresholds({"TH_RPM_WARNING": "1000"})
    assert th.rpm_warning == 1000.0 and th.rpm_critical == Thresholds().rpm_critical


def test_env_override_invalid_value_raises():
    with pytest.raises(ValueError):
        load_thresholds({"TH_RPM_WARNING": "fast"})


# ---------- batch ----------
def test_batch_does_not_discard_anything_silently():
    results = process_batch([GOOD, rec(speed_kmh=-1), rec(fuel_percent=140)])
    assert [r.status for r in results] == [ACCEPTED, REJECTED, ACCEPTED]
    assert results[1].errors and results[2].modifications


def test_generator_output_round_trips_through_etl():
    import random
    import generator as gen

    rng = random.Random(11)
    fleet = gen.initial_fleet(rng)
    results = []
    for _ in range(100):
        results += process_batch(gen.generate_batch(fleet, rng, anomaly_rate=1.0))
    assert len(results) == 500
    assert all(r.status == REJECTED and r.errors or r.status == ACCEPTED and (r.alerts or r.modifications) for r in results)
