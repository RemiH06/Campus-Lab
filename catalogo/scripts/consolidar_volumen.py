# -*- coding: utf-8 -*-
"""Deja el volumen con todas las fotos originales en Fotos_Unificadas, una sola vez cada una (pedido de Remi, 10-nov).

1. Sueltos: lo que sigue en Y:\\Galería\\FOTOS, ORQUIDEAS_GUIA y _revisar_manualmente, fuera del catálogo.
   REPETIDA    SHA-1 idéntico a una foto del catálogo → se mueve a cuarentena (Y:\\Galería\\_duplicados_por_borrar).
   PARECIDA    no es idéntica pero se parece a una del catálogo (dHash <= 3): reducción o recorte, la decide una persona.
   ALTA        foto que no está → se mueve a Fotos_Unificadas con la convención de nombre y se da de alta (pendiente).
   NO ES FOTO  documentos, zips, textos: se listan y no se tocan. Thumbs.db y desktop.ini van a cuarentena.
2. Repetidas dentro del catálogo: grupos de filas de fotos con el mismo archivo (SHA-1). Solo se listan, con la fila que
   conviene conservar (la que tiene más datos en otras tablas); fusionarlas es un paso aparte.

La cuarentena no borra nada: se vacía a mano cuando Remi lo diga. Las fotos del concurso Naturalista nunca se tratan
como repetidas de su versión con crédito: solo cuenta el SHA-1 idéntico (regla de Maya, 3-nov).

python consolidar_volumen.py            plan en seco: salida/f3/Plan_Consolidar_Volumen.xlsx (lee y hashea, no mueve).
Con EJECUTAR_REAL = True aplica el punto 1 (cuarentena y altas). Necesita la red del ITESO. Resumible.
"""
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import unicodedata
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from io import BytesIO
from pathlib import Path, PureWindowsPath

import pandas as pd
from PIL import Image

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from copias_consulta import RAW, jpeg_de_raw  # noqa: E402
from cruce_fotos_inat import dhash, distancias_hash  # noqa: E402
from plan_f3_imagenes import CACHE_VOLUMEN  # noqa: E402

Image.MAX_IMAGE_PIXELS = None  # fotos propias, algunas muy grandes
GALERIA = Path("Y:/Galería")
UNIFICADAS = GALERIA / "Fotos_Unificadas"
CUARENTENA = GALERIA / "_duplicados_por_borrar"
SUELTOS = ("FOTOS", "ORQUIDEAS_GUIA", "_revisar_manualmente")
PLAN = SALIDA / "f3" / "Plan_Consolidar_Volumen.xlsx"
CACHE = SALIDA / "f3" / "sha1_volumen.json"  # ruta → [tamaño, sha1]
IMAGEN = (".jpg", ".jpeg", ".png", ".tif", ".tiff", ".gif", ".bmp", ".heic") + RAW
SISTEMA = ("thumbs.db", "desktop.ini")
FUENTE = "volumen_sueltos"
# Autor por carpeta, solo donde se sabe (la carpeta ARBOLES_TODAS es de Luis, 28-oct)
AUTOR_CARPETA = {"ARBOLES_TODAS": 8, "Gerardo Elizondo": 5}
TABLAS_FOTO = ("partes_arbol_etiquetas", "fotos_destacadas", "fotos_originales", "identificaciones_revisadas",
               "fotos_concurso", "especimen_embeddings", "fotos_placa", "especimen_grupos_confirmados")


def leer_cache():
    return json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}


def sha1(ruta):
    h = hashlib.sha1()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1 << 20), b""):
            h.update(bloque)
    return h.hexdigest()


def hashear(rutas, cache):
    """SHA-1 solo de lo que hace falta; se guarda cada 100 para poder cortar y seguir."""
    faltan = [r for r in rutas if r not in cache or cache[r][0] != os.path.getsize(r)]
    print(f"SHA-1: {len(faltan):,} por leer", flush=True)
    with ThreadPoolExecutor(6) as hilos:
        for n, (r, h) in enumerate(hilos.map(lambda r: (r, sha1(r)), faltan), 1):
            cache[r] = [os.path.getsize(r), h]
            if n % 100 == 0 or n == len(faltan):
                CACHE.write_text(json.dumps(cache), encoding="utf-8")
                print(f"  {n:,}/{len(faltan):,}", flush=True)
    return cache


def dhash_archivo(ruta):
    try:
        datos = Path(ruta).read_bytes()
        if Path(ruta).suffix.lower() in RAW:
            datos = jpeg_de_raw(datos)
        with Image.open(BytesIO(datos)) as img:
            img.draft("RGB", (600, 600))
            return int(dhash(img))
    except Exception:  # dañada o sin vista previa: se queda en ALTA y se revisa en la herramienta
        return None


def nombre_nuevo(rama, ruta_original, ext):
    return f"{rama}-SINAUTOR-SINESP-{hashlib.sha1(ruta_original.encode()).hexdigest()[:6]}{ext}"


def plan_sueltos(con, cache):
    sueltos = []
    for base in SUELTOS:
        for actual, _, archivos in os.walk(GALERIA / base):
            sueltos += [os.path.join(actual, a) for a in archivos]
    catalogo = {r: t for r, t in con.execute("SELECT ruta_actual, tamano_bytes FROM fotos")
                if str(r).startswith("Y:") and os.path.exists(r)}
    imagenes = [s for s in sueltos if s.lower().endswith(IMAGEN)]
    # Solo se hashean los del catálogo que tienen el mismo tamaño que algún suelto: lo demás no puede ser idéntico
    tamanos = {os.path.getsize(s) for s in imagenes}
    candidatos = [r for r, t in catalogo.items() if t in tamanos]
    cache = hashear(imagenes + candidatos, cache)
    por_hash = {cache[r][1]: r for r in candidatos}

    vol = {r: int(h) for r, h in json.loads(CACHE_VOLUMEN.read_text(encoding="utf-8")).items()
           if h and "Fotos_Unificadas" in r}
    rutas_vol, hashes_vol = list(vol), list(vol.values())
    filas = []
    for s in sueltos:
        rel = s.replace("\\", "/").split("Galería/", 1)[1]
        fila = {"archivo": rel, "tamano": os.path.getsize(s)}
        nombre = os.path.basename(s).lower()
        if nombre in SISTEMA:
            fila["accion"] = "CUARENTENA (archivo del sistema)"
        elif not nombre.endswith(IMAGEN):
            fila["accion"] = "NO ES FOTO"
        elif cache[s][1] in por_hash:
            fila.update(accion="REPETIDA", igual_a=por_hash[cache[s][1]])
        else:
            fila["accion"] = "ALTA"
        filas.append(fila)
    p = pd.DataFrame(filas)
    # Repetidas entre los mismos sueltos: entra una sola, las demás a cuarentena
    p["sha1"] = [cache.get(str(GALERIA / a).replace("/", "\\"), cache.get(str(GALERIA / a), [0, None]))[1]
                 for a in p.archivo]
    alta = p.accion == "ALTA"
    dobles = alta & p.duplicated("sha1") & p.sha1.notna()
    p.loc[dobles, "accion"] = "REPETIDA (entre sueltos)"

    alta = p.accion == "ALTA"
    rutas_alta = [str(GALERIA / a) for a in p.archivo[alta]]
    with ThreadPoolExecutor(6) as hilos:
        hashes = list(hilos.map(dhash_archivo, rutas_alta))
    con_hash = [i for i, h in enumerate(hashes) if h is not None]
    if con_hash and hashes_vol:
        dist = distancias_hash([hashes[i] for i in con_hash], hashes_vol)
        for k, i in enumerate(con_hash):
            j = int(dist[k].argmin())
            if dist[k, j] <= 3:
                idx = p.index[alta][i]
                p.loc[idx, ["accion", "igual_a", "distancia"]] = ["PARECIDA", rutas_vol[j], int(dist[k, j])]

    def destino(a):
        partes = PureWindowsPath(a).parts
        carpeta = next((c for c in AUTOR_CARPETA if c in partes), None)
        rama = "EVENTOS" if "Concurso" in a else "AUTORES" if carpeta == "Gerardo Elizondo" else "ESPECIE"
        ext = os.path.splitext(a)[1].lower().replace(".jpeg", ".jpg")
        ruta_original = "Y:\\Galería\\" + a.replace("/", "\\")
        return nombre_nuevo(rama, ruta_original, ext), AUTOR_CARPETA.get(carpeta), ruta_original

    alta = p.accion == "ALTA"
    p.loc[alta, ["nombre_volumen", "autor_id", "ruta_original"]] = [destino(a) for a in p.archivo[alta]]
    return p, cache


def plan_repetidas(con, cache):
    filas = con.execute("SELECT id, ruta_actual, tamano_bytes FROM fotos WHERE ruta_actual LIKE 'Y:%'").fetchall()
    por_tam = defaultdict(list)
    for i, r, t in filas:
        por_tam[t].append((i, r))
    candidatos = [(i, r) for g in por_tam.values() if len(g) > 1 for i, r in g if os.path.exists(r)]
    cache = hashear([r for _, r in candidatos], cache)
    datos = defaultdict(int)
    for t in TABLAS_FOTO:
        for (i,) in con.execute(f"SELECT foto_id FROM {t}"):
            datos[i] += 1
    grupos = defaultdict(list)
    for i, r in candidatos:
        grupos[cache[r][1]].append(i)
    salida = []
    for h, ids in grupos.items():
        if len(ids) < 2:
            continue
        conservar = max(ids, key=lambda i: (datos[i], -i))
        salida += [{"grupo": h[:10], "foto_id": i, "datos_en_otras_tablas": datos[i],
                    "sugerencia": "CONSERVAR" if i == conservar else "FUSIONAR EN " + str(conservar)} for i in ids]
    return pd.DataFrame(salida), cache


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if not GALERIA.exists():
        raise SystemExit("Sin acceso a Y: (red del ITESO).")
    con = sqlite3.connect(RUTA_BD, timeout=60)
    cache = leer_cache()
    sueltos, cache = plan_sueltos(con, cache)
    repetidas, cache = plan_repetidas(con, cache)
    with pd.ExcelWriter(PLAN) as xl:
        sueltos.groupby("accion").tamano.agg(archivos="size", GB=lambda s: round(s.sum() / 1e9, 2)).to_excel(
            xl, sheet_name="Resumen")
        sueltos.drop(columns=["sha1"]).sort_values(["accion", "archivo"]).to_excel(xl, sheet_name="Sueltos",
                                                                                    index=False)
        repetidas.to_excel(xl, sheet_name="Repetidas en catalogo", index=False)
    print(sueltos.groupby("accion").tamano.agg(["size", "sum"]).to_string())
    n_grupos = repetidas.grupo.nunique() if len(repetidas) else 0
    print(f"Repetidas en el catálogo: {n_grupos} grupos, {len(repetidas) - n_grupos} filas de más")
    print(f"Plan: {PLAN}")
    if not EJECUTAR_REAL:
        print("Plan en seco: EJECUTAR_REAL = False, no se movió nada.")
        return

    resp = RUTA_BD.with_name(f"campuslab_volumen_respaldo_{date.today():%Y%m%d}_antes_consolidar.db")
    if not resp.exists():
        shutil.copy2(RUTA_BD, resp)
    for f in sueltos.itertuples():
        origen = GALERIA / f.archivo
        if not origen.exists():
            continue  # ya se movió en una corrida anterior
        if f.accion.startswith(("REPETIDA", "CUARENTENA")):
            destino = CUARENTENA / f.archivo
            destino.parent.mkdir(parents=True, exist_ok=True)
            os.replace(origen, destino)
        elif f.accion == "ALTA":
            destino = UNIFICADAS / f.nombre_volumen
            if destino.exists():
                raise SystemExit(f"Ya existe {destino}: revisar antes de seguir.")
            os.replace(origen, destino)
            con.execute("""INSERT INTO fotos (ruta_actual, ruta_original, autor_id, tomada_en_iteso, estado,
                           tamano_bytes, origen) VALUES (?, ?, ?, 1, 'pendiente', ?, ?)""",
                        (str(destino).replace("/", "\\"), f.ruta_original,
                         None if pd.isna(f.autor_id) else int(f.autor_id), f.tamano, FUENTE))
            con.commit()  # fila por fila: otra herramienta puede estar usando la BD
    print("Aplicado. La cuarentena está en", CUARENTENA)


if __name__ == "__main__":
    main()
