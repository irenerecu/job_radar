"""API para que n8n (u otra herramienta) pueda usar el agente por HTTP.

Arrancar:  uvicorn src.api:app --reload --port 8000
Probar:    http://localhost:8000/docs
"""
from fastapi import FastAPI
from pydantic import BaseModel

from src.state import Oferta
from src.graph import construir_grafo

app = FastAPI(title="Job Agent de Irene", version="0.4")
grafo_api = construir_grafo(modo="api")


class Peticion(BaseModel):
    ofertas: list[Oferta]


@app.get("/salud")
def salud():
    """Para comprobar que la API está viva."""
    return {"estado": "ok"}


@app.post("/evaluar")
def evaluar(peticion: Peticion):
    """Recibe ofertas, las filtra y las puntúa con el LLM. Devuelve el ranking."""
    estado_inicial = {
        "perfil": {}, "ofertas": peticion.ofertas, "descartadas": [], "errores": [],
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