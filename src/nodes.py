import json
from pathlib import Path

import yaml
from pydantic import ValidationError

from src.state import EstadoAgente, Oferta, Descarte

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

    quedan = []
    descartadas = list(state["descartadas"])

    for o in state["ofertas"]:
        motivo = None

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

def generar_informe(state: EstadoAgente) -> dict:
    """Crea un resumen en Markdown de lo que ha pasado."""
    lineas = ["# Informe de ofertas", "", "## ✅ Ofertas que pasan el filtro"]
    for o in state["ofertas"]:
        lineas.append(f"- **{o.titulo}** – {o.empresa} ({o.ubicacion or '¿ubicación?'}, {o.modalidad or '¿modalidad?'})")
    lineas += ["", "## ❌ Descartadas"]
    for d in state["descartadas"]:
        lineas.append(f"- {d.oferta_id}: {d.motivo}")
    lineas += ["", "## ⚠️ Avisos"]
    for e in state["errores"]:
        lineas.append(f"- {e}")
    return {"informe": "\n".join(lineas)}