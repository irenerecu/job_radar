from typing import TypedDict, Optional, Literal
from pydantic import BaseModel


class Oferta(BaseModel):
    # Obligatorios: sin estos datos, la oferta no sirve para nada
    id: str
    titulo: str
    empresa: str

    # Opcionales: en las ofertas reales muchas veces faltan
    ubicacion: Optional[str] = None
    modalidad: Optional[Literal["presencial", "hibrido", "remoto"]] = None
    descripcion: Optional[str] = None
    anios_experiencia: Optional[int] = None
    salario: Optional[str] = None
    url: Optional[str] = None
    fecha_publicacion: Optional[str] = None


class Descarte(BaseModel):
    oferta_id: str
    motivo: str  # p. ej. "Pide 5 años de experiencia (máx. 3)"


class EstadoAgente(TypedDict):
    perfil: dict                    # tus preferencias (perfil.yaml)
    ofertas: list[Oferta]           # ofertas que siguen en la carrera
    descartadas: list[Descarte]     # las eliminadas Y el motivo
    errores: list[str]              # ofertas mal formadas o datos que faltan
    informe: str                    # el resumen final en Markdown