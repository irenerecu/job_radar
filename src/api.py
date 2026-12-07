"""API para que n8n (u otra herramienta) pueda usar el agente por HTTP.

Arrancar:  uvicorn src.api:app --reload --port 8000
Probar:    http://localhost:8000/docs
"""
from fastapi import FastAPI
from pydantic import BaseModel

from src.state import Oferta
from src.graph import construir_grafo
from src.extractor import extraer_ofertas

app = FastAPI(title="Job Agent de Irene", version="0.4")
grafo_api = construir_grafo(modo="api")


class Peticion(BaseModel):
    ofertas: list[Oferta]


class PeticionCorreo(BaseModel):
    texto: str                 # el texto del correo de alertas
    fuente: str = "linkedin"   # de qué portal viene


@app.get("/salud")
def salud():
    """Para comprobar que la API está viva."""
    return {"estado": "ok"}


@app.post("/extraer")
def extraer(peticion: PeticionCorreo):
    """Solo extrae las ofertas del correo (útil para comprobar que el extractor funciona)."""
    ofertas = extraer_ofertas(peticion.texto, peticion.fuente)
    return {"ofertas": [o.model_dump() for o in ofertas]}


@app.post("/procesar_correo")
def procesar_correo(peticion: PeticionCorreo):
    """Extrae las ofertas del correo y las evalúa: todo en una sola llamada (la que usará n8n)."""
    try:
        ofertas = extraer_ofertas(peticion.texto, peticion.fuente)
    except Exception as e:
        # Si falla la extracción de ESTE correo, lo avisamos y n8n sigue con los demás
        print(f"[api] No se pudo extraer el correo: {type(e).__name__}: {e}")
        return {"ranking": [], "descartadas": [], "extraidas": 0, "informe": "",
                "avisos": [f"No se pudo procesar el correo ({type(e).__name__}): {str(e)[:200]}"]}
    resultado = _evaluar_ofertas(ofertas)
    resultado["extraidas"] = len(ofertas)
    return resultado


@app.post("/evaluar")
def evaluar(peticion: Peticion):
    """Recibe ofertas ya estructuradas, las filtra y las puntúa con el LLM."""
    return _evaluar_ofertas(peticion.ofertas)


def _evaluar_ofertas(ofertas: list[Oferta]) -> dict:
    estado_inicial = {
        "perfil": {}, "ofertas": ofertas, "descartadas": [], "errores": [],
        "evaluaciones": [], "decisiones": {}, "informe": "",
    }
    r = grafo_api.invoke(estado_inicial)

    # Juntamos cada evaluación con los datos de su oferta: a n8n le llega todo en un solo objeto
    ofertas_por_id = {o.id: o for o in r["ofertas"]}
    ranking = [
        {**ofertas_por_id[ev.oferta_id].model_dump(), **ev.model_dump()}
        for ev in r["evaluaciones"]
    ]
    return {
        "ranking": ranking,
        "descartadas": [d.model_dump() for d in r["descartadas"]],
        "avisos": r["errores"],
        "informe": r["informe"],
    }