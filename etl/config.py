"""Central, environment-overridable thresholds for validation and alerting.

Every threshold lives here so nothing is scattered through the code.
Override any value with an env var named ``TH_<FIELD_NAME_UPPERCASE>``,
e.g. ``TH_RPM_WARNING=5500``.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, fields


@dataclass(frozen=True)
class Thresholds:
    # --- Hard validity limits: outside these the reading is physically impossible -> REJECT ---
    speed_max_valid: float = 300.0
    engine_temp_min_valid: float = -50.0
    engine_temp_max_valid: float = 250.0
    rpm_max_valid: float = 20000.0

    # --- Alert thresholds: reading is kept, but an alert is raised ---
    overspeed_warning: float = 120.0
    overspeed_critical: float = 150.0

    low_fuel_info: float = 25.0
    low_fuel_warning: float = 15.0
    low_fuel_critical: float = 5.0

    low_battery_info: float = 30.0
    low_battery_warning: float = 20.0
    low_battery_critical: float = 10.0

    engine_temp_warning: float = 105.0
    engine_temp_critical: float = 115.0

    rpm_warning: float = 6000.0
    rpm_critical: float = 8000.0


def load_thresholds(env: dict[str, str] | None = None) -> Thresholds:
    """Build Thresholds, applying any ``TH_*`` environment overrides."""
    source = os.environ if env is None else env
    overrides: dict[str, float] = {}
    for f in fields(Thresholds):
        raw = source.get(f"TH_{f.name.upper()}")
        if raw is not None:
            try:
                overrides[f.name] = float(raw)
            except ValueError as exc:
                raise ValueError(f"Invalid value for TH_{f.name.upper()}: {raw!r}") from exc
    return Thresholds(**overrides)


VEHICLE_ID_PATTERN = r"^VH\d{3}$"
