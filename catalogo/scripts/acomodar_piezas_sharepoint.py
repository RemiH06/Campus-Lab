# -*- coding: utf-8 -*-
"""Saca de "99. Por depurar" las piezas que no van al volumen (NO ALTA en Plan_Alta_SharePoint_F3.xlsx) y las deja en
su carpeta de 01-11: ilustraciones del libro, logos y las fotos del proyecto de barro de Santiago Ornelas.

Si en el destino ya hay un archivo idéntico (SHA-1), la pieza no se mueve: queda en 99 y se borra con lo demás.
Si hay otro distinto con el mismo nombre, se le agrega la marca de 99 al nombre. Mismo permiso que la F2.

Uso: python acomodar_piezas_sharepoint.py   (plan en seco: salida/f3/Plan_Piezas_SharePoint.xlsx)
     cambiar EJECUTAR_REAL a True después de revisarlo. Resumible.
"""
import hashlib
import os
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402

PLAN_ALTA = SALIDA / "f3" / "Plan_Alta_SharePoint_F3.xlsx"
PLAN = SALIDA / "f3" / "Plan_Piezas_SharePoint.xlsx"
LIBRO = "04. Produccion de Informacion/Libro Aves de casa/Ilustracion"
DESTINOS = [  # (patrón en la ruta original, carpeta destino)
    (r"/Ilustraci[oó]n/Ariadna Tob[oó]n/", f"{LIBRO}/Ariadna Tobón/Avances"),
    (r"/Ilustraci[oó]n/Carmen Cornejo y Balamoc/Bocetos finales/", f"{LIBRO}/Carmen Cornejo y Balamoc/Bocetos finales"),
    (r"/Ilustraci[oó]n/Carmen Cornejo y Balamoc/", f"{LIBRO}/Carmen Cornejo y Balamoc"),
    (r"/Logo Campus Lab/", "06. Comunicacion y Difusion/Identidad grafica/Logos/Propuestas del logo Campus Lab"),
    (r"/Barro/", "10. Becarios y Equipo/Proyectos de becarios/Santiago Ornelas - Barro"),
]


def nfc(t):
    return unicodedata.normalize("NFC", t)


def sha1(ruta):
    with open(larga(ruta), "rb") as f:
        return hashlib.sha1(f.read()).hexdigest()


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    p = pd.read_excel(PLAN_ALTA)
    p = p[p.Accion.str.startswith("NO ALTA")].copy()
    en_99 = {nfc(e.name).lower(): e.path for e in os.scandir(larga(sp / "99. Por depurar"))}
    filas = []
    for f in p.itertuples():
        carpeta = next(d for patron, d in DESTINOS if re.search(patron, f.ruta_original, re.I))
        origen = en_99.get(nfc(f.nombre_nuevo).lower())
        nombre = f.ruta_original.rsplit("/", 1)[-1]
        destino = sp / carpeta / nombre
        if origen is None:
            accion = "YA MOVIDA"
        elif os.path.exists(larga(destino)):
            if sha1(destino) == sha1(origen):
                accion = "YA EXISTE IGUAL (se queda en 99)"
            else:
                destino = destino.with_name(Path(f.nombre_nuevo).name)  # el de 99 ya trae marca única
                accion = "MOVER (otro nombre: ya hay uno distinto)"
        else:
            accion = "MOVER"
        filas.append({"accion": accion, "destino": f"{carpeta}/{destino.name}", "ruta_original": f.ruta_original,
                      "ruta_disco": origen, "ruta_nueva": destino})
    plan = pd.DataFrame(filas)
    largo = max(len(str(d)) for d in plan.ruta_nueva)
    assert largo < 256, f"ruta de {largo} caracteres"
    plan.drop(columns=["ruta_disco", "ruta_nueva"]).to_excel(PLAN, index=False)
    print(plan.accion.value_counts().to_string(), f"\nRuta más larga: {largo}\nPlan: {PLAN}")
    if not EJECUTAR_REAL:
        print("Plan en seco: EJECUTAR_REAL = False, no se movió nada.")
        return
    for f in plan[plan.accion.str.startswith("MOVER")].itertuples():
        os.makedirs(larga(f.ruta_nueva.parent), exist_ok=True)
        os.rename(f.ruta_disco, larga(f.ruta_nueva))
    print("Movidas:", plan.accion.str.startswith("MOVER").sum())


if __name__ == "__main__":
    main()
