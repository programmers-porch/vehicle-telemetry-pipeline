"""One-off database administration Lambda (invoke manually; not wired to any trigger).

    {"action": "init"}    apply schema.sql (idempotent), then report status
    {"action": "status"}  (default) report server version, row counts, alert breakdown, latest reading time

Why a Lambda: the RDS instance is private (no public address), so a function running in the same VPC is
the cheapest way to reach it for setup and verification without paying for an extra EC2 instance.
Never returns credentials. Uses the same DB_* environment variables as the ETL Lambda.

STATUS: implemented; tested locally against PostgreSQL. NOT deployed until the user creates the function.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any

import db

logger = logging.getLogger()
logger.setLevel(os.getenv("LOG_LEVEL", "INFO"))

SCHEMA_PATH = Path(__file__).with_name("schema.sql")
TABLES = ("vehicles", "telemetry_readings", "alerts")  # fixed list: safe to interpolate


def init_schema(conn: Any) -> None:
    """Apply schema.sql. It is idempotent (IF NOT EXISTS / ON CONFLICT DO NOTHING)."""
    sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.commit()
    logger.info("Schema applied from %s", SCHEMA_PATH.name)


def status(conn: Any) -> dict[str, Any]:
    """Return non-secret facts about the database."""
    result: dict[str, Any] = {}
    with conn.cursor() as cur:
        cur.execute("SELECT version()")
        result["server_version"] = cur.fetchone()[0]
        cur.execute("SELECT current_database(), current_user")
        result["database"], result["user"] = cur.fetchone()

        counts: dict[str, Any] = {}
        for table in TABLES:
            cur.execute("SELECT to_regclass(%s)", (f"public.{table}",))
            if cur.fetchone()[0] is None:
                counts[table] = None  # table does not exist yet
                continue
            cur.execute(f"SELECT count(*) FROM {table}")
            counts[table] = cur.fetchone()[0]
        result["row_counts"] = counts

        if counts.get("telemetry_readings") is not None:
            cur.execute("SELECT max(recorded_at) FROM telemetry_readings")
            latest = cur.fetchone()[0]
            result["latest_reading_at"] = latest.isoformat() if latest else None
        if counts.get("alerts") is not None:
            cur.execute("SELECT alert_type, severity, count(*) FROM alerts GROUP BY 1, 2 ORDER BY 1, 2")
            result["alerts_by_type"] = [
                {"alert_type": t, "severity": s, "count": n} for t, s, n in cur.fetchall()
            ]
    conn.rollback()  # read-only work; end the transaction cleanly
    return result


def handler(event: Any, context: Any = None) -> dict[str, Any]:
    action = event.get("action", "status") if isinstance(event, dict) else "status"
    if action not in ("init", "status"):
        raise ValueError(f"unknown action {action!r}; use 'init' or 'status'")
    conn = db.connect()  # DatabaseError propagates so `lambda invoke` shows FunctionError
    try:
        if action == "init":
            init_schema(conn)
        out = status(conn)
        out["action"] = action
        logger.info("db_admin %s ok: %s", action, out["row_counts"])
        return out
    finally:
        try:
            conn.close()
        except Exception:
            logger.warning("Error closing DB connection", exc_info=True)
