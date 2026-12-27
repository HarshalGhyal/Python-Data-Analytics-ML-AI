# Airline RAG Prototype — Phase 2 (Database Only)

Local SQLite airline database with fake seed data (no real people or real PII) for learning SQL and preparing structured records that will later be turned into RAG documents.

> This phase includes **only the database layer**. No embeddings, vector DB, LLM prompts, or Streamlit UI are included yet.

## Project Structure

```text
airline_rag/
  data/
    airline.db         # Generated SQLite database
  src/
    db/
      schema.sql       # Table definitions with foreign keys enabled
      create_db.py     # Creates data/airline.db and applies schema.sql
      seed_db.py       # Inserts fake seed data (idempotent)
      check_db.py      # Runs 6 sanity-check SQL queries and prints results
  README.md
```

## Database Schema

All dates/times use ISO text format (e.g. `2026-12-24 09:30`), and foreign keys are enforced via `PRAGMA foreign_keys = ON;`.

- `airports` — airport codes (`DEL`, `BOM`, `BLR`, `MAA`, `CCU`), cities, and names
- `employees` — pilots, cabin crew, ground staff, and admin (`E001`–`E020`)
- `pilots` — license number, rank, aircraft ratings, and flight hours for pilot employees
- `aircraft` — fleet models, seat counts, and maintenance status (`AC01`–`AC05`)
- `flights` — specific dated flights (`F1001`–`F1012`, `AI-201`–`AI-212`)
- `crew_assignments` — captain, first officer, and cabin crew assigned to each flight (`A001`–`A048`)
- `passengers` — fake passenger directory (`P001`–`P030`)
- `bookings` — flight bookings with seat, class, status, and optional special request (`B001`–`B040`)

## Requirements

- Python 3 (uses only the built-in `sqlite3` and `pathlib` modules)

## How to Run

From inside the `airline_rag/` directory, run the 3 scripts in order:

```bash
python src/db/create_db.py
python src/db/seed_db.py
python src/db/check_db.py
```

### Re-running `seed_db.py`

`seed_db.py` is **idempotent**: it uses `INSERT OR IGNORE`, so running it multiple times will not duplicate rows or fail. If you want to start fresh from scratch, delete `data/airline.db` and re-run the 3 scripts above.

## Sanity Checks Included in `check_db.py`

1. List all tables and row counts.
2. Show flights from `DEL` to `BOM` with departure time and status.
3. Show the captain and first officer for flight `AI-204`.
4. List passengers booked on flight `AI-204`.
5. Count passengers per flight (`confirmed` or `checked_in`).
6. List active pilots based in `DEL` with their aircraft rating.
