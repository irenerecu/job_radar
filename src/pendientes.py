from src.db import conectar

with conectar() as con:
    filas = con.execute(
        "SELECT ___, ___, ___, decision FROM decisiones "
        "WHERE decision IN (___, ___) "
        "ORDER BY ___ DESC"
    ).fetchall()

for titulo, empresa, nota, decision in filas:
    print(f"{nota}/100 · {titulo} – {empresa} → {decision}")