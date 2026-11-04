# -*- coding: utf-8 -*-
"""Borra de "99. Por depurar" las copias POR BORRAR, solo las que siguen respaldadas y Remi no marcó CONSERVAR.

Antes de borrar comprueba, sin descargar nada, que cada archivo tenga respaldo fuera de los POR BORRAR:
- GEMELA: un archivo con mismo nombre y tamaño en 01-11, o en las imágenes de F3. El nombre se compara sin el sufijo
  entre paréntesis que le pudo poner la F1, como " (oct-2026)".
- DECLARADA: la ruta que dice el motivo existe en 01-11.
- TEXTO: .docx con el mismo texto que uno de igual nombre en 01-11 (SharePoint reescribe los Office y cambia el tamaño).
- DECISION: no se espera gemela (versión anterior, fuente de terceros, vacío): se decidió en el plan.
- REVISAR: el motivo dice que es copia, pero no apareció el original. Nunca se borra.

salida/Revision_POR_BORRAR.xlsx trae una fila por archivo: escribir CONSERVAR en la columna "decision" para salvarlo.
Volver a correr no pisa lo que ya se marcó. El permiso es el de la F2 (solo para esta reestructura).
Uso: python borrar_por_depurar.py   (plan en seco; cambiar EJECUTAR_REAL a True después de revisarlo). Resumible.
"""
import os
import re
import sys
import unicodedata
import zipfile
from datetime import datetime
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import existe, larga, onedrive_corriendo  # noqa: E402
from fotos_luis_ponciano import liberar_espacio  # noqa: E402

CARPETA = "99. Por depurar"
ESTRUCTURA = re.compile(r"^(0\d|1[01])\. ")
INDICE = SALIDA / "Indice_Por_Depurar.csv"
REVISION = SALIDA / "Revision_POR_BORRAR.xlsx"
LOG = SALIDA / "Log_Borrado_Por_Depurar.csv"
# Motivos que afirman que el contenido sigue en otro lado; todo lo demás es una decisión ya tomada en el plan
ES_COPIA = re.compile(r"idéntic|mismo texto|duplicado|copia de", re.I)
DECLARADA = re.compile(r"(?:idéntic[oa]s? a|mismo texto a) (.+?)\)?$")


def clave(t):
    return re.sub(r" \([^)]*\)(?=\.[^.]+$)", "", unicodedata.normalize("NFC", t).lower())


def texto_docx(ruta):
    with zipfile.ZipFile(ruta) as z:
        xml = z.read("word/document.xml").decode("utf-8", "ignore")
    return re.sub(r"\s+", " ", " ".join(re.findall(r"<w:t[^>]*>([^<]*)", xml))).strip()


def mismo_texto(ruta, candidatas):
    """Leer un archivo de OneDrive lo descarga: se libera al terminar."""
    try:
        texto = texto_docx(ruta)
        for c in candidatas:
            otro = texto_docx(c)
            liberar_espacio(Path(c))
            if texto and texto == otro:
                return True
    except (OSError, KeyError, zipfile.BadZipFile):
        pass  # no se pudo comparar: se queda en REVISAR
    finally:
        liberar_espacio(Path(ruta))
    return False


def recorrer(raiz):
    for actual, _, archivos in os.walk(larga(raiz)):
        for a in archivos:
            yield actual, a


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")

    # Los tamaños salen de los metadatos: no bajan los archivos que están solo en la nube
    gemelas, rutas, por_nombre = set(), set(), {}
    for carpeta in os.listdir(larga(sp)):
        if ESTRUCTURA.match(carpeta):
            for actual, a in recorrer(sp / carpeta):
                gemelas.add((clave(a), os.path.getsize(os.path.join(actual, a))))
                por_nombre.setdefault(clave(a), []).append(os.path.join(actual, a))
                rutas.add(clave(os.path.join(actual, a).split(str(sp) + os.sep, 1)[1].replace(os.sep, "/")))
    # El nombre exacto, no clave(): en esta carpeta el sufijo es justo lo que distingue a los repetidos
    en_disco = {unicodedata.normalize("NFC", e.name).lower(): e for e in os.scandir(larga(sp / CARPETA))}

    d = pd.read_csv(INDICE, encoding="utf-8-sig")
    entrada = lambda n: en_disco.get(unicodedata.normalize("NFC", n).lower())
    tamano = lambda n: entrada(n).stat().st_size if entrada(n) else None
    d["tamano"] = d.nombre_nuevo.map(tamano)
    d["original"] = d.ruta_original.map(lambda r: clave(r.rsplit("/", 1)[-1]))
    f3 = d[d.accion == "IMAGEN F3"]
    gemelas |= set(zip(f3.original, f3.tamano))

    b = d[d.accion == "POR BORRAR"].copy()

    def respaldo(fila):
        if pd.isna(fila.tamano):
            return "YA NO ESTA"
        if (fila.original, fila.tamano) in gemelas:
            return "GEMELA"
        declarada = DECLARADA.search(str(fila.motivo))
        if declarada and clave(declarada.group(1)) in rutas:
            return "DECLARADA"
        if not ES_COPIA.search(str(fila.motivo)):
            return "DECISION"
        candidatas = por_nombre.get(fila.original, []) if fila.original.endswith(".docx") else []
        return "TEXTO" if candidatas and mismo_texto(entrada(fila.nombre_nuevo).path, candidatas) else "REVISAR"

    b["respaldo"] = b.apply(respaldo, axis=1)
    b["decision"] = ""
    if REVISION.exists():  # conservar lo que Remi ya marcó
        previo = pd.read_excel(REVISION).set_index("nombre_nuevo")["decision"].dropna()
        b["decision"] = b.nombre_nuevo.map(previo).fillna("")
    columnas = ["respaldo", "decision", "nombre_nuevo", "tamano", "ruta_original", "motivo"]
    b[columnas].sort_values(["respaldo", "ruta_original"]).to_excel(REVISION, index=False)

    print(f"POR BORRAR: {len(b):,}, {b.tamano.sum() / 1e9:.1f} GB")
    print(b.groupby("respaldo").tamano.agg(["size", "sum"]).to_string())
    print(f"Revisión: {REVISION}")

    conservar = b.decision.astype(str).str.strip().str.upper() == "CONSERVAR"
    borrables = b[b.respaldo.isin(["GEMELA", "DECLARADA", "TEXTO", "DECISION"]) & ~conservar]
    print(f"Se borrarían {len(borrables):,}; se quedan {conservar.sum():,} marcados y "
          f"{(b.respaldo == 'REVISAR').sum():,} sin original.")
    if not EJECUTAR_REAL:
        print("Plan en seco: EJECUTAR_REAL = False, no se borró nada.")
        return

    for fila in borrables.itertuples():
        ruta = entrada(fila.nombre_nuevo).path
        if not existe(ruta):
            continue
        os.remove(ruta)
        with open(LOG, "a", encoding="utf-8") as log:
            log.write(f"{datetime.now().isoformat(timespec='seconds')},{fila.nombre_nuevo!r},{fila.motivo!r}\n")
    print("Listo: revisar la Papelera de reciclaje de SharePoint antes de vaciarla.")


if __name__ == "__main__":
    main()
