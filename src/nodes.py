import json
from pathlib import Path

import yaml
from pydantic import ValidationError

from src.state import EstadoAgente, Oferta, Descarte, Evaluacion
from src.llm import llamar_llm
from src.db import ofertas_ya_revisadas, guardar_decision
from langgraph.types import interrupt

RAIZ = Path(__file__).resolve().parent.parent  # carpeta job-agent/


def cargar_perfil(state: EstadoAgente) -> dict:
    """Lee tus preferencias de config/perfil.yaml."""
    ruta = RAIZ / "config" / "perfil.yaml"
    with open(ruta, encoding="utf-8") as f:
        perfil = yaml.safe_load(f)
    print(f"[cargar_perfil] Perfil cargado: {perfil.get('nombre')}")
    return {"perfil": perfil}


def obtener_ofertas(state: EstadoAgente) -> dict:
    """Lee las ofertas en bruto y las convierte en objetos Oferta.
    Si una oferta está mal formada, se anota en 'errores' y se sigue con las demás."""
    ruta = RAIZ / "data" / "ofertas_ejemplo.json"
    with open(ruta, encoding="utf-8") as f:
        datos = json.load(f)

    ofertas, errores = [], []
    for bruta in datos:
        try:
            ofertas.append(Oferta(**bruta))
        except ValidationError as e:
            errores.append(f"Oferta mal formada ({bruta.get('id', 'sin id')}): {e.errors()[0]['msg']}")
    print(f"[obtener_ofertas] {len(ofertas)} ofertas leídas, {len(errores)} con errores")
    return {"ofertas": ofertas, "errores": errores}


def validar(state: EstadoAgente) -> dict:
    """Detecta ofertas incompletas. No las elimina: las marca con un aviso."""
    errores = list(state["errores"])
    for o in state["ofertas"]:
        faltan = [campo for campo in ("ubicacion", "modalidad", "descripcion") if getattr(o, campo) is None]
        if faltan:
            errores.append(f"{o.id} ({o.titulo}): faltan datos -> {', '.join(faltan)}")
    print(f"[validar] {len(errores)} avisos en total")
    return {"errores": errores}


def filtro_reglas(state: EstadoAgente) -> dict:
    """Descarta, SIN IA, las ofertas que seguro no encajan. Guarda siempre el motivo."""
    perfil = state["perfil"]
    max_anios = perfil["max_anios_experiencia"]
    zonas = [z.lower() for z in perfil["zonas_presencial_hibrido"]]
    acepta_remoto = perfil["acepta_remoto"]

    ya_revisadas = ofertas_ya_revisadas()  # lo que ya decidiste en ejecuciones anteriores

    quedan = []
    descartadas = list(state["descartadas"])

    for o in state["ofertas"]:
        motivo = None

        # Regla 0: no repetir ofertas que ya revisaste
        if o.id in ya_revisadas:
            decision, fecha = ya_revisadas[o.id]
            motivo = f"Ya revisada el {fecha} (decidiste: {decision})"

        # Regla 1: experiencia
        if o.anios_experiencia is not None and o.anios_experiencia > max_anios:
            motivo = f"Pide {o.anios_experiencia} años de experiencia (máx. {max_anios})"

        # Regla 2: remoto
        if o.modalidad == "remoto" and not acepta_remoto:
            motivo = "Es remoto y no aceptas remoto"

        # Regla 3: zona (solo para presencial o híbrido)
        if o.modalidad in ("presencial", "hibrido") and o.ubicacion is not None:
            if o.ubicacion.lower() not in zonas:
                motivo = f"{o.modalidad} en {o.ubicacion}, fuera de tus zonas"

        # Decidir: ¿se descarta o sigue?

        if motivo:
            descartadas.append(Descarte(oferta_id=o.id, motivo=motivo))
        else:
            quedan.append(o)

    print(f"[filtro_reglas] Quedan {len(quedan)}, descartadas {len(descartadas)}")
    return {"ofertas": quedan, "descartadas": descartadas}


PROMPT_EVALUACION = """Eres un asesor de carrera experto en perfiles de datos e IA.
Evalúa con honestidad cuánto encaja esta oferta con el perfil de la candidata.

PERFIL DE LA CANDIDATA:
{perfil}

OFERTA:
{oferta}

Instrucciones:
- nota: 0-100. Más de 75 = muy buen encaje; 50-75 = encaje parcial; menos de 50 = poco encaje.
- Da más peso a lo que le apasiona (sus palabras clave prioritarias).
- Si a la oferta le faltan datos, evalúa con lo que haya. NUNCA supongas requisitos
  que la oferta no menciona (nada de "estos puestos suelen pedir...").
- Si la oferta no tiene descripción, básate solo en el título, la empresa y la ubicación,
  y deja lo_que_falta vacío.
- lo_que_falta: solo requisitos que aparecen escritos en la oferta y no cubre el perfil.
- Usa como oferta_id exactamente: {oferta_id}
"""


def puntuar_con_llm(state: EstadoAgente) -> dict:
    """Pide al LLM una evaluación estructurada de cada oferta que ha pasado el filtro."""
    perfil_texto = yaml.dump(state["perfil"], allow_unicode=True)

    evaluaciones = []
    errores = list(state["errores"])
    for o in state["ofertas"]:
        prompt = PROMPT_EVALUACION.format(
            perfil=perfil_texto,
            oferta=o.model_dump_json(indent=2, exclude_none=True),
            oferta_id=o.id,
        )
        try:
            ev = llamar_llm(Evaluacion, prompt)
            ev.oferta_id = o.id  # por seguridad: no confiamos en que el LLM copie bien el id

            # Sin descripción no tocamos la nota, pero avisamos de que es preliminar
            if o.descripcion is None:
                ev.motivos.append("Nota preliminar: la oferta no trae descripción, revísala en el enlace")

            evaluaciones.append(ev)
            print(f"[puntuar_con_llm] {o.id}: {ev.nota}/100 ({ev.encaje})")
        except Exception as e:  # si falla una oferta, seguimos con las demás
            errores.append(f"{o.id}: no se pudo evaluar con el LLM ({type(e).__name__}: {e})")
            print(f"[puntuar_con_llm] {o.id}: ERROR -> {type(e).__name__}")

    evaluaciones.sort(key=lambda ev: ev.nota, reverse=True)
    return {"evaluaciones": evaluaciones, "errores": errores}


def revision_humana(state: EstadoAgente) -> dict:
    """Pausa el agente y te pide una decisión para cada oferta evaluada (human-in-the-loop)."""
    if not state["evaluaciones"]:
        print("[revision_humana] No hay ofertas nuevas que revisar")
        return {"decisiones": {}}

    ofertas_por_id = {o.id: o for o in state["ofertas"]}
    resumen = [
        {
            "oferta_id": ev.oferta_id,
            "titulo": ofertas_por_id[ev.oferta_id].titulo,
            "empresa": ofertas_por_id[ev.oferta_id].empresa,
            "nota": ev.nota,
            "encaje": ev.encaje,
        }
        for ev in state["evaluaciones"]
    ]

    # Aquí el grafo SE DETIENE. Lo que se pase al reanudar (Command(resume=...))
    # es lo que devuelve interrupt(): un diccionario {oferta_id: decisión}.
    decisiones = interrupt({"pregunta": "¿Qué hacemos con cada oferta?", "ofertas": resumen})

    print(f"[revision_humana] Recibidas {len(decisiones)} decisiones")
    return {"decisiones": decisiones}


def guardar(state: EstadoAgente) -> dict:
    """Guarda tus decisiones en SQLite para no volver a enseñarte las mismas ofertas."""
    evaluaciones_por_id = {ev.oferta_id: ev for ev in state["evaluaciones"]}
    ofertas_por_id = {o.id: o for o in state["ofertas"]}
    for oferta_id, decision in state["decisiones"].items():
        o = ofertas_por_id[oferta_id]
        guardar_decision(oferta_id, o.titulo, o.empresa, evaluaciones_por_id[oferta_id].nota, decision)
    print(f"[guardar] {len(state['decisiones'])} decisiones guardadas en data/ofertas.db")
    return {}


def generar_informe(state: EstadoAgente) -> dict:
    """Crea un resumen en Markdown de lo que ha pasado."""
    ofertas_por_id = {o.id: o for o in state["ofertas"]}
    lineas = ["# Informe de ofertas", "", "## ⭐ Ranking (evaluado por IA)"]
    for ev in state["evaluaciones"]:
        o = ofertas_por_id[ev.oferta_id]
        decision = state["decisiones"].get(ev.oferta_id, "sin decidir")
        lineas.append(f"### {ev.nota}/100 · {o.titulo} – {o.empresa}  →  {decision.upper()}")
        lineas.append(f"- {o.ubicacion or '¿ubicación?'} · {o.modalidad or '¿modalidad?'} · Encaje: **{ev.encaje}** · CV: `{ev.cv_recomendado}`")
        lineas.append(f"- ✔ Motivos: {'; '.join(ev.motivos)}")
        if ev.lo_que_falta:
            lineas.append(f"- ✘ Te falta: {'; '.join(ev.lo_que_falta)}")
        if o.url:
            lineas.append(f"- 🔗 {o.url}")
        lineas.append("")
    lineas += ["", "## ❌ Descartadas"]
    for d in state["descartadas"]:
        lineas.append(f"- {d.oferta_id}: {d.motivo}")
    lineas += ["", "## ⚠️ Avisos"]
    for e in state["errores"]:
        lineas.append(f"- {e}")
    return {"informe": "\n".join(lineas)}