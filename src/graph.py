from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.types import Command

from src.state import EstadoAgente
from src.nodes import (
    cargar_perfil, obtener_ofertas, validar, filtro_reglas,
    puntuar_con_llm, revision_humana, guardar, generar_informe,
)


def construir_grafo():
    builder = StateGraph(EstadoAgente)

    # 1. Añadir los nodos (cada uno es una función)
    builder.add_node("cargar_perfil", cargar_perfil)
    builder.add_node("obtener_ofertas", obtener_ofertas)
    builder.add_node("validar", validar)
    builder.add_node("filtro_reglas", filtro_reglas)
    builder.add_node("puntuar_con_llm", puntuar_con_llm)
    builder.add_node("revision_humana", revision_humana)
    builder.add_node("guardar", guardar)
    builder.add_node("generar_informe", generar_informe)

    # 2. Conectarlos en orden con aristas (edges)
    builder.add_edge(START, "cargar_perfil")
    builder.add_edge("cargar_perfil", "obtener_ofertas")
    builder.add_edge("obtener_ofertas", "validar")
    builder.add_edge("validar", "filtro_reglas")
    builder.add_edge("filtro_reglas", "puntuar_con_llm")
    builder.add_edge("puntuar_con_llm", "revision_humana")
    builder.add_edge("revision_humana", "guardar")
    builder.add_edge("guardar", "generar_informe")
    builder.add_edge("generar_informe", END)

    # 3. El checkpointer guarda el estado para poder PAUSAR y REANUDAR el grafo.
    #    Le indicamos qué clases nuestras puede guardar y recuperar (por seguridad).
    serializador = JsonPlusSerializer(allowed_msgpack_modules=[
        ("src.state", "Oferta"), ("src.state", "Descarte"), ("src.state", "Evaluacion"),
    ])
    return builder.compile(checkpointer=InMemorySaver(serde=serializador))


OPCIONES = {"a": "aplicar", "g": "guardar", "d": "descartar"}


def preguntar_decisiones(ofertas: list[dict]) -> dict[str, str]:
    """Te enseña cada oferta en la terminal y recoge tu decisión."""
    print("\n=== REVISIÓN HUMANA ===  (a = aplicar · g = guardar para luego · d = descartar)")
    decisiones = {}
    for o in ofertas:
        print(f"\n{o['nota']}/100 ({o['encaje']}) · {o['titulo']} – {o['empresa']}")
        respuesta = ""
        while respuesta not in OPCIONES:
            respuesta = input("¿Qué hacemos? [a/g/d]: ").strip().lower()
        decisiones[o["oferta_id"]] = OPCIONES[respuesta]
    return decisiones


if __name__ == "__main__":
    grafo = construir_grafo()
    config = {"configurable": {"thread_id": "ejecucion-1"}}  # identifica esta ejecución
    estado_inicial = {"perfil": {}, "ofertas": [], "descartadas": [], "errores": [],
                      "evaluaciones": [], "decisiones": {}, "informe": ""}

    # Primera parte: corre hasta que revision_humana llama a interrupt()
    resultado = grafo.invoke(estado_inicial, config)

    # Si el grafo se ha pausado, te preguntamos y lo reanudamos con tus respuestas
    if "__interrupt__" in resultado:
        datos = resultado["__interrupt__"][0].value
        decisiones = preguntar_decisiones(datos["ofertas"])
        resultado = grafo.invoke(Command(resume=decisiones), config)

    print("\n" + resultado["informe"])