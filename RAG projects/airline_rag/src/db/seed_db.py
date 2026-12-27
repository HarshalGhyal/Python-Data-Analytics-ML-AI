"""Populate data/airline.db with realistic fake seed data (no real PII).

This script is idempotent: re-running it uses INSERT OR IGNORE so existing rows
are preserved without errors or duplicates.
"""

from pathlib import Path
import sqlite3
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DB_PATH = PROJECT_ROOT / "data" / "airline.db"

# 1. Airports (5 major Indian airports, including DEL and BOM)
AIRPORTS = [
    ("DEL", "New Delhi", "Indira Gandhi International Airport"),
    ("BOM", "Mumbai", "Chhatrapati Shivaji Maharaj International Airport"),
    ("BLR", "Bengaluru", "Kempegowda International Airport"),
    ("MAA", "Chennai", "Chennai International Airport"),
    ("CCU", "Kolkata", "Netaji Subhas Chandra Bose International Airport"),
]

# 2. Employees (20 total: 6 pilots, 6 cabin crew, 4 ground staff, 4 admin)
EMPLOYEES = [
    # Pilots (E001-E006)
    ("E001", "Aarav Kulkarni", "pilot", "DEL", "aarav.kulkarni@airline.example", "+91-90001-10001", "2017-03-15", "active"),
    ("E002", "Vikramaditya Menon", "pilot", "DEL", "vikram.menon@airline.example", "+91-90001-10002", "2015-08-01", "active"),
    ("E003", "Roshni Deshmukh", "pilot", "BOM", "roshni.deshmukh@airline.example", "+91-90001-10003", "2018-01-22", "active"),
    ("E004", "Kabir Malhotra", "pilot", "DEL", "kabir.malhotra@airline.example", "+91-90001-10004", "2021-06-10", "active"),
    ("E005", "Neha Subramanian", "pilot", "BOM", "neha.subramanian@airline.example", "+91-90001-10005", "2022-02-14", "active"),
    ("E006", "Siddharth Chatterjee", "pilot", "BLR", "siddharth.c@airline.example", "+91-90001-10006", "2022-11-07", "on_leave"),
    # Cabin crew (E007-E012)
    ("E007", "Ananya Verma", "cabin_crew", "DEL", "ananya.verma@airline.example", "+91-90001-10007", "2020-04-03", "active"),
    ("E008", "Rohan Bhatia", "cabin_crew", "DEL", "rohan.bhatia@airline.example", "+91-90001-10008", "2021-09-18", "active"),
    ("E009", "Meera Nair", "cabin_crew", "BOM", "meera.nair@airline.example", "+91-90001-10009", "2019-12-02", "active"),
    ("E010", "Tanvi Joshi", "cabin_crew", "BOM", "tanvi.joshi@airline.example", "+91-90001-10010", "2023-01-09", "active"),
    ("E011", "Devansh Rao", "cabin_crew", "BLR", "devansh.rao@airline.example", "+91-90001-10011", "2021-03-25", "active"),
    ("E012", "Ishita Banerjee", "cabin_crew", "CCU", "ishita.banerjee@airline.example", "+91-90001-10012", "2022-07-12", "on_leave"),
    # Ground staff (E013-E016)
    ("E013", "Pranav Tiwari", "ground_staff", "DEL", "pranav.tiwari@airline.example", "+91-90001-10013", "2019-05-20", "active"),
    ("E014", "Kavya Shetty", "ground_staff", "BOM", "kavya.shetty@airline.example", "+91-90001-10014", "2020-10-11", "active"),
    ("E015", "Arjun Krishnan", "ground_staff", "BLR", "arjun.krishnan@airline.example", "+91-90001-10015", "2022-04-04", "active"),
    ("E016", "Deepak Sundaram", "ground_staff", "MAA", "deepak.sundaram@airline.example", "+91-90001-10016", "2018-09-30", "active"),
    # Admin (E017-E020)
    ("E017", "Shruti Kapoor", "admin", "DEL", "shruti.kapoor@airline.example", "+91-90001-10017", "2016-02-19", "active"),
    ("E018", "Manish Gokhale", "admin", "BOM", "manish.gokhale@airline.example", "+91-90001-10018", "2017-11-14", "active"),
    ("E019", "Ritika Sen", "admin", "CCU", "ritika.sen@airline.example", "+91-90001-10019", "2020-08-24", "active"),
    ("E020", "Harshvardhan Gill", "admin", "DEL", "harsh.gill@airline.example", "+91-90001-10020", "2023-05-15", "active"),
]

# 3. Pilots (one row per employee whose role is 'pilot')
PILOTS = [
    ("E001", "IN-ATPL-44102", "Captain", "A320;A321", 8420),
    ("E002", "IN-ATPL-39815", "Captain", "B737;A320", 9150),
    ("E003", "IN-ATPL-51204", "Captain", "A320;A321", 7680),
    ("E004", "IN-CPL-78219", "First Officer", "A320;A321", 3240),
    ("E005", "IN-CPL-81450", "First Officer", "B737", 2890),
    ("E006", "IN-CPL-84902", "First Officer", "A320", 2150),
]

# 4. Aircraft (5 planes across A320neo, A321neo, B737 variants)
AIRCRAFT = [
    ("AC01", "A320neo", 180, "active"),
    ("AC02", "A321neo", 222, "active"),
    ("AC03", "B737-800", 174, "active"),
    ("AC04", "A320neo", 180, "active"),
    ("AC05", "B737 MAX 8", 178, "maintenance"),
]

# 5. Flights (12 flights across 2026-12-23 to 2026-12-26 with mixed statuses)
FLIGHTS = [
    ("F1001", "AI-201", "DEL", "BLR", "2026-12-23 06:15", "2026-12-23 09:00", "AC01", "arrived"),
    ("F1002", "AI-202", "BLR", "DEL", "2026-12-23 10:15", "2026-12-23 13:00", "AC01", "arrived"),
    ("F1003", "AI-203", "BOM", "MAA", "2026-12-23 14:00", "2026-12-23 16:00", "AC03", "departed"),
    ("F1004", "AI-204", "DEL", "BOM", "2026-12-24 09:30", "2026-12-24 11:45", "AC02", "scheduled"),
    ("F1005", "AI-205", "BOM", "DEL", "2026-12-24 13:00", "2026-12-24 15:15", "AC02", "scheduled"),
    ("F1006", "AI-206", "DEL", "BOM", "2026-12-24 18:15", "2026-12-24 20:30", "AC04", "scheduled"),
    ("F1007", "AI-207", "CCU", "DEL", "2026-12-24 07:45", "2026-12-24 10:10", "AC01", "departed"),
    ("F1008", "AI-208", "MAA", "BLR", "2026-12-25 08:20", "2026-12-25 09:25", "AC03", "scheduled"),
    ("F1009", "AI-209", "DEL", "CCU", "2026-12-25 11:00", "2026-12-25 13:15", "AC04", "cancelled"),
    ("F1010", "AI-210", "BOM", "BLR", "2026-12-25 15:30", "2026-12-25 17:10", "AC05", "cancelled"),
    ("F1011", "AI-211", "DEL", "BOM", "2026-12-26 07:00", "2026-12-26 09:15", "AC01", "scheduled"),
    ("F1012", "AI-212", "BLR", "CCU", "2026-12-26 16:45", "2026-12-26 19:20", "AC02", "scheduled"),
]

# 6. Crew assignments (every flight gets 1 captain, 1 first officer, 2 cabin crew)
# Pilot aircraft ratings are matched to each flight's assigned aircraft model.
CREW_PLAN = [
    ("F1001", "E001", "E004", "E007", "E011"),
    ("F1002", "E001", "E004", "E007", "E011"),
    ("F1003", "E002", "E005", "E009", "E010"),
    ("F1004", "E001", "E004", "E007", "E008"),
    ("F1005", "E003", "E004", "E009", "E010"),
    ("F1006", "E002", "E004", "E008", "E009"),
    ("F1007", "E003", "E004", "E007", "E010"),
    ("F1008", "E002", "E005", "E010", "E011"),
    ("F1009", "E001", "E004", "E007", "E008"),
    ("F1010", "E002", "E005", "E009", "E011"),
    ("F1011", "E001", "E004", "E008", "E010"),
    ("F1012", "E003", "E004", "E009", "E011"),
]

CREW_ASSIGNMENTS = []
_assignment_idx = 1
for flight_id, captain_id, fo_id, cc1_id, cc2_id in CREW_PLAN:
    for emp_id, duty_role in (
        (captain_id, "captain"),
        (fo_id, "first_officer"),
        (cc1_id, "cabin_crew"),
        (cc2_id, "cabin_crew"),
    ):
        CREW_ASSIGNMENTS.append((f"A{_assignment_idx:03d}", flight_id, emp_id, duty_role))
        _assignment_idx += 1

# 7. Passengers (30 fake passengers, synthetic contact info)
PASSENGERS = [
    ("P001", "Raghav Sharma", "1988-04-12", "raghav.sharma@passenger.example", "+91-90002-20001"),
    ("P002", "Priya Iyer", "1992-09-25", "priya.iyer@passenger.example", "+91-90002-20002"),
    ("P003", "Karan Patel", "1985-11-03", "karan.patel@passenger.example", "+91-90002-20003"),
    ("P004", "Sneha Reddy", "1994-02-17", "sneha.reddy@passenger.example", "+91-90002-20004"),
    ("P005", "Aditya Jain", "1979-07-30", "aditya.jain@passenger.example", "+91-90002-20005"),
    ("P006", "Nandini Bose", "1990-12-08", "nandini.bose@passenger.example", "+91-90002-20006"),
    ("P007", "Varun Mehta", "1983-06-21", "varun.mehta@passenger.example", "+91-90002-20007"),
    ("P008", "Pooja Agarwal", "1996-01-14", "pooja.agarwal@passenger.example", "+91-90002-20008"),
    ("P009", "Nikhil Chopra", "1987-03-09", "nikhil.chopra@passenger.example", "+91-90002-20009"),
    ("P010", "Divya Pillai", "1991-10-27", "divya.pillai@passenger.example", "+91-90002-20010"),
    ("P011", "Suresh Nambiar", "1974-05-16", "suresh.nambiar@passenger.example", "+91-90002-20011"),
    ("P012", "Aisha Siddiqui", "1995-08-04", "aisha.siddiqui@passenger.example", "+91-90002-20012"),
    ("P013", "Gaurav Mishra", "1989-11-29", "gaurav.mishra@passenger.example", "+91-90002-20013"),
    ("P014", "Swati Kulkarni", "1993-04-02", "swati.kulkarni@passenger.example", "+91-90002-20014"),
    ("P015", "Tarun Grover", "1981-02-23", "tarun.grover@passenger.example", "+91-90002-20015"),
    ("P016", "Bhavna Shah", "1986-07-11", "bhavna.shah@passenger.example", "+91-90002-20016"),
    ("P017", "Omkar Sawant", "1997-12-19", "omkar.sawant@passenger.example", "+91-90002-20017"),
    ("P018", "Riya Das", "1998-03-28", "riya.das@passenger.example", "+91-90002-20018"),
    ("P019", "Abhishek Varma", "1984-09-05", "abhishek.varma@passenger.example", "+91-90002-20019"),
    ("P020", "Lakshmi Venkat", "1977-01-31", "lakshmi.venkat@passenger.example", "+91-90002-20020"),
    ("P021", "Sameer Khan", "1990-06-15", "sameer.khan@passenger.example", "+91-90002-20021"),
    ("P022", "Pallavi Ghosh", "1992-08-22", "pallavi.ghosh@passenger.example", "+91-90002-20022"),
    ("P023", "Vivek Rawat", "1988-10-10", "vivek.rawat@passenger.example", "+91-90002-20023"),
    ("P024", "Simran Kaur", "1995-05-07", "simran.kaur@passenger.example", "+91-90002-20024"),
    ("P025", "Deepika Pandey", "1991-02-13", "deepika.pandey@passenger.example", "+91-90002-20025"),
    ("P026", "Yashwant Hegde", "1972-11-18", "yashwant.hegde@passenger.example", "+91-90002-20026"),
    ("P027", "Kritika Arora", "1994-07-01", "kritika.arora@passenger.example", "+91-90002-20027"),
    ("P028", "Mohit Bansal", "1986-04-26", "mohit.bansal@passenger.example", "+91-90002-20028"),
    ("P029", "Shreya Chatterjee", "1999-09-12", "shreya.c@passenger.example", "+91-90002-20029"),
    ("P030", "Rajeshwari Menon", "1980-12-03", "rajeshwari.menon@passenger.example", "+91-90002-20030"),
]

# 8. Bookings (40 bookings spread across all 12 flights)
# Includes confirmed, checked_in, cancelled, economy/business, and NULL/non-NULL special requests.
BOOKINGS = [
    # F1001 (AI-201, arrived)
    ("B001", "P001", "F1001", "12A", "economy", "checked_in", "Window seat"),
    ("B002", "P002", "F1001", "2A", "business", "checked_in", "Vegetarian meal"),
    ("B003", "P003", "F1001", "14C", "economy", "checked_in", None),
    # F1002 (AI-202, arrived)
    ("B004", "P004", "F1002", "11F", "economy", "checked_in", None),
    ("B005", "P005", "F1002", "1C", "business", "checked_in", "Jain meal"),
    ("B006", "P006", "F1002", "18B", "economy", "cancelled", None),
    # F1003 (AI-203, departed)
    ("B007", "P007", "F1003", "7A", "economy", "checked_in", "Extra legroom"),
    ("B008", "P008", "F1003", "8D", "economy", "checked_in", "Vegetarian meal"),
    ("B009", "P009", "F1003", "2D", "business", "checked_in", None),
    # F1004 (AI-204, DEL -> BOM, scheduled)
    ("B010", "P010", "F1004", "1A", "business", "confirmed", "Vegetarian meal"),
    ("B011", "P011", "F1004", "10C", "economy", "checked_in", "Wheelchair assistance"),
    ("B012", "P012", "F1004", "15A", "economy", "confirmed", None),
    ("B013", "P013", "F1004", "15B", "economy", "confirmed", "Aisle seat"),
    ("B014", "P014", "F1004", "3A", "business", "checked_in", "Vegan meal"),
    ("B015", "P015", "F1004", None, "economy", "cancelled", None),
    # F1005 (AI-205, scheduled)
    ("B016", "P016", "F1005", "9A", "economy", "confirmed", None),
    ("B017", "P017", "F1005", "9B", "economy", "confirmed", None),
    ("B018", "P018", "F1005", "4C", "business", "checked_in", "Gluten-free meal"),
    # F1006 (AI-206, DEL -> BOM, scheduled)
    ("B019", "P019", "F1006", "16D", "economy", "confirmed", None),
    ("B020", "P020", "F1006", "17F", "economy", "confirmed", "Wheelchair assistance"),
    ("B021", "P021", "F1006", "2B", "business", "confirmed", "Halal meal"),
    ("B022", "P022", "F1006", "12E", "economy", "cancelled", None),
    # F1007 (AI-207, departed)
    ("B023", "P023", "F1007", "6A", "economy", "checked_in", None),
    ("B024", "P024", "F1007", "6B", "economy", "checked_in", "Infant bassinet"),
    ("B025", "P025", "F1007", "1D", "business", "checked_in", None),
    # F1008 (AI-208, scheduled)
    ("B026", "P026", "F1008", "13A", "economy", "confirmed", "Low-sodium meal"),
    ("B027", "P027", "F1008", "13B", "economy", "confirmed", None),
    ("B028", "P028", "F1008", "5A", "economy", "cancelled", None),
    # F1009 (AI-209, cancelled)
    ("B029", "P029", "F1009", None, "economy", "cancelled", None),
    ("B030", "P030", "F1009", None, "business", "cancelled", "Vegetarian meal"),
    # F1010 (AI-210, cancelled)
    ("B031", "P001", "F1010", None, "economy", "cancelled", None),
    ("B032", "P003", "F1010", None, "economy", "cancelled", "Window seat"),
    # F1011 (AI-211, DEL -> BOM, scheduled)
    ("B033", "P002", "F1011", "11A", "economy", "confirmed", None),
    ("B034", "P004", "F1011", "12C", "economy", "confirmed", "Vegetarian meal"),
    ("B035", "P007", "F1011", "2A", "business", "confirmed", None),
    ("B036", "P010", "F1011", "14D", "economy", "confirmed", "Extra legroom"),
    # F1012 (AI-212, scheduled)
    ("B037", "P012", "F1012", "10A", "economy", "confirmed", None),
    ("B038", "P016", "F1012", "10B", "economy", "confirmed", "Jain meal"),
    ("B039", "P019", "F1012", "3C", "business", "confirmed", None),
    ("B040", "P024", "F1012", "19F", "economy", "confirmed", "Window seat"),
]


def seed_database() -> None:
    """Insert fake airline seed data into data/airline.db."""
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}. Run create_db.py first.", file=sys.stderr)
        sys.exit(1)

    table_inserts = [
        ("airports", "INSERT OR IGNORE INTO airports VALUES (?, ?, ?)", AIRPORTS),
        ("employees", "INSERT OR IGNORE INTO employees VALUES (?, ?, ?, ?, ?, ?, ?, ?)", EMPLOYEES),
        ("pilots", "INSERT OR IGNORE INTO pilots VALUES (?, ?, ?, ?, ?)", PILOTS),
        ("aircraft", "INSERT OR IGNORE INTO aircraft VALUES (?, ?, ?, ?)", AIRCRAFT),
        ("flights", "INSERT OR IGNORE INTO flights VALUES (?, ?, ?, ?, ?, ?, ?, ?)", FLIGHTS),
        ("crew_assignments", "INSERT OR IGNORE INTO crew_assignments VALUES (?, ?, ?, ?)", CREW_ASSIGNMENTS),
        ("passengers", "INSERT OR IGNORE INTO passengers VALUES (?, ?, ?, ?, ?)", PASSENGERS),
        ("bookings", "INSERT OR IGNORE INTO bookings VALUES (?, ?, ?, ?, ?, ?, ?)", BOOKINGS),
    ]

    with sqlite3.connect(DB_PATH) as conn:
        conn.execute("PRAGMA foreign_keys = ON;")

        # Validate that schema has been created before inserting rows.
        existing_tables = {
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        missing_tables = [name for name, _, _ in table_inserts if name not in existing_tables]
        if missing_tables:
            print(
                f"Missing tables ({', '.join(missing_tables)}). Run create_db.py first.",
                file=sys.stderr,
            )
            sys.exit(1)

        # Insert in parent-to-child order inside a single transaction.
        print(f"Seeding database: {DB_PATH}")
        for table_name, sql, rows in table_inserts:
            before = conn.total_changes
            conn.executemany(sql, rows)
            inserted = conn.total_changes - before
            total = conn.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0]
            print(f"  {table_name:<18} inserted={inserted:<3} total={total}")

        conn.commit()


if __name__ == "__main__":
    seed_database()
