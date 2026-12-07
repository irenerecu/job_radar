"""Extrae ofertas estructuradas del texto de un correo de alertas de empleo usando el LLM."""
import hashlib

from src.llm import obtener_llm
from src.state import ListaOfertas, Oferta

PROMPT_EXTRACCION = """Del siguiente correo de alertas de empleo ({fuente}), extrae TODAS las ofertas de trabajo.

Reglas:
- No inventes datos: si un campo no aparece en el correo, déjalo en null.
- modalidad: "remoto" si dice remoto/en remoto/remote; "hibrido" si dice híbrido/hybrid;
  "presencial" si dice presencial/on-site. Si no lo dice, null.
- ubicacion: solo la ciudad o provincia (ej. "Valencia"), sin país ni región.
- url: copia el enlace de cada oferta tal cual aparece.
- Ignora anuncios, publicidad, "empleos que te pueden interesar" sin datos y textos legales.

CORREO:
{texto}
"""


def generar_id(fuente: str, titulo: str, empresa: str) -> str:
    """Id estable: la misma oferta siempre tiene el mismo id (sirve para no repetirla)."""
    clave = f"{titulo.strip().lower()}|{empresa.strip().lower()}"
    return f"{fuente[:2]}-{hashlib.sha1(clave.encode('utf-8')).hexdigest()[:10]}"


def extraer_ofertas(texto: str, fuente: str = "linkedin") -> list[Oferta]:
    llm = obtener_llm().with_structured_output(ListaOfertas)
    resultado = llm.invoke(PROMPT_EXTRACCION.format(fuente=fuente, texto=texto[:20000]))

    ofertas = []
    for e in resultado.ofertas:
        ofertas.append(Oferta(id=generar_id(fuente, e.titulo, e.empresa), **e.model_dump()))
    print(f"[extractor] {len(ofertas)} ofertas extraídas del correo de {fuente}")
    return ofertas