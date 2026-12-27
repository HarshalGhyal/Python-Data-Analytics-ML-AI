# os lets us read GEMINI_API_KEY and model names from environment variables
import os
# re helps us safely check for blocked SQL words
import re
# sqlite3 is Python's built-in library for querying airline.db
import sqlite3
# Path helps build safe Windows folder and file paths
from pathlib import Path
# chromadb lets us open and search our saved local vector database
import chromadb
# load_dotenv loads values from our .env file into os.environ
from dotenv import load_dotenv
# genai lets us call Gemini for routing, SQL, embeddings, and final answers
from google import genai
# types lets us pass config options like RETRIEVAL_QUERY to Gemini
from google.genai import types

# paths to our database, schema file, and chroma folder
BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "data" / "airline.db"
SCHEMA_PATH = BASE_DIR / "src" / "db" / "schema.sql"
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"

# read api key and model names from .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

# load schema once at startup
if not SCHEMA_PATH.exists():
    raise RuntimeError(f"Schema file not found: {SCHEMA_PATH}")
schema_text = SCHEMA_PATH.read_text(encoding="utf-8")

# open chromadb once at startup
chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = chroma_client.get_collection(name="airline_docs")


# step 1: decide whether the question needs SQL, RAG, or BOTH
def choose_route(question):
    router_prompt = f"""Classify the user's question into EXACTLY ONE word: SQL, RAG, or BOTH.

Rules:
- SQL: live/structured facts stored in database tables (flights, routes, times, aircraft, employees, crew assignments, pilots' hub/hours/rating, passengers, bookings, seats, counts, statuses).
- RAG: policies, rules, or written notes stored in documents (baggage allowance, pet travel, check-in/cancellation/refunds, infant travel, pilot training/medical records, incident/cancellation reasons and timelines).
- BOTH: questions that need database facts AND document policies/notes together.

Question: {question}
Label:"""

    response = client.models.generate_content(
        model=chat_model,
        contents=router_prompt,
    )

    if not response.text:
        return "BOTH"

    label = response.text.strip().upper()
    if label in ("SQL", "RAG", "BOTH"):
        return label

    # safe fallback if gemini adds extra text
    if "BOTH" in label:
        return "BOTH"
    if "SQL" in label:
        return "SQL"
    if "RAG" in label:
        return "RAG"
    return "BOTH"


# step 2: safe read-only SQL pipeline (returns sql text and table result)
def run_sql(question):
    sql_prompt = f"""You are a SQLite expert.
Write ONE read-only SQLite SELECT query to answer ONLY the database part of the user's question.
Ignore any policy, rule, training-note, or cancellation-reason parts (those are handled separately by document search).
For example, for "Who is flying on AI-204 and what is the economy baggage allowance?", write SQL ONLY for "Who is flying on AI-204".
Use ONLY the tables and columns shown in the schema below.
Return ONLY the SQL query (no explanation, no markdown code fences).
Reply CANNOT_ANSWER ONLY if NO part of the question asks about data in the schema.

Business rules:
- When asked who is flying/booked on a flight, include only booking_status IN ('confirmed', 'checked_in') unless the user asks about cancelled bookings.
- When baggage allowance or class is mentioned, also select travel_class.
- When counting passengers per flight, use LEFT JOIN so 0-passenger flights still appear.

Schema:
{schema_text}

Question: {question}
SQL:"""

    sql_response = client.models.generate_content(
        model=chat_model,
        contents=sql_prompt,
    )

    if not sql_response.text:
        return None, "Gemini returned an empty SQL response."

    sql_query = sql_response.text.strip()
    if sql_query.startswith("```"):
        lines = sql_query.splitlines()
        if len(lines) >= 3 and lines[-1].strip() == "```":
            sql_query = "\n".join(lines[1:-1]).strip()

    if sql_query == "CANNOT_ANSWER":
        return None, "No SQL data applies to this question."

    # safety checks before executing AI-generated SQL
    cleaned = sql_query.strip()
    if cleaned.endswith(";"):
        cleaned = cleaned[:-1].strip()

    if ";" in cleaned:
        return None, f"Blocked unsafe SQL (multiple statements): {sql_query}"

    lower_sql = cleaned.lower()
    if not (lower_sql.startswith("select") or lower_sql.startswith("with")):
        return None, f"Blocked non-SELECT SQL: {sql_query}"

    blocked_words = [
        "insert", "update", "delete", "drop", "alter",
        "create", "replace", "attach", "pragma", "vacuum",
    ]
    for word in blocked_words:
        if re.search(rf"\b{word}\b", lower_sql):
            return None, f"Blocked unsafe keyword '{word}' in SQL."

    # run query in read-only mode
    db_uri = f"file:{DB_PATH.as_posix()}?mode=ro"
    conn = sqlite3.connect(db_uri, uri=True)
    try:
        cursor = conn.execute(cleaned)
        if cursor.description is None:
            return cleaned, "Query returned no columns."

        columns = []
        for desc in cursor.description:
            columns.append(desc[0])

        rows = cursor.fetchall()
    except sqlite3.Error as err:
        return cleaned, f"SQL error: {err}"
    finally:
        conn.close()

    # format rows as plain readable text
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

    if len(rows) == 0:
        result_lines.append("(0 rows)")

    return cleaned, "\n".join(result_lines)


# step 3: RAG retrieval pipeline (returns labeled context and source list)
def run_rag(question):
    query_result = client.models.embed_content(
        model=embedding_model,
        contents=question,
        config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
    )

    if not query_result.embeddings or not query_result.embeddings[0].values:
        raise RuntimeError("No embedding returned for the question")

    query_vector = query_result.embeddings[0].values

    matches = collection.query(
        query_embeddings=[query_vector],
        n_results=4,
    )

    raw_docs = matches["documents"]
    raw_metadatas = matches["metadatas"]
    raw_distances = matches["distances"]

    if raw_docs is None or raw_metadatas is None or raw_distances is None:
        raise RuntimeError("Chroma did not return full match details.")

    ids = matches["ids"][0]
    docs = raw_docs[0]
    metadatas = raw_metadatas[0]
    distances = raw_distances[0]

    context_parts = []
    sources_info = []
    for i in range(len(ids)):
        source = metadatas[i]["source"]
        dist = round(distances[i], 4)
        context_parts.append(f"[Source: {source}]\n{docs[i]}")
        sources_info.append(f"{ids[i]} (distance: {dist})")

    context = "\n\n---\n\n".join(context_parts)
    return context, sources_info


# step 4: combine whatever evidence we fetched into one grounded answer
def write_answer(question, sql_query, sql_result, rag_context):
    evidence_parts = []

    if sql_result is not None:
        if sql_query is not None:
            evidence_parts.append(f"SQL Query Used:\n{sql_query}\n\nSQL Result:\n{sql_result}")
        else:
            evidence_parts.append(f"SQL Note:\n{sql_result}")

    if rag_context is not None:
        evidence_parts.append(f"Document Context:\n{rag_context}")

    evidence = "\n\n====================\n\n".join(evidence_parts)

    answer_prompt = f"""You are a helpful airline assistant.
Answer the user's question using ONLY the evidence below.
Pay careful attention to [Source: ...] labels so you never mix up different pilots, flights, or policies.
If the answer is completely missing from the evidence, reply: "I don't have that information in the database or documents."
If only part of the question is covered by the evidence, answer the part you DO have and clearly note what is missing.
Keep the answer clear and concise. If you used document context, cite the source file name(s).

Evidence:
{evidence}

Question: {question}
Answer:"""

    response = client.models.generate_content(
        model=chat_model,
        contents=answer_prompt,
    )

    if response.text:
        return response.text.strip()
    return "Gemini returned an empty answer."


# only run the terminal chat loop when this file is executed directly
# (this lets Streamlit import the functions above without freezing on input())
if __name__ == "__main__":
    print("Airline Hybrid Assistant (SQL + RAG). Type 'exit' to quit.")
    print("-" * 55)

    while True:
        question = input("\nYou: ").strip()
        if question == "":
            continue
        if question.lower() in ("exit", "quit"):
            print("Bye!")
            break

        route = choose_route(question)
        print(f"[route chosen: {route}]")

        sql_query = None
        sql_result = None
        rag_context = None
        rag_sources = []

        if route == "SQL" or route == "BOTH":
            sql_query, sql_result = run_sql(question)
            if sql_query:
                print(f"[sql]: {sql_query}")
            else:
                print(f"[sql skipped]: {sql_result}")

        if route == "RAG" or route == "BOTH":
            rag_context, rag_sources = run_rag(question)

        answer = write_answer(question, sql_query, sql_result, rag_context)

        print("\nAssistant:")
        print(answer)

        if rag_sources:
            print("\nDocs checked:")
            for s in rag_sources:
                print("  -", s)