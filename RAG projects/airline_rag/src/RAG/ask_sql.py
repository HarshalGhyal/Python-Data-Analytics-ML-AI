# os lets us read GEMINI_API_KEY and model names from environment variables
import os
# re helps us safely check for blocked SQL words
import re
# sqlite3 is Python's built-in library for running SQL queries on airline.db
import sqlite3
# Path helps build safe Windows file paths
from pathlib import Path
# load_dotenv loads values from our .env file into os.environ
from dotenv import load_dotenv
# genai lets us talk to the Gemini API
from google import genai

# paths to our sqlite database and schema file
BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "airline.db"
SCHEMA_PATH = BASE_DIR / "src" / "db" / "schema.sql"

# read api key and chat model name from .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")

# read the exact table definitions so gemini knows every column name
if not SCHEMA_PATH.exists():
    raise RuntimeError(f"Schema file not found: {SCHEMA_PATH}")
schema_text = SCHEMA_PATH.read_text(encoding="utf-8")

# ask the user for a database question
question = input("Ask a database question: ").strip()
if question == "":
    raise RuntimeError("Please type a question.")

# step 1: ask gemini to turn the english question into one SELECT query
sql_prompt = f"""You are a SQLite expert.
Write ONE read-only SQLite SELECT query to answer the user's question.
Use ONLY the tables and columns shown in the schema below.
Return ONLY the SQL query (no explanation, no markdown code fences).
If the question cannot be answered from the schema, reply exactly: CANNOT_ANSWER

Schema:
{schema_text}

Question: {question}
SQL:"""

sql_response = client.models.generate_content(
    model=chat_model,
    contents=sql_prompt,
)

if not sql_response.text:
    raise RuntimeError("Gemini returned an empty SQL response.")

# clean up the reply in case gemini still wrapped it in ```sql ... ```
sql_query = sql_response.text.strip()
if sql_query.startswith("```"):
    lines = sql_query.splitlines()
    # drop the first ```sql line and the last ``` line
    if len(lines) >= 3 and lines[-1].strip() == "```":
        sql_query = "\n".join(lines[1:-1]).strip()

if sql_query == "CANNOT_ANSWER":
    print("This question cannot be answered from the SQL database.")
    raise SystemExit(0)

# step 2: safety checks before running any AI-generated SQL
cleaned = sql_query.strip()
if cleaned.endswith(";"):
    cleaned = cleaned[:-1].strip()

# block multiple queries separated by a semicolon
if ";" in cleaned:
    raise RuntimeError(f"Blocked unsafe SQL (multiple statements): {sql_query}")

lower_sql = cleaned.lower()
if not (lower_sql.startswith("select") or lower_sql.startswith("with")):
    raise RuntimeError(f"Blocked non-SELECT SQL: {sql_query}")

blocked_words = [
    "insert", "update", "delete", "drop", "alter",
    "create", "replace", "attach", "pragma", "vacuum",
]
for word in blocked_words:
    if re.search(rf"\b{word}\b", lower_sql):
        raise RuntimeError(f"Blocked unsafe keyword '{word}' in SQL: {sql_query}")

print()
print("SQL generated:")
print(cleaned)

# step 3: open sqlite in READ-ONLY mode (?mode=ro) and run the query
db_uri = f"file:{DB_PATH.as_posix()}?mode=ro"
conn = sqlite3.connect(db_uri, uri=True)
try:
    cursor = conn.execute(cleaned)
    if cursor.description is None:
        raise RuntimeError("Query did not return any columns.")

    columns = []
    for desc in cursor.description:
        columns.append(desc[0])

    rows = cursor.fetchall()
finally:
    conn.close()

# turn rows into readable text so gemini can explain them clearly
result_lines = []
result_lines.append(" | ".join(columns))
for row in rows:
    cells = []
    for value in row:
        if value is None:
            cells.append("NULL")
        else:
            cells.append(str(value))
    result_lines.append(" | ".join(cells))

result_text = "\n".join(result_lines)

print()
print(f"Rows returned: {len(rows)}")
print(result_text)

# step 4: ask gemini to turn the raw table rows into a friendly answer
answer_prompt = f"""You are a helpful airline assistant.
Answer the user's question using ONLY the SQL result below.
Keep it clear and concise. Do not invent facts that are not in the result.

Question: {question}

SQL Query Used:
{cleaned}

SQL Result ({len(rows)} rows):
{result_text}

Answer:"""

answer_response = client.models.generate_content(
    model=chat_model,
    contents=answer_prompt,
)

print()
print("Answer:")
print("-" * 40)
if answer_response.text:
    print(answer_response.text.strip())
else:
    print("Gemini returned an empty answer.")