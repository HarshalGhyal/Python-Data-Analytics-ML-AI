
import os
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise RuntimeError("Missing GEMINI_API_KEY in environment or .env")

client = genai.Client(api_key=api_key)
chat_model = os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
embedding_model = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")

response = client.models.generate_content(
    model=chat_model,
    contents="Answer in one short sentence: what is 12 * 7?",
)
print("chat:", response.text or "<empty response>")

result = client.models.embed_content(
    model=embedding_model,
    contents="Economy passengers may carry one cabin bag up to 7 kg.",
)
values = result.embeddings[0].values if result.embeddings else None
print("embedding length:", len(values) if values is not None else "unavailable")