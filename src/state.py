from typing import TypedDict, Optional, Literal
from pydantic import BaseModel, Field


class Oferta(BaseModel):
    id: str
    titulo: str
    empresa: str
    ubicacion: Optional[str] = None
    modalidad: Optional[Literal["presencial", "hibrido", "remoto"]] = None
    descripcion: Optional[str] = None
    anios_experiencia: Optional[int] = None
    salario: Optional[str] = None
    url: Optional[str] = None
    fecha_publicacion: Optional[str] = None


class OfertaExtraida(BaseModel):
    """Una oferta tal y como el LLM la saca del texto de un correo de alerta."""
    titulo: str
    empresa: str
    ubicacion: Optional[str] = Field(None, description="Ciudad o provincia, sin país. Ej: 'Valencia'")
    modalidad: Optional[Literal["presencial", "hibrido", "remoto"]] = Field(
        None, description="Solo si el correo lo dice explícitamente")
    descripcion: Optional[str] = Field(None, description="Solo si el correo incluye descripción; si no, null")
    anios_experiencia: Optional[int] = Field(None, description="Solo si el correo lo dice; si no, null")
    url: Optional[str] = Field(None, description="Enlace a la oferta, copiado tal cual")


class ListaOfertas(BaseModel):
    ofertas: list[OfertaExtraida]


class Descarte(BaseModel):
    oferta_id: str
    motivo: str


class Evaluacion(BaseModel):
    """Lo que el LLM devuelve para cada oferta (structured output)."""
    oferta_id: str = Field(description="El id de la oferta evaluada")
    nota: int = Field(ge=0, le=100, description="Encaje global con el perfil, de 0 a 100")
    encaje: Literal["alto", "medio", "bajo"]
    motivos: list[str] = Field(description="2-3 razones por las que encaja")
    lo_que_falta: list[str] = Field(description="Requisitos de la oferta que el perfil no cubre")
    cv_recomendado: Literal["ia", "ds", "de"] = Field(
        description="ia = IA y automatización, ds = Data Science, de = Data Engineering")


class EstadoAgente(TypedDict):
    perfil: dict
    ofertas: list[Oferta]
    descartadas: list[Descarte]
    errores: list[str]
    evaluaciones: list[Evaluacion]  # resultado del LLM, ordenado por nota
    decisiones: dict[str, str]      # {oferta_id: "aplicar" / "guardar" / "descartar"}
    informe: str