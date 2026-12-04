"""Vehicle Telemetry REST API (read-only).

Run locally:  uvicorn app:app --reload   (from the api/ directory)
Docs:         /docs (Swagger UI), /redoc, /openapi.json
"""
from __future__ import annotations

import hmac
import logging
import os
from datetime import datetime
from typing import Annotated, Any, Optional

import psycopg2
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Security
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

import models
import schemas
from database import DatabaseUnavailable, get_db

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("api")

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Required when the server sets API_KEY")


def require_api_key(request: Request, supplied: Optional[str] = Security(_api_key_header)) -> None:
    """Optional shared-secret check.

    Disabled when the API_KEY environment variable is unset or empty (local development).
    When set, every endpoint except /health requires a matching X-API-Key header.
    The comparison is constant-time. The key itself is never logged.
    """
    expected = os.getenv("API_KEY", "")
    if not expected or request.url.path == "/health":
        return
    if supplied is None or not hmac.compare_digest(supplied.encode(), expected.encode()):
        logger.warning("Rejected request to %s: missing or invalid API key", request.url.path)
        raise HTTPException(status_code=401, detail="Invalid or missing API key", headers={"WWW-Authenticate": "ApiKey"})


app = FastAPI(
    title="Vehicle Telemetry API",
    version="1.0.0",
    description="Read-only access to vehicles, processed telemetry readings and alerts.",
    dependencies=[Depends(require_api_key)],
)

DB = Annotated[Any, Depends(get_db)]
VehicleId = Annotated[str, Path(pattern=r"^VH\d{3}$", description="Vehicle id, e.g. VH001", examples=["VH001"])]
Limit = Annotated[int, Query(ge=1, le=500, description="Page size")]
Offset = Annotated[int, Query(ge=0, description="Rows to skip")]

NOT_FOUND = {404: {"model": schemas.ErrorResponse, "description": "Vehicle not found"}}
UNAVAILABLE = {503: {"model": schemas.ErrorResponse, "description": "Database unavailable"}}


# ---------- error handling ----------
@app.exception_handler(DatabaseUnavailable)
async def _db_unavailable(request: Request, exc: DatabaseUnavailable) -> JSONResponse:
    logger.error("Database unavailable on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": "Database unavailable"})


@app.exception_handler(psycopg2.Error)
async def _db_error(request: Request, exc: psycopg2.Error) -> JSONResponse:
    # Details go to the log, never to the client.
    logger.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": "Database error"})


def _require_vehicle(conn: Any, vehicle_id: str) -> None:
    if not models.vehicle_exists(conn, vehicle_id):
        raise HTTPException(status_code=404, detail=f"Vehicle '{vehicle_id}' not found")


def _check_range(start: Optional[datetime], end: Optional[datetime]) -> None:
    if start is not None and end is not None and start > end:
        raise HTTPException(status_code=422, detail="'start' must not be after 'end'")


# ---------- endpoints ----------
@app.get("/health", response_model=schemas.HealthResponse, responses=UNAVAILABLE, tags=["system"])
def health() -> Any:
    """Liveness + database connectivity. Returns 503 if the database cannot be reached."""
    from database import connect  # resolved at call time so tests can monkeypatch it

    try:
        conn = connect()
        try:
            models.ping(conn)
        finally:
            conn.close()
    except (DatabaseUnavailable, psycopg2.Error) as exc:
        logger.error("Health check failed: %s", exc)
        return JSONResponse(status_code=503, content={"status": "degraded", "database": "down"})
    return {"status": "ok", "database": "up"}


@app.get("/api/vehicles", response_model=schemas.Page[schemas.Vehicle], responses=UNAVAILABLE, tags=["vehicles"])
def list_vehicles(conn: DB, limit: Limit = 50, offset: Offset = 0) -> Any:
    items, total = models.list_vehicles(conn, limit, offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get(
    "/api/vehicles/{vehicle_id}",
    response_model=schemas.VehicleDetail,
    responses={**NOT_FOUND, **UNAVAILABLE},
    tags=["vehicles"],
)
def get_vehicle(vehicle_id: VehicleId, conn: DB) -> Any:
    vehicle = models.get_vehicle(conn, vehicle_id)
    if vehicle is None:
        raise HTTPException(status_code=404, detail=f"Vehicle '{vehicle_id}' not found")
    return vehicle


@app.get(
    "/api/vehicles/{vehicle_id}/telemetry",
    response_model=schemas.Page[schemas.TelemetryReading],
    responses={**NOT_FOUND, **UNAVAILABLE},
    tags=["telemetry"],
)
def vehicle_telemetry(
    vehicle_id: VehicleId,
    conn: DB,
    limit: Limit = 50,
    offset: Offset = 0,
    start: Annotated[Optional[datetime], Query(description="Only readings at/after this ISO-8601 time")] = None,
    end: Annotated[Optional[datetime], Query(description="Only readings at/before this ISO-8601 time")] = None,
) -> Any:
    """Readings for one vehicle, newest first."""
    _check_range(start, end)
    _require_vehicle(conn, vehicle_id)
    items, total = models.list_telemetry(conn, vehicle_id, limit, offset, start, end)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get("/api/alerts", response_model=schemas.Page[schemas.Alert], responses=UNAVAILABLE, tags=["alerts"])
def list_alerts(
    conn: DB,
    limit: Limit = 50,
    offset: Offset = 0,
    severity: Optional[schemas.Severity] = None,
    alert_type: Annotated[Optional[str], Query(max_length=40, pattern=r"^[A-Z_]+$")] = None,
    vehicle_id: Annotated[Optional[str], Query(pattern=r"^VH\d{3}$")] = None,
) -> Any:
    """All alerts, newest first, optionally filtered."""
    items, total = models.list_alerts(
        conn, limit, offset, vehicle_id=vehicle_id,
        severity=severity.value if severity else None, alert_type=alert_type,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@app.get(
    "/api/vehicles/{vehicle_id}/alerts",
    response_model=schemas.Page[schemas.Alert],
    responses={**NOT_FOUND, **UNAVAILABLE},
    tags=["alerts"],
)
def vehicle_alerts(
    vehicle_id: VehicleId,
    conn: DB,
    limit: Limit = 50,
    offset: Offset = 0,
    severity: Optional[schemas.Severity] = None,
    alert_type: Annotated[Optional[str], Query(max_length=40, pattern=r"^[A-Z_]+$")] = None,
) -> Any:
    """Alerts for one vehicle, newest first."""
    _require_vehicle(conn, vehicle_id)
    items, total = models.list_alerts(
        conn, limit, offset, vehicle_id=vehicle_id,
        severity=severity.value if severity else None, alert_type=alert_type,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}
