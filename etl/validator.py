"""Validation of raw telemetry records.

A record is REJECTED when it is structurally broken or physically impossible.
Out-of-spec-but-possible values (e.g. high RPM) are NOT rejected here; they are
kept and turned into alerts later. Fuel/battery above 100% are normalized by the
transformer rather than rejected.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

from config import VEHICLE_ID_PATTERN, Thresholds, load_thresholds

NUMERIC_FIELDS = (
    "speed_kmh", "latitude", "longitude", "fuel_percent",
    "battery_percent", "engine_temperature_c", "rpm",
)
REQUIRED_FIELDS = ("vehicle_id", "timestamp") + NUMERIC_FIELDS

# Error codes (classification) so logs/metrics can be grouped.
MISSING_FIELD = "MISSING_FIELD"
INVALID_TYPE = "INVALID_TYPE"
INVALID_VEHICLE_ID = "INVALID_VEHICLE_ID"
INVALID_TIMESTAMP = "INVALID_TIMESTAMP"
INVALID_SPEED = "INVALID_SPEED"
INVALID_GPS = "INVALID_GPS"
INVALID_FUEL = "INVALID_FUEL"
INVALID_BATTERY = "INVALID_BATTERY"
INVALID_ENGINE_TEMP = "INVALID_ENGINE_TEMP"
INVALID_RPM = "INVALID_RPM"


@dataclass
class ValidationError:
    code: str
    message: str


@dataclass
class ValidationResult:
    errors: list[ValidationError] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return not self.errors

    def has(self, code: str) -> bool:
        return any(e.code == code for e in self.errors)


def parse_timestamp(value: Any) -> Optional[datetime]:
    """Parse an ISO-8601 string into an aware UTC datetime; None if invalid."""
    if not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def validate_record(record: Any, thresholds: Optional[Thresholds] = None) -> ValidationResult:
    """Validate one raw telemetry record, collecting every problem found."""
    th = thresholds or load_thresholds()
    result = ValidationResult()

    if not isinstance(record, dict):
        result.errors.append(ValidationError(INVALID_TYPE, f"record must be an object, got {type(record).__name__}"))
        return result

    for name in REQUIRED_FIELDS:
        if name not in record or record[name] is None:
            result.errors.append(ValidationError(MISSING_FIELD, f"missing required field '{name}'"))
    if result.has(MISSING_FIELD):
        return result

    vid = record["vehicle_id"]
    if not isinstance(vid, str) or not re.match(VEHICLE_ID_PATTERN, vid):
        result.errors.append(ValidationError(INVALID_VEHICLE_ID, f"vehicle_id {vid!r} does not match {VEHICLE_ID_PATTERN}"))

    if parse_timestamp(record["timestamp"]) is None:
        result.errors.append(ValidationError(INVALID_TIMESTAMP, f"timestamp {record['timestamp']!r} is not valid ISO-8601"))

    bad_types = [n for n in NUMERIC_FIELDS if not _is_number(record[n])]
    for n in bad_types:
        result.errors.append(ValidationError(INVALID_TYPE, f"{n} must be a finite number, got {record[n]!r}"))
    if bad_types:
        return result

    speed = record["speed_kmh"]
    if speed < 0 or speed > th.speed_max_valid:
        result.errors.append(ValidationError(INVALID_SPEED, f"speed_kmh {speed} outside 0..{th.speed_max_valid}"))

    lat, lon = record["latitude"], record["longitude"]
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        result.errors.append(ValidationError(INVALID_GPS, f"GPS ({lat}, {lon}) outside valid range"))

    if record["fuel_percent"] < 0:
        result.errors.append(ValidationError(INVALID_FUEL, f"fuel_percent {record['fuel_percent']} is negative"))
    if record["battery_percent"] < 0:
        result.errors.append(ValidationError(INVALID_BATTERY, f"battery_percent {record['battery_percent']} is negative"))

    temp = record["engine_temperature_c"]
    if not th.engine_temp_min_valid <= temp <= th.engine_temp_max_valid:
        result.errors.append(ValidationError(
            INVALID_ENGINE_TEMP,
            f"engine_temperature_c {temp} outside {th.engine_temp_min_valid}..{th.engine_temp_max_valid}",
        ))

    rpm = record["rpm"]
    if rpm < 0 or rpm > th.rpm_max_valid:
        result.errors.append(ValidationError(INVALID_RPM, f"rpm {rpm} outside 0..{th.rpm_max_valid}"))

    return result
