"""Lista los modelos de Gemini que tu clave puede usar para generar texto.

Uso:  python -m src.modelos
"""
import os

from dotenv import load_dotenv
from google import genai

load_dotenv()
cliente = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

print("Modelos disponibles para generar texto:\n")
for m in cliente.models.list():
    if "generateContent" in (m.supported_actions or []):
        nombre = m.name.replace("models/", "")
        print(f"  {nombre:40} {m.display_name or ''}")