from langgraph.graph import StateGraph, START, END

from src.state import EstadoAgente
from src.nodes import cargar_perfil, obtener_ofertas, validar, filtro_reglas, puntuar_con_llm, generar_informe


def construir_grafo():
    builder = StateGraph(EstadoAgente)

    # 1. Añadir los nodos (cada uno es una función)
    builder.add_node("cargar_perfil", cargar_perfil)
    builder.add_node("obtener_ofertas", obtener_ofertas)
    builder.add_node("validar", validar)
    builder.add_node("filtro_reglas", filtro_reglas)
    builder.add_node("puntuar_con_llm", puntuar_con_llm)
    builder.add_node("generar_informe", generar_informe)

    # 2. Conectarlos en orden con aristas (edges)
    builder.add_edge(START, "cargar_perfil")
    builder.add_edge("cargar_perfil", "obtener_ofertas")
    builder.add_edge("obtener_ofertas", "validar")
    builder.add_edge("validar", "filtro_reglas")
    builder.add_edge("filtro_reglas", "puntuar_con_llm")
    builder.add_edge("puntuar_con_llm", "generar_informe")
    builder.add_edge("generar_informe", END)

    return builder.compile()


if __name__ == "__main__":
    grafo = construir_grafo()
    estado_inicial = {"perfil": {}, "ofertas": [], "descartadas": [], "errores": [], "evaluaciones": [], "informe": ""}
    resultado = grafo.invoke(estado_inicial)
    print("\n" + resultado["informe"])