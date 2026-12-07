"""Extrae ofertas estructuradas del texto de un correo de alertas de empleo usando el LLM."""
import hashlib
import re

from src.llm import llamar_llm
from src.state import ListaOfertas, Oferta

PROMPT_EXTRACCION = """Del siguiente correo de alertas de empleo ({fuente}), extrae TODAS las ofertas de trabajo.

Reglas:
- No inventes datos: si un campo no aparece en el correo, déjalo en null.
- modalidad: "remoto" si dice remoto/en remoto/remote; "hibrido" si dice híbrido/hybrid;
  "presencial" si dice presencial/on-site. Si no lo dice, null.
- ubicacion: la ciudad o provincia (ej. "Valencia"). Si solo indica el país, pon el país (ej. "España").
- url: copia el enlace de cada oferta tal cual aparece.
- Ignora anuncios, publicidad, "empleos que te pueden interesar" sin datos y textos legales.

CORREO:
{texto}
"""


def limpiar_url(url: str | None) -> str | None:
    """Quita los parámetros de seguimiento. En LinkedIn deja solo .../jobs/view/<número>."""
    if not url:
        return None
    m = re.search(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)", url)
    if m:
        return f"https://www.linkedin.com/jobs/view/{m.group(1)}"
    return url.split("?")[0]


def generar_id(fuente: str, titulo: str, empresa: str, url: str | None) -> str:
    """Id estable: la misma oferta siempre tiene el mismo id (sirve para no repetirla).
    Si el enlace trae el número de oferta de LinkedIn, usamos ese número."""
    if url:
        m = re.search(r"/jobs/view/(\d+)", url)
        if m:
            return f"li-{m.group(1)}"
    clave = f"{titulo.strip().lower()}|{empresa.strip().lower()}"
    return f"{fuente[:2]}-{hashlib.sha1(clave.encode('utf-8')).hexdigest()[:10]}"


def extraer_ofertas(texto: str, fuente: str = "linkedin") -> list[Oferta]:
    resultado = llamar_llm(ListaOfertas, PROMPT_EXTRACCION.format(fuente=fuente, texto=texto[:20000]))

    ofertas = []
    for e in resultado.ofertas:
        e.url = limpiar_url(e.url)
        ofertas.append(Oferta(id=generar_id(fuente, e.titulo, e.empresa, e.url), **e.model_dump()))
    print(f"[extractor] {len(ofertas)} ofertas extraídas del correo de {fuente}")
    return ofertas