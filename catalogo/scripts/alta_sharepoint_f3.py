# -*- coding: utf-8 -*-
"""F3, paso 2: las fotos de "99. Por depurar" que no estaban en el volumen (COPIAR AL VOLUMEN en
Plan_F3_Imagenes.xlsx) se copian a Y:\\Galería\\Fotos_Unificadas con la convención de nombre y se dan de alta en fotos.

- Una por imagen distinta (las repetidas por nombre y tamaño no se copian dos veces).
- No entran ilustraciones, logos ni las fotos de muestras de barro: se quedan en SharePoint (NO ALTA).
- Rama ESPECIE para las fotos de aves del sitio y del libro; EVENTOS para actividades. Sin autor ni especie: se
  identifican después en las herramientas de revisión, como cualquier foto nueva.
- Alta: estado pendiente, origen sharepoint_f3, ruta_original SHAREPOINT_F3/<ruta original en SharePoint>.
- La copia se verifica por SHA-1 contra el original antes de dar de alta; lo leído de OneDrive se libera.

Uso: python alta_sharepoint_f3.py   (plan en seco: salida/f3/Plan_Alta_SharePoint_F3.xlsx)
     cambiar EJECUTAR_REAL a True después de revisarlo. Necesita la red del ITESO. Resumible: no duplica.
"""
import hashlib
import os
import re
import shutil
import sqlite3
import sys
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402
from fotos_luis_ponciano import liberar_espacio  # noqa: E402

PLAN_F3 = SALIDA / "Plan_F3_Imagenes.xlsx"
PLAN = SALIDA / "f3" / "Plan_Alta_SharePoint_F3.xlsx"
VOLUMEN = Path("Y:/Galería/Fotos_Unificadas")
FUENTE, PREFIJO = "sharepoint_f3", "SHAREPOINT_F3"
NO_ALTA = re.compile(r"/Ilustraci[oó]n/|/Logo Campus Lab/|/Barro/", re.I)  # Barro: muestras de tierra del proyecto de Santiago, no biodiversidad
AVES = re.compile(r"Fotos sitio Aves|Proyecto libro Aves ITESO/Fotos|Fotos aves iteso", re.I)


def sha1(ruta):
    h = hashlib.sha1()
    with open(larga(ruta), "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def plan(sp):
    i = pd.read_excel(PLAN_F3, sheet_name="Imagenes")
    p = i[(i.accion_f3 == "COPIAR AL VOLUMEN") & ~i.repetida].copy()
    en_disco = {unicodedata.normalize("NFC", e.name).lower(): e.path for e in os.scandir(larga(sp / "99. Por depurar"))}
    p["disco"] = p.nombre_nuevo.map(lambda n: en_disco.get(unicodedata.normalize("NFC", n).lower()))
    p["Accion"] = ["NO ALTA (pieza, se queda en SharePoint)" if NO_ALTA.search(r) else "ALTA" for r in p.ruta_original]
    p["rama"] = ["ESPECIE" if AVES.search(r) else "EVENTOS" for r in p.ruta_original]
    p["ruta_original_bd"] = PREFIJO + "/" + p.ruta_original
    ext = p.nombre_nuevo.str.rsplit(".", n=1).str[-1].str.lower().replace("jpeg", "jpg")
    marca = p.ruta_original_bd.map(lambda r: hashlib.sha1(r.encode()).hexdigest()[:6])
    p["nombre_volumen"] = p.rama + "-SINAUTOR-SINESP-" + marca + "." + ext
    assert p.nombre_volumen.is_unique and p.disco.notna().all()
    return p


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    p = plan(sp)
    con = sqlite3.connect(RUTA_BD, timeout=60)  # espera si otra lectura tiene la BD un momento
    ya = {r for (r,) in con.execute("SELECT ruta_original FROM fotos WHERE origen = ?", (FUENTE,))}
    existen = [n for n in p.nombre_volumen if (VOLUMEN / n).exists()] if VOLUMEN.exists() else []
    p.loc[p.ruta_original_bd.isin(ya), "Accion"] = "YA DADA DE ALTA"
    columnas = ["Accion", "rama", "nombre_volumen", "tamano", "lado_mayor", "origen", "ruta_original", "nombre_nuevo"]
    p[columnas].sort_values(["Accion", "origen"]).to_excel(PLAN, index=False)
    print(p.groupby(["Accion", "rama"]).tamano.agg(["size", "sum"]).to_string())
    print(f"Plan: {PLAN}; en el volumen ya hay {len(existen)} con ese nombre")
    if not EJECUTAR_REAL:
        print("Plan en seco: EJECUTAR_REAL = False, no se copió ni dio de alta nada.")
        return
    if not onedrive_corriendo() or not VOLUMEN.exists():
        raise SystemExit("Falta OneDrive.exe o la red del ITESO (Y:).")
    resp = RUTA_BD.with_name(f"campuslab_volumen_respaldo_{date.today():%Y%m%d}_antes_sharepoint_f3.db")
    if not resp.exists():
        shutil.copy2(RUTA_BD, resp)
    print("Respaldo:", resp.name)
    hechas = 0
    for f in p[p.Accion == "ALTA"].itertuples():
        destino = VOLUMEN / f.nombre_volumen
        try:
            if not destino.exists():
                temporal = destino.with_suffix(destino.suffix + ".tmp")
                shutil.copyfile(larga(f.disco), temporal)
                temporal.replace(destino)
            if sha1(destino) != sha1(f.disco):
                raise OSError("la copia no coincide con el original")
        finally:
            liberar_espacio(Path(f.disco))
        con.execute("""INSERT INTO fotos (ruta_actual, ruta_original, tomada_en_iteso, estado, tamano_bytes, origen)
                       VALUES (?, ?, 1, 'pendiente', ?, ?)""",
                    (str(destino).replace("/", "\\"), f.ruta_original_bd, destino.stat().st_size, FUENTE))
        con.commit()  # fila por fila: otra herramienta puede estar usando la BD
        hechas += 1
    print(f"Copiadas y dadas de alta: {hechas:,}")


if __name__ == "__main__":
    main()
