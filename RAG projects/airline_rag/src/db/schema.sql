-- Airline RAG prototype (Phase 2) SQLite schema
-- Enables foreign key enforcement for this connection.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS airports (
    airport_code TEXT PRIMARY KEY,          -- e.g. "DEL", "BOM"
    city         TEXT NOT NULL,
    name         TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS employees (
    employee_id TEXT PRIMARY KEY,           -- e.g. "E001"
    full_name   TEXT NOT NULL,
    role        TEXT NOT NULL CHECK (role IN ('pilot', 'cabin_crew', 'ground_staff', 'admin')),
    hub_airport TEXT NOT NULL REFERENCES airports(airport_code),
    email       TEXT,
    phone       TEXT,
    hire_date   TEXT,                       -- ISO date, e.g. "2021-04-12"
    status      TEXT NOT NULL CHECK (status IN ('active', 'on_leave'))
);

-- Pilot-specific details; only rows for employees whose role is 'pilot'.
CREATE TABLE IF NOT EXISTS pilots (
    employee_id     TEXT PRIMARY KEY REFERENCES employees(employee_id),
    license_no      TEXT NOT NULL,
    rank            TEXT NOT NULL CHECK (rank IN ('Captain', 'First Officer')),
    aircraft_rating TEXT NOT NULL,          -- semicolon-separated, e.g. "A320;A321"
    total_hours     INTEGER NOT NULL CHECK (total_hours >= 0)
);

CREATE TABLE IF NOT EXISTS aircraft (
    aircraft_id TEXT PRIMARY KEY,           -- e.g. "AC01"
    model       TEXT NOT NULL,              -- e.g. "A320neo"
    total_seats INTEGER NOT NULL CHECK (total_seats > 0),
    status      TEXT NOT NULL CHECK (status IN ('active', 'maintenance'))
);

-- A specific dated flight instance.
CREATE TABLE IF NOT EXISTS flights (
    flight_id      TEXT PRIMARY KEY,        -- e.g. "F1001"
    flight_no      TEXT NOT NULL,           -- e.g. "AI-204"
    origin_airport TEXT NOT NULL REFERENCES airports(airport_code),
    dest_airport   TEXT NOT NULL REFERENCES airports(airport_code),
    departure_time TEXT NOT NULL,           -- ISO datetime, e.g. "2026-12-24 09:30"
    arrival_time   TEXT NOT NULL,           -- ISO datetime, e.g. "2026-12-24 11:45"
    aircraft_id    TEXT NOT NULL REFERENCES aircraft(aircraft_id),
    status         TEXT NOT NULL CHECK (status IN ('scheduled', 'departed', 'arrived', 'cancelled'))
);

-- Links employees (pilots and cabin crew) to specific flights.
CREATE TABLE IF NOT EXISTS crew_assignments (
    assignment_id TEXT PRIMARY KEY,         -- e.g. "A001"
    flight_id     TEXT NOT NULL REFERENCES flights(flight_id),
    employee_id   TEXT NOT NULL REFERENCES employees(employee_id),
    duty_role     TEXT NOT NULL CHECK (duty_role IN ('captain', 'first_officer', 'cabin_crew')),
    UNIQUE (flight_id, employee_id)
);

CREATE TABLE IF NOT EXISTS passengers (
    passenger_id TEXT PRIMARY KEY,          -- e.g. "P001"
    full_name    TEXT NOT NULL,
    dob          TEXT,                      -- ISO date, e.g. "1991-07-18"
    email        TEXT,
    phone        TEXT
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id      TEXT PRIMARY KEY,       -- e.g. "B001"
    passenger_id    TEXT NOT NULL REFERENCES passengers(passenger_id),
    flight_id       TEXT NOT NULL REFERENCES flights(flight_id),
    seat_no         TEXT,
    travel_class    TEXT NOT NULL CHECK (travel_class IN ('economy', 'business')),
    booking_status  TEXT NOT NULL CHECK (booking_status IN ('confirmed', 'cancelled', 'checked_in')),
    special_request TEXT
);
