# os lets us read GEMINI_API_KEY and model names from environment variables
import os
# Path helps build safe Windows folder paths
from pathlib import Path
# chromadb lets us open and search our saved local vector database
import chromadb
# load_dotenv loads values from our .env file into os.environ
from dotenv import load_dotenv
# genai lets us talk to the Gemini API
from google import genai
# types lets us pass config options like RETRIEVAL_QUERY to Gemini
from google.genai import types

# find the chroma_db folder inside data/
BASE_DIR = Path(__file__).resolve().parents[2]
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"

# read the api key from .env and connect to gemini
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

# open the saved chromadb folder and grab our airline_docs collection
chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = chroma_client.get_collection(name="airline_docs")

# ask the user to type a question
question = input("Ask a question: ").strip()
if question == "":
    raise RuntimeError("Please type a question.")

# convert the question into numbers using RETRIEVAL_QUERY
query_result = client.models.embed_content(
    model=embedding_model,
    contents=question,
    config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
)

# check that gemini actually returned numbers (also removes the red line in VS Code)
if not query_result.embeddings or not query_result.embeddings[0].values:
    raise RuntimeError("No embedding returned for the question")

query_vector = query_result.embeddings[0].values

# ask chroma for the 3 chunks whose numbers are closest to the question
matches = collection.query(
    query_embeddings=[query_vector],
    n_results=3,
)

# make sure chroma returned documents, metadatas, and distances before using [0]
raw_docs = matches["documents"]
raw_metadatas = matches["metadatas"]
raw_distances = matches["distances"]

if raw_docs is None or raw_metadatas is None or raw_distances is None:
    raise RuntimeError("Chroma did not return full match details.")

# chroma wraps results in an extra list, so [0] gives results for our 1 question
ids = matches["ids"][0]
docs = raw_docs[0]
metadatas = raw_metadatas[0]
distances = raw_distances[0]

print()
print("Top 3 matching chunks:")
print("-" * 40)

# print each match one by one using a normal loop
for i in range(len(ids)):
    source = metadatas[i]["source"]
    dist = round(distances[i], 4)

    print(f"#{i + 1} | id: {ids[i]} | source: {source} | distance: {dist}")
    print(docs[i])
    print("-" * 40)