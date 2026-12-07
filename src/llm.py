import os
import time

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()  # lee el archivo .env de la carpeta del proyecto

# Errores temporales de Gemini: merece la pena esperar y reintentar
ERRORES_TEMPORALES = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "overloaded")


def obtener_llm(modelo: str | None = None):
    """Devuelve un cliente de Gemini. Por defecto, el modelo configurado en .env."""
    if not os.getenv("GOOGLE_API_KEY"):
        raise RuntimeError("Falta GOOGLE_API_KEY en el archivo .env")
    modelo = modelo or os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    # max_retries=1: los reintentos los controlamos nosotros en llamar_llm
    return ChatGoogleGenerativeAI(model=modelo, max_retries=1)


def llamar_llm(esquema, prompt: str, intentos: int = 3):
    """Llama al LLM pidiendo una respuesta con la estructura de 'esquema' (structured output).
    Si Gemini está saturado (503) o hemos llegado al límite (429), espera y reintenta.
    Si hay un modelo de respaldo en .env (GEMINI_MODEL_RESPALDO), lo prueba al final."""
    modelos = [os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")]
    if os.getenv("GEMINI_MODEL_RESPALDO"):
        modelos.append(os.getenv("GEMINI_MODEL_RESPALDO"))

    ultimo_error = None
    for modelo in modelos:
        for intento in range(1, intentos + 1):
            try:
                return obtener_llm(modelo).with_structured_output(esquema).invoke(prompt)
            except Exception as e:
                if not any(codigo in str(e) for codigo in ERRORES_TEMPORALES):
                    raise  # error de verdad (clave mal, modelo inexistente...): no insistimos
                ultimo_error = e
                espera = 5 * intento
                print(f"[llm] {modelo} no disponible (intento {intento}/{intentos}). Reintento en {espera}s...")
                time.sleep(espera)
    raise RuntimeError(f"Gemini no disponible tras varios intentos: {ultimo_error}")