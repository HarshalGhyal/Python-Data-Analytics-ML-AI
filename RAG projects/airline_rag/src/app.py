# sqlite3 lets us read quick table counts from airline.db for the sidebar stats
import sqlite3
# sys lets us add the src folder so importing RAG.ask_hybrid always works
import sys
# Path helps build safe Windows folder paths
from pathlib import Path
# chromadb lets us read how many document chunks are stored
import chromadb
# streamlit turns this Python file into a web chat app
import streamlit as st

# make sure Python can find src/RAG/ask_hybrid.py no matter where you run streamlit from
SRC_DIR = Path(__file__).resolve().parent
BASE_DIR = SRC_DIR.parent
DB_PATH = BASE_DIR / "data" / "airline.db"
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"
DOCS_DIR = BASE_DIR / "data" / "docs"

if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

# reuse our existing hybrid backend functions
from RAG.ask_hybrid import choose_route, run_rag, run_sql, write_answer

# page config must be the very first Streamlit call
st.set_page_config(
    page_title="SkyDesk AI — Airline SQL + RAG Assistant",
    page_icon=":material/flight_takeoff:",
    layout="centered",
    initial_sidebar_state="expanded",
)

# starter cards shown on the welcome screen (when chat is empty)
STARTER_CARDS = [
    {
        "route": "SQL",
        "title": "Active pilots in DEL",
        "desc": "Hub, aircraft rating & total hours",
        "question": "List all active pilots based in DEL with their aircraft rating and total hours.",
    },
    {
        "route": "RAG",
        "title": "Economy baggage policy",
        "desc": "Cabin, personal item & checked limits",
        "question": "What is the baggage allowance for economy passengers?",
    },
    {
        "route": "BOTH",
        "title": "AI-209 incident brief",
        "desc": "Captain & count from DB + cancellation note",
        "question": "Who is the captain of AI-209, how many confirmed passengers were affected, and why was it cancelled?",
    },
    {
        "route": "RAG",
        "title": "Pet travel requirements",
        "desc": "Weight limit, health certificate & cutoff",
        "question": "What is the rule for travelling with a pet?",
    },
]

# quick questions shown in the sidebar so users can jump in anytime
SIDEBAR_QUESTIONS = [
    ("Active cabin crew in BOM", "List all active cabin crew based in BOM."),
    ("AI-204 passengers & baggage", "Who is flying on AI-204 and what is the economy baggage allowance?"),
    ("Aarav Kulkarni training notes", "Summarize the training notes for Captain Aarav Kulkarni."),
    ("Infant & bassinet policy", "What is the rule for travelling with an infant and requesting a bassinet?"),
    ("DEL departures passenger load", "How many confirmed or checked-in passengers are departing from DEL, by flight?"),
    ("Trap test: Wi-Fi password", "What is the Wi-Fi password on flight AI-204?"),
]


# cache small read-only stats so they do not re-query on every rerun
@st.cache_data(ttl="5m")
def load_system_stats():
    table_count = 0
    row_count = 0
    if DB_PATH.exists():
        conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
        try:
            tables = conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            table_count = len(tables)
            for row in tables:
                tname = row[0]
                count = conn.execute(f"SELECT COUNT(*) FROM {tname}").fetchone()[0]
                row_count += count
        finally:
            conn.close()

    doc_count = 0
    if DOCS_DIR.exists():
        doc_count = len(list(DOCS_DIR.rglob("*.md")))

    chunk_count = 0
    if CHROMA_DIR.exists():
        try:
            client = chromadb.PersistentClient(path=str(CHROMA_DIR))
            col = client.get_collection(name="airline_docs")
            chunk_count = col.count()
        except Exception:
            chunk_count = 0

    return {
        "tables": table_count,
        "rows": row_count,
        "docs": doc_count,
        "chunks": chunk_count,
    }


# return a colored Streamlit badge for SQL / RAG / BOTH
def render_route_badge(route):
    if route == "SQL":
        return ":blue-badge[:material/database: SQL]"
    if route == "RAG":
        return ":green-badge[:material/description: RAG]"
    return ":violet-badge[:material/merge_type: BOTH]"


# parse pipe-separated SQL text into a list of dicts for st.dataframe
def parse_sql_table(sql_result):
    lines = []
    for raw in str(sql_result).splitlines():
        clean = raw.strip()
        if clean != "":
            lines.append(clean)

    if len(lines) < 2 or " | " not in lines[0]:
        return None

    headers = []
    for h in lines[0].split(" | "):
        headers.append(h.strip())

    records = []
    for line in lines[1:]:
        if line == "(0 rows)":
            return None
        cells = line.split(" | ")
        if len(cells) != len(headers):
            return None
        row_dict = {}
        for i in range(len(headers)):
            row_dict[headers[i]] = cells[i].strip()
        records.append(row_dict)

    return records


# callback when a starter card or sidebar quick question is clicked
def queue_prompt(question):
    st.session_state.queued_prompt = question


# callback to reset chat history cleanly
def clear_chat():
    st.session_state.messages = []
    st.session_state.queued_prompt = None


# show the route badge and expandable SQL / document trace under an assistant reply
def show_details(msg):
    route = msg.get("route")
    if route:
        st.markdown(f"**Route:** {render_route_badge(route)}")

    sql_query = msg.get("sql_query")
    sql_result = msg.get("sql_result")
    rag_sources = msg.get("rag_sources") or []
    has_sql = sql_query is not None or sql_result is not None

    if has_sql or len(rag_sources) > 0:
        with st.expander("See how I got this answer", icon=":material/fact_check:"):
            if sql_query:
                st.caption("SQL query executed (read-only)")
                st.code(sql_query, language="sql")

            if sql_result:
                st.caption("SQL result")
                table_rows = parse_sql_table(sql_result)
                if table_rows:
                    st.dataframe(table_rows, hide_index=True, width="stretch")
                else:
                    st.code(sql_result, language="text")

            if rag_sources:
                st.caption("Documents checked (lower distance = closer match)")
                source_rows = []
                for idx, entry in enumerate(rag_sources, start=1):
                    text = str(entry)
                    chunk_id = text
                    distance = "—"
                    if " (distance: " in text and text.endswith(")"):
                        parts = text.split(" (distance: ")
                        chunk_id = parts[0]
                        distance = parts[1][:-1]
                    source_rows.append({
                        "Rank": f"#{idx}",
                        "Document chunk": chunk_id,
                        "Distance": distance,
                    })
                st.dataframe(source_rows, hide_index=True, width="stretch")


# initialize session state keys once per browser tab
st.session_state.setdefault("messages", [])
st.session_state.setdefault("queued_prompt", None)

stats = load_system_stats()

# --- sidebar: brand, live knowledge stats, legend, quick prompts, clear ---
with st.sidebar:
    st.markdown("### :material/flight_takeoff: SkyDesk AI")
    st.caption("Hybrid SQLite + ChromaDB + Gemini")

    col_a, col_b = st.columns(2)
    with col_a:
        st.metric("SQL rows", stats["rows"])
    with col_b:
        st.metric("RAG chunks", stats["chunks"])

    st.caption(f"{stats['tables']} tables  •  {stats['docs']} markdown docs")

    st.markdown("**Routing modes**")
    st.markdown(
        ":blue-badge[SQL] Live flights, crew & bookings\n\n"
        ":green-badge[RAG] Policies, pilot & ops notes\n\n"
        ":violet-badge[BOTH] Combines both sources"
    )

    st.markdown("**Quick questions**")
    for label, prompt_text in SIDEBAR_QUESTIONS:
        st.button(
            label,
            key=f"sb_{label}",
            on_click=queue_prompt,
            args=(prompt_text,),
            width="stretch",
        )

    st.space("small")
    st.button(
        "Clear conversation",
        key="clear_chat_btn",
        icon=":material/delete_sweep:",
        on_click=clear_chat,
        width="stretch",
    )

# --- main header (compact, clean, sentence casing) ---
st.title("Airline SQL + RAG assistant")
st.markdown(
    ":blue-badge[:material/verified_user: Read-only SQL]  "
    ":green-badge[:material/library_books: Cited docs]  "
    ":violet-badge[:material/auto_awesome: Gemini router]"
)
st.caption("Ask about flights, crew, bookings, baggage policies, pilot training, or incident timelines.")

# --- fixed message container so chat history renders above the pinned input ---
chat_area = st.container()

with chat_area:
    # welcome screen shown only before the first message
    if len(st.session_state.messages) == 0 and not st.session_state.queued_prompt:
        st.space("small")
        with st.container(border=True):
            st.markdown("#### Try a starter question")
            st.caption("Pick one below, choose from the sidebar, or type your own question at the bottom.")

            row1 = st.columns(2)
            row2 = st.columns(2)
            grid_slots = [row1[0], row1[1], row2[0], row2[1]]

            for i, card in enumerate(STARTER_CARDS):
                with grid_slots[i]:
                    with st.container(border=True):
                        st.markdown(render_route_badge(card["route"]))
                        st.markdown(f"**{card['title']}**")
                        st.caption(card["desc"])
                        st.button(
                            "Ask this",
                            key=f"starter_{i}",
                            icon=":material/arrow_forward:",
                            on_click=queue_prompt,
                            args=(card["question"],),
                            width="stretch",
                        )

    # draw all previous messages
    for msg in st.session_state.messages:
        avatar = ":material/person:" if msg["role"] == "user" else ":material/flight:"
        with st.chat_message(msg["role"], avatar=avatar):
            if msg.get("error"):
                st.error(msg["content"], icon=":material/error:")
            else:
                st.write(msg["content"])
                if msg["role"] == "assistant":
                    show_details(msg)

# --- chat input MUST live at the root level so it stays pinned & never moves ---
typed_prompt = st.chat_input(
    "Ask about flights, crew, passengers, or policies...",
    key="airline_chat_input",
)

# pick up either a typed question or a clicked starter/sidebar question
active_prompt = None
if typed_prompt:
    active_prompt = typed_prompt.strip()
elif st.session_state.queued_prompt:
    active_prompt = st.session_state.queued_prompt
    st.session_state.queued_prompt = None

# process the new question inside chat_area so bubbles appear ABOVE the input bar
if active_prompt:
    st.session_state.messages.append({
        "role": "user",
        "content": active_prompt,
    })

    with chat_area:
        with st.chat_message("user", avatar=":material/person:"):
            st.write(active_prompt)

        with st.chat_message("assistant", avatar=":material/flight:"):
            assistant_msg = None
            try:
                with st.status("Working on your answer...", expanded=True) as status:
                    st.write("1. Choosing best route (`SQL`, `RAG`, or `BOTH`)...")
                    route = choose_route(active_prompt)
                    st.write(f"2. Route selected: **{route}**")

                    sql_query = None
                    sql_result = None
                    rag_context = None
                    rag_sources = []

                    if route == "SQL" or route == "BOTH":
                        st.write("3. Running safe read-only SQL query on `airline.db`...")
                        sql_query, sql_result = run_sql(active_prompt)

                    if route == "RAG" or route == "BOTH":
                        st.write("4. Searching Markdown chunks in ChromaDB...")
                        rag_context, rag_sources = run_rag(active_prompt)

                    st.write("5. Writing grounded answer with Gemini...")
                    answer = write_answer(active_prompt, sql_query, sql_result, rag_context)
                    status.update(label=f"Answered via {route}", state="complete", expanded=False)

                st.write(answer)
                assistant_msg = {
                    "role": "assistant",
                    "content": answer,
                    "route": route,
                    "sql_query": sql_query,
                    "sql_result": sql_result,
                    "rag_sources": rag_sources,
                }
                show_details(assistant_msg)
            except Exception as err:
                err_text = f"Sorry, something went wrong while answering: {err}"
                st.error(err_text, icon=":material/error:")
                assistant_msg = {
                    "role": "assistant",
                    "content": err_text,
                    "error": True,
                }

    st.session_state.messages.append(assistant_msg)
    st.rerun()
