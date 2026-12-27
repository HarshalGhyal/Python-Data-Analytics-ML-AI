# os lets us read secret values like GEMINI_API_KEY from environment variables.
import os
# re lets us split Markdown text at blank lines (same idea as before).
import re
# Path makes working with Windows folders and file paths easy and safe.
from pathlib import Path
# chromadb is the local vector database that stores our chunks and embeddings.
import chromadb
# load_dotenv reads the values inside our .env file into os.environ.
from dotenv import load_dotenv
# genai is Google's official library to talk to the Gemini API.
from google import genai
# types holds small helper config objects (like telling Gemini this is a document).
from google.genai import types

# paths for our markdown docs and where chroma will save data
BASE_DIR = Path(__file__).resolve().parents[2]
DOCS_DIR = BASE_DIR / "data" / "docs"
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"
MAX_CHARS = 800

# load api key from .env and set up gemini client
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")


# split one markdown file into smaller chunks by blank lines
def chunk_text(text, max_chars=MAX_CHARS):
    raw_blocks = re.split(r"\n\s*\n", text)
    blocks = []
    for b in raw_blocks:
        clean = b.strip()
        if clean != "":
            blocks.append(clean)

    chunks = []
    current = ""
    for block in blocks:
        if current and len(current) + len(block) + 2 > max_chars:
            chunks.append(current.strip())
            current = ""
        current += block + "\n\n"

    if current.strip():
        chunks.append(current.strip())

    return chunks


# read all .md files and turn them into chunk dictionaries
records = []
for path in sorted(DOCS_DIR.rglob("*.md")):
    rel = path.relative_to(DOCS_DIR)

    # use the first folder name as doc_type (policies, crew_notes, ops_notes)
    if len(rel.parts) > 1:
        doc_type = rel.parts[0]
    else:
        doc_type = "misc"

    text = path.read_text(encoding="utf-8")
    chunks = chunk_text(text)

    for index, chunk in enumerate(chunks):
        records.append({
            "id": f"{rel.as_posix()}::{index}",
            "text": chunk,
            "source": rel.as_posix(),
            "doc_type": doc_type,
            "chunk_index": index,
        })

if not records:
    raise RuntimeError(f"No markdown files found in {DOCS_DIR}")

print("found", len(records), "chunks to embed")

# make sure the chroma folder exists and open/create the collection
CHROMA_DIR.mkdir(parents=True, exist_ok=True)
chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = chroma_client.get_or_create_collection(name="airline_docs")

# four matching lists that chromadb needs
ids = []
documents = []
embeddings = []
metadatas = []

# embed each chunk one by one with gemini
total = len(records)
for i, rec in enumerate(records, start=1):
    # ask gemini to convert this chunk into a list of numbers
    result = client.models.embed_content(
        model=embedding_model,
        contents=rec["text"],
        config=types.EmbedContentConfig(task_type="RETRIEVAL_DOCUMENT"),
    )
  # make sure gemini actually sent back numbers before reading [0]
    if not result.embeddings or not result.embeddings[0].values:
        raise RuntimeError(f"No embedding returned for {rec['id']}")
    # pull the actual list of numbers (the vector) out of the response
    vector = result.embeddings[0].values

    ids.append(rec["id"])
    documents.append(rec["text"])
    embeddings.append(vector)
    metadatas.append({
        "source": rec["source"],
        "doc_type": rec["doc_type"],
        "chunk_index": rec["chunk_index"],
    })

    print(f"embedded {i}/{total}: {rec['id']}")

# upsert updates existing ids and adds new ones so reruns are safe
collection.upsert(
    ids=ids,
    documents=documents,
    embeddings=embeddings,
    metadatas=metadatas,
)

print("done! total saved in chroma:", collection.count())