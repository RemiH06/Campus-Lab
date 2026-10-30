# -*- coding: utf-8 -*-
"""Junta en una sola carpeta plana, "99. Por depurar", todo lo que quedó fuera de la estructura nueva (01-11) en el
SharePoint oficial: las copias POR BORRAR y las imágenes que esperan la F3 (decisión de Remi, 30-oct).

- Plana: sin subcarpetas. Así ninguna ruta pasa de 260 caracteres (hoy 487 sí, y OneDrive no las baja).
- Los nombres repetidos llevan una marca fija de 6 caracteres sacada de su ruta original, como en el volumen:
  "opcion 2 (a1b2c3).jpg". Los que no se repiten conservan su nombre.
- "_indice.csv" (dentro de la carpeta y en salida/) dice de dónde venía cada archivo y qué acción le toca según
  Plan_Aplicacion_SharePoint.xlsx; F3 y el borrado final se guían por él.
- Los archivos del sistema (desktop.ini, .lock, ~$, Thumbs.db) se borran.
- Al final se borran las carpetas viejas que quedaron vacías.

Mismo permiso que la F2 (mover dentro de la carpeta sincronizada solo para esta reestructura).
Uso: python aplanar_por_depurar.py   (plan en seco; cambiar EJECUTAR_REAL a True después de revisarlo). Resumible.
"""
import csv
import hashlib
import os
import re
import sys
import unicodedata
from collections import Counter
from datetime import datetime
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import existe, larga, onedrive_corriendo  # noqa: E402

DESTINO = "99. Por depurar"
ESTRUCTURA = re.compile(r"^(0\d|1[01])\. ")
PLAN = SALIDA / "Plan_Aplicacion_SharePoint.xlsx"
INDICE = SALIDA / "Indice_Por_Depurar.csv"
LOG = SALIDA / "Log_Aplicacion_SharePoint.csv"
CORTO = re.compile(r"~\d+(\.[^.]{0,3})?$")  # nombre corto 8.3 de Windows


def nfc(t):
    return unicodedata.normalize("NFC", t)


def es_del_sistema(nombre):
    n = nombre.lower()
    return n.endswith((".ini", ".lock")) or n.startswith("~$") or n == "thumbs.db"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    carpeta = sp / DESTINO

    # 1. Lo que hay fuera de la estructura (y lo que ya se movió en una corrida anterior, por el índice)
    previos = {}
    if INDICE.exists():
        with open(INDICE, encoding="utf-8-sig", newline="") as f:
            previos = {fila["ruta_original"]: fila for fila in csv.DictReader(f)}
    archivos, sistema = [], []
    for top in sorted(os.listdir(sp)):
        if ESTRUCTURA.match(top) or top.startswith(".") or top == DESTINO or top.startswith("00."):
            continue
        p = sp / top
        caminos = [p] if p.is_file() else [Path(d, f) for d, _, fs in os.walk(p) for f in fs]
        for c in caminos:
            (sistema if es_del_sistema(c.name) else archivos).append(str(c.relative_to(sp)).replace(os.sep, "/"))

    # 2. Nombre plano: el mismo, salvo que se repita; entonces con marca de su ruta original
    todos = [nfc(r) for r in archivos] + [r for r in previos if r not in {nfc(a) for a in archivos}]
    repetidos = Counter(Path(r).name.casefold() for r in todos)
    plan = pd.read_excel(PLAN, sheet_name="Acciones").fillna("")
    accion = dict(zip(plan.ruta_actual.map(nfc), zip(plan.accion, plan.motivo)))
    usados, filas = set(), []
    for r_disco in archivos:
        r = nfc(r_disco)
        if r in previos and not CORTO.search(previos[r]["nombre_nuevo"]):
            nombre = previos[r]["nombre_nuevo"]
        else:
            p = Path(r)
            nombre = p.name
            # un nombre corto de Windows ("ACCIPI~1.DOC") choca con el alias corto de otros archivos del destino
            if repetidos[p.name.casefold()] > 1 or CORTO.search(p.name):
                nombre = f"{p.stem} ({hashlib.sha1(r.encode('utf-8')).hexdigest()[:6]}){p.suffix}"
        assert nombre.casefold() not in usados, f"nombre repetido: {nombre}"
        usados.add(nombre.casefold())
        a, m = accion.get(r, ("SIN PLAN", "llegó después de la F1"))
        filas.append({"nombre_nuevo": nombre, "ruta_original": r, "ruta_disco": r_disco, "accion": a, "motivo": m})
    filas += [v for k, v in previos.items() if k not in {f["ruta_original"] for f in filas}]  # ya movidos

    # Lo que el plan manda a la estructura nueva (MOVER/SUBIR) no va a "Por depurar": se queda donde está
    filas_estructura = [f for f in filas if f["accion"] in ("MOVER", "SUBIR")]
    for f in filas_estructura:
        print(f"  se queda (va a la estructura nueva, no a {DESTINO}): {f['ruta_disco']}")
    filas = [f for f in filas if f not in filas_estructura]
    pendientes = [f for f in filas if f.get("ruta_disco") and existe(sp / f["ruta_disco"])]
    print(f"Fuera de la estructura: {len(archivos)} archivos por mover, {len(filas) - len(pendientes)} ya movidos, "
          f"{len(sistema)} del sistema por borrar")
    print(f"  con marca por nombre repetido: {sum(1 for f in filas if f['nombre_nuevo'] != Path(f['ruta_original']).name)}")
    print("  por acción:", dict(Counter(f["accion"] for f in filas)))
    print(f"  ruta más larga en {DESTINO}: {max(len(str(carpeta / f['nombre_nuevo'])) for f in filas)} caracteres")
    if not EJECUTAR_REAL:
        pd.DataFrame(filas).to_excel(SALIDA / "Plan_Por_Depurar.xlsx", index=False)
        print(f"Plan en seco: {SALIDA / 'Plan_Por_Depurar.xlsx'}. EJECUTAR_REAL = False: no se cambió nada.")
        return

    # 3. Mover (el índice se escribe antes de cada tanda: si se corta, se sabe de dónde venía cada archivo)
    os.makedirs(larga(carpeta), exist_ok=True)
    columnas = ["nombre_nuevo", "ruta_original", "accion", "motivo"]

    def guardar_indice():
        for destino in (INDICE, carpeta / "_indice.csv"):
            with open(larga(destino), "w", encoding="utf-8-sig", newline="") as f:
                w = csv.DictWriter(f, fieldnames=columnas, extrasaction="ignore")
                w.writeheader()
                w.writerows(sorted(filas, key=lambda x: x["ruta_original"]))

    guardar_indice()
    errores = 0
    with open(LOG, "a", encoding="utf-8", newline="") as flog:
        log = csv.writer(flog)
        for n, f in enumerate(pendientes, 1):
            origen, destino = sp / f["ruta_disco"], carpeta / f["nombre_nuevo"]
            try:
                if existe(destino):
                    raise OSError("ya hay un archivo con ese nombre en el destino")
                os.rename(larga(origen), larga(destino))
                log.writerow([datetime.now().isoformat(timespec="seconds"), "POR DEPURAR", f["ruta_disco"],
                              f"{DESTINO}/{f['nombre_nuevo']}", "hecho"])
            except OSError as e:
                errores += 1
                log.writerow([datetime.now().isoformat(timespec="seconds"), "POR DEPURAR", f["ruta_disco"], "", f"ERROR {e}"])
                print(f"  ERROR ({e}) en {f['ruta_disco']}")
            if n % 500 == 0:
                flog.flush()
                print(f"  {n}/{len(pendientes)}")
        for r in sistema:
            try:
                os.remove(larga(sp / r))
                log.writerow([datetime.now().isoformat(timespec="seconds"), "BORRAR", r, "", "hecho"])
            except OSError as e:
                log.writerow([datetime.now().isoformat(timespec="seconds"), "BORRAR", r, "", f"ERROR {e}"])

    # 4. Carpetas viejas que quedaron vacías (de abajo hacia arriba)
    vacias = 0
    for top in os.listdir(sp):
        p = sp / top
        if ESTRUCTURA.match(top) or top == DESTINO or top.startswith(("00.", ".")) or not p.is_dir():
            continue
        for d, _, _ in sorted(os.walk(p), key=lambda t: -t[0].count(os.sep)):
            try:
                if not os.listdir(larga(d)):
                    os.rmdir(larga(d))
                    vacias += 1
            except OSError as e:  # p. ej. carpetas __MACOSX que Windows no deja borrar: se quedan
                print(f"  no se pudo borrar la carpeta vacía ({e.strerror}): {Path(d).relative_to(sp)}")
    print(f"Listo: {len(pendientes) - errores} movidos, {errores} errores, {vacias} carpetas vacías borradas. "
          f"Índice: {INDICE}")


if __name__ == "__main__":
    main()
