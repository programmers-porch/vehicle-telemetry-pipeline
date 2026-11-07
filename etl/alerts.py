"""Alert generation from (already validated/normalized) readings."""
from __future__ import annotations

from typing import Any, Optional

from config import Thresholds, load_thresholds

INFO, WARNING, CRITICAL = "INFO", "WARNING", "CRITICAL"

LOW_FUEL = "LOW_FUEL"
LOW_BATTERY = "LOW_BATTERY"
HIGH_ENGINE_TEMPERATURE = "HIGH_ENGINE_TEMPERATURE"
HIGH_RPM = "HIGH_RPM"
INVALID_GPS = "INVALID_GPS"
OVERSPEED = "OVERSPEED"


def _alert(alert_type: str, severity: str, message: str) -> dict[str, str]:
    return {"alert_type": alert_type, "severity": severity, "message": message}


def _low_level(value: float, info: float, warning: float, critical: float) -> Optional[str]:
    if value <= critical:
        return CRITICAL
    if value <= warning:
        return WARNING
    if value <= info:
        return INFO
    return None


def _high_level(value: float, warning: float, critical: float) -> Optional[str]:
    if value >= critical:
        return CRITICAL
    if value >= warning:
        return WARNING
    return None


def generate_alerts(reading: dict[str, Any], thresholds: Optional[Thresholds] = None) -> list[dict[str, str]]:
    """Return the alerts triggered by one valid reading."""
    th = thresholds or load_thresholds()
    alerts: list[dict[str, str]] = []

    sev = _low_level(reading["fuel_percent"], th.low_fuel_info, th.low_fuel_warning, th.low_fuel_critical)
    if sev:
        alerts.append(_alert(LOW_FUEL, sev, f"Fuel at {reading['fuel_percent']}%"))

    sev = _low_level(reading["battery_percent"], th.low_battery_info, th.low_battery_warning, th.low_battery_critical)
    if sev:
        alerts.append(_alert(LOW_BATTERY, sev, f"Battery at {reading['battery_percent']}%"))

    sev = _high_level(reading["engine_temperature_c"], th.engine_temp_warning, th.engine_temp_critical)
    if sev:
        alerts.append(_alert(HIGH_ENGINE_TEMPERATURE, sev, f"Engine temperature {reading['engine_temperature_c']} C"))

    sev = _high_level(reading["rpm"], th.rpm_warning, th.rpm_critical)
    if sev:
        alerts.append(_alert(HIGH_RPM, sev, f"RPM {reading['rpm']}"))

    sev = _high_level(reading["speed_kmh"], th.overspeed_warning, th.overspeed_critical)
    if sev:
        alerts.append(_alert(OVERSPEED, sev, f"Speed {reading['speed_kmh']} km/h"))

    return alerts


def invalid_gps_alert(raw: dict[str, Any]) -> dict[str, str]:
    """Alert for a record rejected because of invalid GPS (it has no stored reading)."""
    return _alert(
        INVALID_GPS,
        WARNING,
        f"Invalid GPS ({raw.get('latitude')}, {raw.get('longitude')}) at {raw.get('timestamp')}; reading rejected",
    )
