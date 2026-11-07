-- Vehicle Telemetry schema (PostgreSQL). Idempotent: safe to run more than once.

CREATE TABLE IF NOT EXISTS vehicles (
    vehicle_id        VARCHAR(10) PRIMARY KEY,
    vehicle_type      VARCHAR(50) NOT NULL DEFAULT 'UNKNOWN',
    manufacturer      VARCHAR(100),
    model             VARCHAR(100),
    manufacture_year  SMALLINT CHECK (manufacture_year BETWEEN 1980 AND 2100),
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS telemetry_readings (
    reading_id            BIGSERIAL PRIMARY KEY,
    vehicle_id            VARCHAR(10) NOT NULL REFERENCES vehicles(vehicle_id),
    recorded_at           TIMESTAMPTZ NOT NULL,
    speed_kmh             REAL NOT NULL CHECK (speed_kmh >= 0),
    latitude              DOUBLE PRECISION NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude             DOUBLE PRECISION NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    fuel_percent          REAL NOT NULL CHECK (fuel_percent BETWEEN 0 AND 100),
    battery_percent       REAL NOT NULL CHECK (battery_percent BETWEEN 0 AND 100),
    engine_temperature_c  REAL NOT NULL,
    rpm                   INTEGER NOT NULL CHECK (rpm >= 0),
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Makes S3 event redelivery / re-processing idempotent (duplicate telemetry is skipped).
    CONSTRAINT uq_reading_vehicle_time UNIQUE (vehicle_id, recorded_at)
);

-- reading_id is nullable: an INVALID_GPS alert refers to a rejected record that has no stored reading.
CREATE TABLE IF NOT EXISTS alerts (
    alert_id    BIGSERIAL PRIMARY KEY,
    vehicle_id  VARCHAR(10) NOT NULL REFERENCES vehicles(vehicle_id),
    reading_id  BIGINT REFERENCES telemetry_readings(reading_id) ON DELETE CASCADE,
    alert_type  VARCHAR(40) NOT NULL,
    severity    VARCHAR(10) NOT NULL CHECK (severity IN ('INFO', 'WARNING', 'CRITICAL')),
    message     TEXT NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Per-vehicle time-series queries (the UNIQUE constraint already indexes (vehicle_id, recorded_at) ASC;
-- this one serves "latest first" pagination).
CREATE INDEX IF NOT EXISTS idx_readings_vehicle_time_desc ON telemetry_readings (vehicle_id, recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_readings_recorded_at ON telemetry_readings (recorded_at);
CREATE INDEX IF NOT EXISTS idx_alerts_vehicle_created ON alerts (vehicle_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_alerts_severity ON alerts (severity);
CREATE INDEX IF NOT EXISTS idx_alerts_reading_id ON alerts (reading_id);

-- Seed demo fleet (matches the generator).
INSERT INTO vehicles (vehicle_id, vehicle_type, manufacturer, model, manufacture_year) VALUES
    ('VH001', 'Truck',   'Tata',     'Prima 4928',  2021),
    ('VH002', 'Van',     'Mahindra', 'Supro',       2022),
    ('VH003', 'Sedan',   'Toyota',   'Camry',       2023),
    ('VH004', 'SUV',     'Hyundai',  'Creta',       2022),
    ('VH005', 'Bus',     'Ashok Leyland', 'Lynx',   2020)
ON CONFLICT (vehicle_id) DO NOTHING;
