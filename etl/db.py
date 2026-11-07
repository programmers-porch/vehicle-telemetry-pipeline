"""PostgreSQL persistence for ETL results.

Credentials come from environment variables (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASSWORD).
In AWS the password should be injected via Secrets Manager / Lambda env config, never hard-coded.
"""
from __future__ import annotations

import logging
import os
import re
from dataclasses import dataclass
from typing import Any, Iterable

from config import VEHICLE_ID_PATTERN

logger = logging.getLogger(__name__)


class DatabaseError(Exception):
    """Transient/infrastructure DB failure (connection, SQL). Callers may retry."""


@dataclass
class SaveStats:
    inserted: int = 0
    duplicates: int = 0
    alerts_inserted: int = 0
    unlinked_alerts_inserted: int = 0


def connect() -> Any:
    """Open a connection from environment variables."""
    import psycopg2  # lazy: keeps pure-logic imports/tests light

    try:
        return psycopg2.connect(
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
        )
    except KeyError as exc:
        raise DatabaseError(f"Missing database environment variable: {exc}") from exc
    except psycopg2.OperationalError as exc:
        raise DatabaseError(f"Cannot connect to database: {exc}") from exc


_INSERT_VEHICLE = "INSERT INTO vehicles (vehicle_id) VALUES (%s) ON CONFLICT (vehicle_id) DO NOTHING"

_INSERT_READING = """
INSERT INTO telemetry_readings
    (vehicle_id, recorded_at, speed_kmh, latitude, longitude,
     fuel_percent, battery_percent, engine_temperature_c, rpm)
VALUES (%(vehicle_id)s, %(recorded_at)s, %(speed_kmh)s, %(latitude)s, %(longitude)s,
        %(fuel_percent)s, %(battery_percent)s, %(engine_temperature_c)s, %(rpm)s)
ON CONFLICT (vehicle_id, recorded_at) DO NOTHING
RETURNING reading_id
"""

_INSERT_ALERT = """
INSERT INTO alerts (vehicle_id, reading_id, alert_type, severity, message)
VALUES (%s, %s, %s, %s, %s)
"""

# Alerts for rejected records have no reading to dedupe against, so S3 event redelivery would
# repeat them. The message embeds the record timestamp, so (vehicle, type, message) identifies it.
_INSERT_UNLINKED_ALERT = """
INSERT INTO alerts (vehicle_id, reading_id, alert_type, severity, message)
SELECT %s, NULL, %s, %s, %s
WHERE NOT EXISTS (
    SELECT 1 FROM alerts
    WHERE vehicle_id = %s AND reading_id IS NULL AND alert_type = %s AND message = %s
)
"""


def save_results(conn: Any, results: Iterable[Any]) -> SaveStats:
    """Persist ProcessResult objects in ONE transaction.

    - accepted readings are inserted (duplicates by vehicle+timestamp are skipped, and
      their alerts are skipped too so re-delivery doesn't double-alert)
    - alerts on rejected records (e.g. INVALID_GPS) are stored with reading_id NULL
    """
    stats = SaveStats()
    try:
        with conn.cursor() as cur:
            for res in results:
                if res.reading is not None:
                    r = res.reading
                    cur.execute(_INSERT_VEHICLE, (r["vehicle_id"],))
                    cur.execute(_INSERT_READING, r)
                    row = cur.fetchone()
                    if row is None:
                        stats.duplicates += 1
                        logger.info("Duplicate reading skipped: %s @ %s", r["vehicle_id"], r["recorded_at"])
                        continue
                    stats.inserted += 1
                    for a in res.alerts:
                        cur.execute(_INSERT_ALERT, (r["vehicle_id"], row[0], a["alert_type"], a["severity"], a["message"]))
                        stats.alerts_inserted += 1
                elif (
                    res.alerts
                    and isinstance(res.raw, dict)
                    and isinstance(res.raw.get("vehicle_id"), str)
                    and re.match(VEHICLE_ID_PATTERN, res.raw["vehicle_id"])
                ):
                    vid = res.raw["vehicle_id"]
                    cur.execute(_INSERT_VEHICLE, (vid,))
                    for a in res.alerts:
                        cur.execute(
                            _INSERT_UNLINKED_ALERT,
                            (vid, a["alert_type"], a["severity"], a["message"], vid, a["alert_type"], a["message"]),
                        )
                        stats.unlinked_alerts_inserted += cur.rowcount
        conn.commit()
    except Exception as exc:
        conn.rollback()
        raise DatabaseError(f"Failed to save results: {exc}") from exc
    return stats
