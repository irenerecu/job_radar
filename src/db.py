import sqlite3
from datetime import datetime
from pathlib import Path

RUTA_DB = Path(__file__).resolve().parent.parent / "data" / "ofertas.db"


def conectar() -> sqlite3.Connection:
    """Abre la base de datos y crea la tabla la primera vez."""
    con = sqlite3.connect(RUTA_DB)
    con.execute("""
        CREATE TABLE IF NOT EXISTS decisiones (
            oferta_id TEXT PRIMARY KEY,
            titulo    TEXT,
            empresa   TEXT,
            nota      INTEGER,
            decision  TEXT,      -- aplicar / guardar / descartar
            fecha     TEXT
        )
    """)
    return con


def ofertas_ya_revisadas() -> dict[str, tuple[str, str]]:
    """Devuelve {oferta_id: (decision, fecha)} de todo lo que ya revisaste."""
    with conectar() as con:
        filas = con.execute("SELECT oferta_id, decision, fecha FROM decisiones").fetchall()
    return {oid: (dec, fecha) for oid, dec, fecha in filas}


def guardar_decision(oferta_id: str, titulo: str, empresa: str, nota: int, decision: str) -> None:
    fecha = datetime.now().strftime("%Y-%m-%d %H:%M")
    with conectar() as con:
        con.execute(
            "INSERT OR REPLACE INTO decisiones VALUES (?, ?, ?, ?, ?, ?)",
            (oferta_id, titulo, empresa, nota, decision, fecha),
        )