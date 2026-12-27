# TASK: Confirm the Gemini API key works and list the models it can use.
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()  # reads GEMINI_API_KEY from .env

api_key = os.getenv("GEMINI_API_KEY")
if not api_key:
    raise SystemExit("GEMINI_API_KEY is missing. Add it to .env")

client = genai.Client(api_key=api_key)

for model in client.models.list():
    print(model.name)