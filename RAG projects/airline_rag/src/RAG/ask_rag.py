# os lets us read GEMINI_API_KEY and model names from environment variables
import os
# Path helps build safe Windows folder paths
from pathlib import Path
# chromadb lets us open and search our saved local vector database
import chromadb
# load_dotenv loads values from our .env file into os.environ
from dotenv import load_dotenv
# genai lets us call Gemini for both embeddings and chat answers
from google import genai
# types lets us pass config options like RETRIEVAL_QUERY to Gemini
from google.genai import types

# find the chroma_db folder inside data/
BASE_DIR = Path(__file__).resolve().parents[2]
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"

# read api key and model names from .env
load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")

# open the saved chromadb folder and grab our airline_docs collection
chroma_client = chromadb.PersistentClient(path=str(CHROMA_DIR))
collection = chroma_client.get_collection(name="airline_docs")

# ask the user for a question
question = input("Ask the airline assistant: ").strip()
if question == "":
    raise RuntimeError("Please type a question.")

# step 1: turn the question into numbers using RETRIEVAL_QUERY
query_result = client.models.embed_content(
    model=embedding_model,
    contents=question,
    config=types.EmbedContentConfig(task_type="RETRIEVAL_QUERY"),
)

# check that gemini returned numbers (also avoids the red line in VS Code)
if not query_result.embeddings or not query_result.embeddings[0].values:
    raise RuntimeError("No embedding returned for the question")

query_vector = query_result.embeddings[0].values

# step 2: find the 4 closest chunks in chromadb
matches = collection.query(
    query_embeddings=[query_vector],
    n_results=4,
)

# check optional fields before indexing [0] (keeps VS Code happy too)
raw_docs = matches["documents"]
raw_metadatas = matches["metadatas"]
raw_distances = matches["distances"]

if raw_docs is None or raw_metadatas is None or raw_distances is None:
    raise RuntimeError("Chroma did not return full match details.")

ids = matches["ids"][0]
docs = raw_docs[0]
metadatas = raw_metadatas[0]
distances = raw_distances[0]

# step 3: join the retrieved chunks into one text block with source labels
context_parts = []
for i in range(len(ids)):
    source = metadatas[i]["source"]
    chunk_text = docs[i]
    part = f"[Source: {source}]\n{chunk_text}"
    context_parts.append(part)

context = "\n\n---\n\n".join(context_parts)

# step 4: build a strict prompt so gemini only answers from the context
prompt = f"""You are an airline assistant.
Answer the question using ONLY the context below.
Pay careful attention to the [Source: ...] label above each chunk so you do not mix up different people, flights, or policies.
If the answer is not in the context, reply: "I don't have that information in the provided documents."
At the end of your answer, list the source file(s) you used.

Context:
{context}

Question: {question}
Answer:"""

# step 5: send the prompt to gemini and print the grounded answer
response = client.models.generate_content(
    model=chat_model,
    contents=prompt,
)

print()
print("Answer:")
print("-" * 40)
if response.text:
    print(response.text.strip())
else:
    print("Gemini returned an empty response.")

print()
print("Sources checked:")
for i in range(len(ids)):
    source = metadatas[i]["source"]
    dist = round(distances[i], 4)
    print(f"  #{i + 1} {ids[i]} (distance: {dist})")