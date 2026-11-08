"""Read-only query helpers. All SQL is parameterized; only fixed fragments are ever concatenated."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Optional


def ping(conn: Any) -> None:
    with conn.cursor() as cur:
        cur.execute("SELECT 1")
        cur.fetchone()


def list_vehicles(conn: Any, limit: int, offset: int) -> tuple[list[dict], int]:
    with conn.cursor() as cur:
        cur.execute("SELECT count(*) AS n FROM vehicles")
        total = cur.fetchone()["n"]
        cur.execute(
            "SELECT vehicle_id, vehicle_type, manufacturer, model, manufacture_year, created_at "
            "FROM vehicles ORDER BY vehicle_id LIMIT %s OFFSET %s",
            (limit, offset),
        )
        return cur.fetchall(), total


def vehicle_exists(conn: Any, vehicle_id: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("SELECT 1 FROM vehicles WHERE vehicle_id = %s", (vehicle_id,))
        return cur.fetchone() is not None


def get_vehicle(conn: Any, vehicle_id: str) -> Optional[dict]:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT v.vehicle_id, v.vehicle_type, v.manufacturer, v.model, v.manufacture_year, v.created_at,
                   (SELECT count(*) FROM telemetry_readings r WHERE r.vehicle_id = v.vehicle_id) AS reading_count,
                   (SELECT count(*) FROM alerts a WHERE a.vehicle_id = v.vehicle_id) AS alert_count,
                   (SELECT max(recorded_at) FROM telemetry_readings r WHERE r.vehicle_id = v.vehicle_id) AS last_reading_at
            FROM vehicles v WHERE v.vehicle_id = %s
            """,
            (vehicle_id,),
        )
        return cur.fetchone()


def list_telemetry(
    conn: Any,
    vehicle_id: str,
    limit: int,
    offset: int,
    start: Optional[datetime] = None,
    end: Optional[datetime] = None,
) -> tuple[list[dict], int]:
    where, params = ["vehicle_id = %s"], [vehicle_id]
    if start is not None:
        where.append("recorded_at >= %s")
        params.append(start)
    if end is not None:
        where.append("recorded_at <= %s")
        params.append(end)
    clause = " AND ".join(where)
    with conn.cursor() as cur:
        cur.execute(f"SELECT count(*) AS n FROM telemetry_readings WHERE {clause}", params)
        total = cur.fetchone()["n"]
        cur.execute(
            "SELECT reading_id, vehicle_id, recorded_at, speed_kmh, latitude, longitude, fuel_percent, "
            "battery_percent, engine_temperature_c, rpm FROM telemetry_readings "
            f"WHERE {clause} ORDER BY recorded_at DESC, reading_id DESC LIMIT %s OFFSET %s",
            [*params, limit, offset],
        )
        return cur.fetchall(), total


def list_alerts(
    conn: Any,
    limit: int,
    offset: int,
    vehicle_id: Optional[str] = None,
    severity: Optional[str] = None,
    alert_type: Optional[str] = None,
) -> tuple[list[dict], int]:
    where, params = [], []
    if vehicle_id is not None:
        where.append("vehicle_id = %s")
        params.append(vehicle_id)
    if severity is not None:
        where.append("severity = %s")
        params.append(severity)
    if alert_type is not None:
        where.append("alert_type = %s")
        params.append(alert_type)
    clause = ("WHERE " + " AND ".join(where)) if where else ""
    with conn.cursor() as cur:
        cur.execute(f"SELECT count(*) AS n FROM alerts {clause}", params)
        total = cur.fetchone()["n"]
        cur.execute(
            "SELECT alert_id, vehicle_id, reading_id, alert_type, severity, message, created_at FROM alerts "
            f"{clause} ORDER BY created_at DESC, alert_id DESC LIMIT %s OFFSET %s",
            [*params, limit, offset],
        )
        return cur.fetchall(), total
