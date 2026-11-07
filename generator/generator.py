"""Simulated vehicle telemetry generator.

Produces realistic readings for a small fleet and occasionally injects
abnormal values so the ETL stage can demonstrate validation and alerting.

Standard library only, so it runs anywhere (laptop, EC2) without extra deps.
"""
from __future__ import annotations

import argparse
import json
import os
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

VEHICLE_IDS = ["VH001", "VH002", "VH003", "VH004", "VH005"]

ANOMALY_TYPES = [
    "negative_speed",
    "invalid_gps",
    "rpm_too_high",
    "fuel_over_100",
    "battery_over_100",
    "extreme_engine_temp",
]


@dataclass
class VehicleState:
    """Mutable state of one simulated vehicle so readings evolve smoothly."""

    vehicle_id: str
    latitude: float
    longitude: float
    speed_kmh: float = 40.0
    fuel_percent: float = 80.0
    battery_percent: float = 90.0
    engine_temperature_c: float = 85.0
    rpm: float = 1500.0
    heading_deg: float = field(default_factory=lambda: random.uniform(0, 360))


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def initial_fleet(rng: random.Random, vehicle_ids: Optional[list[str]] = None) -> dict[str, VehicleState]:
    """Create starting state for each vehicle, near central India."""
    fleet: dict[str, VehicleState] = {}
    for vid in vehicle_ids or VEHICLE_IDS:
        fleet[vid] = VehicleState(
            vehicle_id=vid,
            latitude=round(rng.uniform(19.5, 21.5), 4),
            longitude=round(rng.uniform(75.5, 77.5), 4),
            speed_kmh=rng.uniform(20, 80),
            fuel_percent=rng.uniform(40, 95),
            battery_percent=rng.uniform(60, 98),
            engine_temperature_c=rng.uniform(80, 95),
            rpm=rng.uniform(1200, 2800),
            heading_deg=rng.uniform(0, 360),
        )
    return fleet


def step_vehicle(state: VehicleState, rng: random.Random, dt_seconds: float = 60.0) -> VehicleState:
    """Advance a vehicle by one time step using a bounded random walk."""
    state.speed_kmh = _clamp(state.speed_kmh + rng.gauss(0, 6), 0, 130)
    state.heading_deg = (state.heading_deg + rng.gauss(0, 10)) % 360
    # ~111 km per degree of latitude; crude but plausible movement.
    distance_km = state.speed_kmh * dt_seconds / 3600.0
    import math

    rad = math.radians(state.heading_deg)
    state.latitude = _clamp(state.latitude + (distance_km * math.cos(rad)) / 111.0, -89.0, 89.0)
    state.longitude = _clamp(
        state.longitude + (distance_km * math.sin(rad)) / (111.0 * max(0.1, math.cos(math.radians(state.latitude)))),
        -179.0,
        179.0,
    )
    state.fuel_percent = _clamp(state.fuel_percent - rng.uniform(0.0, 0.15), 0, 100)
    state.battery_percent = _clamp(state.battery_percent + rng.gauss(0, 0.3), 0, 100)
    target_temp = 80 + state.speed_kmh * 0.12
    state.engine_temperature_c = _clamp(
        state.engine_temperature_c + (target_temp - state.engine_temperature_c) * 0.2 + rng.gauss(0, 0.8),
        60,
        120,
    )
    state.rpm = _clamp(800 + state.speed_kmh * 25 + rng.gauss(0, 120), 700, 6500)
    return state


def state_to_reading(state: VehicleState, timestamp: datetime) -> dict[str, Any]:
    """Convert vehicle state to a telemetry record (JSON-serializable)."""
    return {
        "vehicle_id": state.vehicle_id,
        "timestamp": timestamp.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "speed_kmh": round(state.speed_kmh, 1),
        "latitude": round(state.latitude, 4),
        "longitude": round(state.longitude, 4),
        "fuel_percent": round(state.fuel_percent, 1),
        "battery_percent": round(state.battery_percent, 1),
        "engine_temperature_c": round(state.engine_temperature_c, 1),
        "rpm": int(round(state.rpm)),
    }


def inject_anomaly(reading: dict[str, Any], rng: random.Random, anomaly: Optional[str] = None) -> dict[str, Any]:
    """Return a copy of ``reading`` with one abnormal value injected."""
    bad = dict(reading)
    kind = anomaly or rng.choice(ANOMALY_TYPES)
    if kind == "negative_speed":
        bad["speed_kmh"] = round(-rng.uniform(1, 50), 1)
    elif kind == "invalid_gps":
        if rng.random() < 0.5:
            bad["latitude"] = round(rng.choice([-1, 1]) * rng.uniform(91, 200), 4)
        else:
            bad["longitude"] = round(rng.choice([-1, 1]) * rng.uniform(181, 400), 4)
    elif kind == "rpm_too_high":
        bad["rpm"] = rng.randint(9000, 15000)
    elif kind == "fuel_over_100":
        bad["fuel_percent"] = round(rng.uniform(100.5, 160), 1)
    elif kind == "battery_over_100":
        bad["battery_percent"] = round(rng.uniform(100.5, 160), 1)
    elif kind == "extreme_engine_temp":
        bad["engine_temperature_c"] = round(rng.uniform(130, 220), 1)
    else:
        raise ValueError(f"Unknown anomaly type: {kind}")
    return bad


def generate_batch(
    fleet: dict[str, VehicleState],
    rng: random.Random,
    timestamp: Optional[datetime] = None,
    anomaly_rate: float = 0.08,
) -> list[dict[str, Any]]:
    """Generate one reading per vehicle, occasionally abnormal."""
    ts = timestamp or datetime.now(timezone.utc)
    batch: list[dict[str, Any]] = []
    for state in fleet.values():
        step_vehicle(state, rng)
        reading = state_to_reading(state, ts)
        if rng.random() < anomaly_rate:
            reading = inject_anomaly(reading, rng)
        batch.append(reading)
    return batch


def build_s3_key(timestamp: datetime) -> str:
    """S3 key layout: raw/YYYY/MM/DD/telemetry_HHMMSS.json (UTC)."""
    ts = timestamp.astimezone(timezone.utc)
    return f"raw/{ts:%Y}/{ts:%m}/{ts:%d}/telemetry_{ts:%H%M%S}.json"


def write_batch_to_file(batch: list[dict[str, Any]], timestamp: datetime, output_dir: str | Path) -> Path:
    """Write a batch to ``output_dir`` mirroring the S3 key layout."""
    path = Path(output_dir) / build_s3_key(timestamp)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(batch, indent=2), encoding="utf-8")
    return path


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate simulated vehicle telemetry JSON files.")
    parser.add_argument("--batches", type=int, default=1, help="Number of batch files to generate")
    parser.add_argument("--vehicles", type=int, default=int(os.getenv("GENERATOR_VEHICLE_COUNT", "5")))
    parser.add_argument("--anomaly-rate", type=float, default=float(os.getenv("GENERATOR_ANOMALY_RATE", "0.08")))
    parser.add_argument("--output-dir", default=os.getenv("GENERATOR_OUTPUT_DIR", "output"))
    parser.add_argument("--seed", type=int, default=None, help="Seed for reproducible output")
    args = parser.parse_args(argv)

    if not 1 <= args.vehicles <= len(VEHICLE_IDS):
        parser.error(f"--vehicles must be between 1 and {len(VEHICLE_IDS)}")
    if not 0.0 <= args.anomaly_rate <= 1.0:
        parser.error("--anomaly-rate must be between 0 and 1")

    rng = random.Random(args.seed)
    fleet = initial_fleet(rng, VEHICLE_IDS[: args.vehicles])
    now = datetime.now(timezone.utc)
    for i in range(args.batches):
        ts = datetime.fromtimestamp(now.timestamp() + i * 60, tz=timezone.utc)
        batch = generate_batch(fleet, rng, ts, args.anomaly_rate)
        path = write_batch_to_file(batch, ts, args.output_dir)
        print(f"Wrote {len(batch)} readings -> {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
