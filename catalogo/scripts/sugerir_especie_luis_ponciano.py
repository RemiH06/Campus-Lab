"""Sugerencia de especie (NO confirmada) para las 45 fotos que Luis Ponciano dio de alta desde OneDrive.

    python catalogo/scripts/sugerir_especie_luis_ponciano.py          # plan en seco
    python catalogo/scripts/sugerir_especie_luis_ponciano.py --real   # escribe las pistas

La especie sale del nombre de la carpeta de Luis (`TODAS\\Ceiba mexicana\\...`). Se verifica contra
lo que ya está CONFIRMADO para las demás fotos de Luis de esa misma carpeta: si la carpeta tiene
fotos confirmadas y su especie no es la del mapa, la sugerencia se marca DUDOSA y no se escribe.

Escribe en `pistas_nombre_archivo` (tipo `carpeta_luis_ponciano`); revision_web (8040) las muestra en
su cola, categoría "carpeta_luis_ponciano", y ahí se confirman o rechazan. Nunca toca `fotos`.
Resumible: no duplica pistas ya escritas y salta fotos con rechazo previo.
"""
import collections
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.rutas import RUTA_BD  # noqa: E402

TIPO = "carpeta_luis_ponciano"
# Carpeta de Luis -> nombre científico (plan del 28-oct, CLAUDE.md).
MAPA = {
    "Ceiba mexicana": "Ceiba pentandra",
    "Colorín flama": "Erythrina abyssinica",
    "Jinicuil FALTA GENERAL": "Inga jinicuil",
    "Jinicuil": "Inga jinicuil",
    "Tepemezquite": "Lysiloma microphylla",
    "Papelillo rojo": "Bursera multijuga",
    "Capulín": "Prunus serotina",
    "Magnolia zapopana": "Magnolia pugana",
}
carpeta = lambda ruta: re.split(r"[\\/]", ruta)[-2]  # noqa: E731


def main(real):
    c = sqlite3.connect(RUTA_BD)
    altas = c.execute("""
        SELECT f.id, o.ruta_relativa FROM fotos f JOIN fotos_originales o ON o.foto_id = f.id
        WHERE o.criterio = 'alta desde OneDrive' AND f.especie_id IS NULL AND f.estado = 'pendiente'
    """).fetchall()
    # Lo confirmado para las otras fotos de Luis, por carpeta.
    confirmadas = collections.defaultdict(collections.Counter)
    for ruta, sci in c.execute("""
        SELECT o.ruta_relativa, e.nombre_cientifico FROM fotos f
        JOIN fotos_originales o ON o.foto_id = f.id JOIN especies e ON e.id = f.especie_id
        WHERE o.fuente = 'onedrive_luis_ponciano' AND f.estado = 'usable'"""):
        confirmadas[carpeta(ruta)][sci] += 1
    rechazadas = {r[0] for r in c.execute(
        "SELECT foto_id FROM identificaciones_revisadas WHERE decision = 'rechazada'")}
    ya = {r[0] for r in c.execute("SELECT foto_id FROM pistas_nombre_archivo WHERE tipo = ?", (TIPO,))}

    filas, resumen = [], collections.Counter()
    for fid, ruta in altas:
        cp = carpeta(ruta)
        sci = MAPA.get(cp)
        otras = confirmadas.get(cp) or confirmadas.get(cp.replace(" FALTA GENERAL", ""))
        if not sci:
            estado = "SIN MAPA"
        elif fid in rechazadas:
            estado = "RECHAZO PREVIO"
        elif otras and sci not in otras:
            estado = f"DUDOSA (carpeta confirmada como {dict(otras)})"
        elif fid in ya:
            estado = "YA ESCRITA"
        else:
            estado = "OK" + (f" (coincide con {otras[sci]} confirmadas)" if otras else " (sin otras confirmadas)")
            filas.append((fid, TIPO, cp, sci))
        resumen[(cp, sci, estado)] += 1
    for (cp, sci, estado), n in sorted(resumen.items()):
        print(f"{n:3}  {cp:24} -> {sci or '-':22} {estado}")
    print(f"Por escribir: {len(filas)} de {len(altas)}")
    if real and filas:
        c.executemany("INSERT INTO pistas_nombre_archivo (foto_id, tipo, texto_encontrado, nombre_cientifico) "
                      "VALUES (?, ?, ?, ?)", filas)
        c.commit()
        print("Escritas.")
    elif not real:
        print("Plan en seco. Con --real se escriben.")


if __name__ == "__main__":
    main("--real" in sys.argv)
