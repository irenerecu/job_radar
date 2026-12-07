from src.db import conectar

with conectar() as con:
    filas = con.execute(
        "SELECT titulo, empresa, nota, decision FROM decisiones "
        "WHERE decision IN ('aplicar', 'guardar') "
        "ORDER BY nota DESC"
    ).fetchall()

if not filas:
    print("No tienes ofertas pendientes.")

for titulo, empresa, nota, decision in filas:
    print(f"{nota}/100 · {titulo} – {empresa} → {decision}")