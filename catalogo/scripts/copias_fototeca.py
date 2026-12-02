# -*- coding: utf-8 -*-
"""Copias de consulta de 1024 px en SharePoint con la MISMA estructura y nombres que la Fototeca del volumen
(autorizado por Remi, 1-dic). Sustituye al acomodo viejo de copias_consulta.py (que partía especies y ponía el id al
final, y solo cubría 3,274 fotos).

Para cada foto de la tabla fotos en Y:\\Galería\\Fototeca\\<carpeta>\\<id> <desc>.<ext>, la copia es
"08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)/<carpeta>/<id> <desc>.jpg".
Se arma primero en salida/fototeca/copias (resumible): si ya hay una copia vieja de esa foto en salida/f3/copias_consulta
("... (<id>).jpg") solo se copia con el nombre nuevo; si no, se genera desde el original (espejo local primero).
Audiovisuales y Documentos no llevan copia.

python copias_fototeca.py            arma las copias locales y el plan (no toca SharePoint)
python copias_fototeca.py --real     además: mueve la carpeta vieja a "99. Por depurar/Copias de consulta antiguas (dic-2026)"
                                      (no se borra nada) y copia la nueva con el índice de fotos
"""
import os
import re
import shutil
import sqlite3
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402
from copias_consulta import DESTINO, LOCAL as VIEJAS, generar  # noqa: E402

LOCAL = SALIDA / "fototeca" / "copias"
RAIZ = "Y:\\Galería\\Fototeca\\"
ANTIGUAS = "99. Por depurar/Copias de consulta antiguas (dic-2026)"


def plan():
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    viejas = {}
    for p in VIEJAS.rglob("*.jpg"):
        m = re.search(r"\((\d+)\)\.jpg$", p.name)
        if m:
            viejas[int(m[1])] = p
    filas = []
    for fid, ruta in con.execute("SELECT id, ruta_actual FROM fotos WHERE ruta_actual LIKE ?", (RAIZ + "%",)):
        rel = PureWindowsPath(ruta[len(RAIZ):])
        if rel.parts[0] in ("Audiovisuales", "Documentos"):
            continue
        copia = Path(*rel.parent.parts, rel.stem + ".jpg")
        filas.append((fid, ruta, copia, viejas.get(fid)))
    return filas


class F:  # lo que espera generar() de copias_consulta
    def __init__(self, ruta, copia):
        self.foto_volumen, self.copia = ruta, copia


def una(f):
    fid, ruta, copia, vieja = f
    destino = LOCAL / copia
    if destino.exists():
        return ""
    destino.parent.mkdir(parents=True, exist_ok=True)
    if vieja and vieja.exists():
        shutil.copy2(vieja, destino)
        return ""
    import copias_consulta
    copias_consulta.LOCAL = LOCAL  # generar() escribe en LOCAL / copia
    _, error = generar(F(ruta, str(copia).replace("\\", "/")))
    return error


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    filas = plan()
    reuso = sum(1 for f in filas if f[3])
    print(f"Copias: {len(filas):,} ({reuso:,} reusadas de las viejas, {len(filas) - reuso:,} por generar)")
    errores = {}
    with ThreadPoolExecutor(6) as h:
        for n, (f, e) in enumerate(zip(filas, h.map(una, filas)), 1):
            if e:
                errores[f[0]] = e
            if n % 500 == 0:
                print(f"  {n:,}/{len(filas):,}, {len(errores)} con error", flush=True)
    print(f"Listas en {LOCAL}. Con error: {len(errores)} {list(errores.items())[:5]}")
    if "--real" not in sys.argv:
        print("Sin --real: SharePoint no se tocó.")
        return
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    vieja, antiguas = sp / DESTINO, sp / ANTIGUAS
    if vieja.exists() and not antiguas.exists():
        os.makedirs(larga(antiguas.parent), exist_ok=True)
        os.rename(larga(vieja), larga(antiguas))
        print(f"Carpeta vieja movida a {ANTIGUAS}")
    hechas = 0
    for p in sorted(LOCAL.rglob("*.jpg")):
        d = vieja / p.relative_to(LOCAL)
        if not os.path.exists(larga(d)):
            os.makedirs(larga(d.parent), exist_ok=True)
            shutil.copy2(p, larga(d))
            hechas += 1
    indice = SALIDA / "fototeca" / "Indice de fotos.xlsx"
    shutil.copy2(indice, larga(vieja / indice.name))
    print(f"Copiadas a SharePoint: {hechas:,} + índice")


if __name__ == "__main__":
    main()
