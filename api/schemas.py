"""Pydantic response models."""
from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Generic, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class Severity(str, Enum):
    INFO = "INFO"
    WARNING = "WARNING"
    CRITICAL = "CRITICAL"


class HealthResponse(BaseModel):
    status: str = Field(examples=["ok"])
    database: str = Field(examples=["up"])


class ErrorResponse(BaseModel):
    detail: str


class Vehicle(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    vehicle_id: str
    vehicle_type: str
    manufacturer: Optional[str] = None
    model: Optional[str] = None
    manufacture_year: Optional[int] = None
    created_at: datetime


class VehicleDetail(Vehicle):
    reading_count: int
    alert_count: int
    last_reading_at: Optional[datetime] = None


class TelemetryReading(BaseModel):
    reading_id: int
    vehicle_id: str
    recorded_at: datetime
    speed_kmh: float
    latitude: float
    longitude: float
    fuel_percent: float
    battery_percent: float
    engine_temperature_c: float
    rpm: int


class Alert(BaseModel):
    alert_id: int
    vehicle_id: str
    reading_id: Optional[int] = Field(default=None, description="NULL for alerts about rejected records (e.g. INVALID_GPS)")
    alert_type: str
    severity: Severity
    message: str
    created_at: datetime


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int = Field(description="Total rows matching the filters, ignoring pagination")
    limit: int
    offset: int
