"""Database connection handling for the API.

One short-lived connection per request (FastAPI dependency). That is simple, safe, and fine for a
small read-only API on a small RDS instance; swap in a pool if load ever demands it.
Credentials come from environment variables only.
"""
from __future__ import annotations

import logging
import os
from typing import Any, Iterator

import psycopg2
from psycopg2.extras import RealDictCursor

logger = logging.getLogger(__name__)


class DatabaseUnavailable(Exception):
    """The database cannot be reached or is misconfigured."""


def connect() -> Any:
    try:
        conn = psycopg2.connect(
            host=os.environ["DB_HOST"],
            port=int(os.getenv("DB_PORT", "5432")),
            dbname=os.environ["DB_NAME"],
            user=os.environ["DB_USER"],
            password=os.environ["DB_PASSWORD"],
            connect_timeout=int(os.getenv("DB_CONNECT_TIMEOUT", "5")),
            cursor_factory=RealDictCursor,
            options="-c default_transaction_read_only=on -c statement_timeout=10000",
        )
    except KeyError as exc:
        raise DatabaseUnavailable(f"missing environment variable {exc}") from exc
    except psycopg2.Error as exc:
        raise DatabaseUnavailable(f"cannot connect: {exc}") from exc
    return conn


def get_db() -> Iterator[Any]:
    """FastAPI dependency: yields a connection and always closes it."""
    conn = connect()
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:  # never mask the real error
            logger.warning("Error closing DB connection", exc_info=True)
