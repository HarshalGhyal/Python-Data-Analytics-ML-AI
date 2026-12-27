"""Run sanity-check SQL queries against data/airline.db and print readable tables."""

from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "airline.db"


def print_table(headers: list[str], rows: list[tuple]) -> None:
    """Format query results as a plain-text aligned table."""
    if not rows:
        print("  (no rows)")
        return

    display_rows = [[("NULL" if val is None else str(val)) for val in row] for row in rows]
    widths = [
        max(len(headers[i]), *(len(r[i]) for r in display_rows))
        for i in range(len(headers))
    ]

    header_line = " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers)))
    separator = "-+-".join("-" * widths[i] for i in range(len(headers)))
    print(f"  {header_line}")
    print(f"  {separator}")
    for row in display_rows:
        print("  " + " | ".join(row[i].ljust(widths[i]) for i in range(len(headers))))


def run_check(conn: sqlite3.Connection, title: str, sql: str, params: tuple = ()) -> None:
    """Execute a SQL check query and print its title and formatted result."""
    print(f"\n=== {title} ===")
    cursor = conn.execute(sql, params)
    headers = [desc[0] for desc in cursor.description]
    rows = cursor.fetchall()
    print_table(headers, rows)


def check_database() -> None:
    """Execute all 6 required sanity checks on data/airline.db."""
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}. Run create_db.py and seed_db.py first.", file=sys.stderr)
        sys.exit(1)

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")

        # Check 1: List all user tables and row counts.
        print("\n=== 1. Tables and Row Counts ===")
        tables = [
            row[0]
            for row in conn.execute(
                """
                SELECT name
                FROM sqlite_master
                WHERE type = 'table' AND name NOT LIKE 'sqlite_%'
                ORDER BY name
                """
            ).fetchall()
        ]
        count_rows = [
            (table, conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])
            for table in tables
        ]
        print_table(["table_name", "row_count"], count_rows)

        # Check 2: Flights from DEL to BOM with departure time and status.
        run_check(
            conn,
            "2. Flights from DEL to BOM",
            """
            SELECT flight_id, flight_no, origin_airport, dest_airport, departure_time, status
            FROM flights
            WHERE origin_airport = ? AND dest_airport = ?
            ORDER BY departure_time
            """,
            ("DEL", "BOM"),
        )

        # Check 3: Captain and first officer for flight AI-204.
        run_check(
            conn,
            "3. Captain and First Officer for Flight AI-204",
            """
            SELECT f.flight_no, f.departure_time, ca.duty_role, e.employee_id, e.full_name
            FROM flights f
            JOIN crew_assignments ca ON ca.flight_id = f.flight_id
            JOIN employees e ON e.employee_id = ca.employee_id
            WHERE f.flight_no = ?
              AND ca.duty_role IN ('captain', 'first_officer')
            ORDER BY CASE ca.duty_role WHEN 'captain' THEN 1 ELSE 2 END
            """,
            ("AI-204",),
        )

        # Check 4: Passengers booked on flight AI-204.
        run_check(
            conn,
            "4. Passengers Booked on Flight AI-204",
            """
            SELECT f.flight_no, b.booking_id, p.passenger_id, p.full_name,
                   b.seat_no, b.travel_class, b.booking_status, b.special_request
            FROM bookings b
            JOIN passengers p ON p.passenger_id = b.passenger_id
            JOIN flights f ON f.flight_id = b.flight_id
            WHERE f.flight_no = ?
            ORDER BY b.booking_id
            """,
            ("AI-204",),
        )

        # Check 5: Passenger counts per flight (confirmed or checked_in only).
        run_check(
            conn,
            "5. Active Passenger Count per Flight (confirmed or checked_in)",
            """
            SELECT f.flight_id, f.flight_no, f.origin_airport, f.dest_airport, f.status,
                   COUNT(b.booking_id) AS passenger_count
            FROM flights f
            LEFT JOIN bookings b
              ON b.flight_id = f.flight_id
             AND b.booking_status IN ('confirmed', 'checked_in')
            GROUP BY f.flight_id, f.flight_no, f.origin_airport, f.dest_airport, f.status
            ORDER BY f.flight_id
            """,
        )

        # Check 6: Active pilots based in DEL with their aircraft ratings.
        run_check(
            conn,
            "6. Active Pilots Based in DEL",
            """
            SELECT e.employee_id, e.full_name, e.hub_airport, e.status,
                   p.rank, p.license_no, p.aircraft_rating, p.total_hours
            FROM employees e
            JOIN pilots p ON p.employee_id = e.employee_id
            WHERE e.role = 'pilot'
              AND e.status = 'active'
              AND e.hub_airport = ?
            ORDER BY e.employee_id
            """,
            ("DEL",),
        )


if __name__ == "__main__":
    check_database()
