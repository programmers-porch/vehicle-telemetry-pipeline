"""Transformation and the per-record ETL pipeline.

validate -> normalize -> detect outliers / alerts. No I/O here, so it is easy to test.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Optional

from alerts import generate_alerts, invalid_gps_alert
from config import Thresholds, load_thresholds
from validator import INVALID_GPS, parse_timestamp, validate_record

logger = logging.getLogger(__name__)

ACCEPTED = "accepted"
REJECTED = "rejected"


@dataclass
class ProcessResult:
    status: str
    raw: Any
    reading: Optional[dict[str, Any]] = None
    alerts: list[dict[str, str]] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)          # "CODE: message" for rejections
    modifications: list[str] = field(default_factory=list)   # what normalization changed


def transform_record(record: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Normalize a VALID record. Returns (reading, modifications).

    - fuel/battery clamped to 0..100 (values above 100 are sensor glitches)
    - numeric fields rounded to sensible precision
    - rpm cast to int, timestamp parsed to aware UTC datetime
    """
    mods: list[str] = []
    reading: dict[str, Any] = {
        "vehicle_id": record["vehicle_id"],
        "recorded_at": parse_timestamp(record["timestamp"]),
        "speed_kmh": round(float(record["speed_kmh"]), 1),
        "latitude": round(float(record["latitude"]), 6),
        "longitude": round(float(record["longitude"]), 6),
        "engine_temperature_c": round(float(record["engine_temperature_c"]), 1),
        "rpm": int(round(record["rpm"])),
    }
    for src, label in (("fuel_percent", "fuel"), ("battery_percent", "battery")):
        value = float(record[src])
        if value > 100:
            mods.append(f"{label} {value} clamped to 100")
            value = 100.0
        reading[src] = round(value, 1)
    return reading, mods


def process_record(raw: Any, thresholds: Optional[Thresholds] = None) -> ProcessResult:
    """Run one raw record through validation, transformation and alerting."""
    th = thresholds or load_thresholds()
    validation = validate_record(raw, th)

    if not validation.is_valid:
        result = ProcessResult(
            status=REJECTED,
            raw=raw,
            errors=[f"{e.code}: {e.message}" for e in validation.errors],
        )
        if validation.has(INVALID_GPS) and isinstance(raw, dict):
            result.alerts.append(invalid_gps_alert(raw))
        logger.warning("Record rejected: %s | raw=%s", result.errors, raw)
        return result

    reading, mods = transform_record(raw)
    alerts = generate_alerts(reading, th)
    for m in mods:
        logger.info("Record modified (%s @ %s): %s", reading["vehicle_id"], raw["timestamp"], m)
    return ProcessResult(status=ACCEPTED, raw=raw, reading=reading, alerts=alerts, modifications=mods)


def process_batch(records: list[Any], thresholds: Optional[Thresholds] = None) -> list[ProcessResult]:
    th = thresholds or load_thresholds()
    return [process_record(r, th) for r in records]
