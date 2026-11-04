# -*- coding: utf-8 -*-
"""Plan de la F3: qué hacer con cada imagen de "99. Por depurar". No copia ni borra nada.

Cada imagen cae en una de estas acciones (salida/Plan_F3_Imagenes.xlsx):
- YA EN VOLUMEN: mismo nombre y tamaño que un archivo del volumen. Queda solo su copia de 1024 px.
- CONCURSO: conservar: del concurso Naturalista y no está en el volumen. Nunca se descarta: la original y la versión
  con crédito son piezas distintas, y su autor y título no se pueden perder (Maya, 3-nov).
- VARIANTE: no está, pero se parece a una foto del volumen (dHash <= 3). Si pesa más que la del volumen, puede ser
  la mejor versión: se revisa antes de descartar.
- COPIAR AL VOLUMEN: foto original que no está (lado mayor >= 1600 px).
- REVISAR: imagen chica, sin foto parecida: gráfico, pieza de difusión o reducción. La decide una persona.
- VACIA: 0 bytes o no se pudo abrir.

python plan_f3_imagenes.py --hashes   lee las imágenes (red del ITESO): dHash de lo que falta, dHash del volumen y
                                      SHA-1 de una muestra de YA EN VOLUMEN. Resumible; lo leído de OneDrive se libera.
python plan_f3_imagenes.py            arma el Excel con los hashes que ya existan.
"""
import hashlib
import json
import os
import random
import shutil
import sqlite3
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path, PureWindowsPath

import pandas as pd
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402
from cruce_fotos_inat import CACHE_HASH, dhash, distancias_hash  # noqa: E402
from fotos_luis_ponciano import LIBRE_MINIMO, liberar_espacio  # noqa: E402

Image.MAX_IMAGE_PIXELS = None  # escaneos y mapas muy grandes de SharePoint, no es entrada de terceros
CARPETA = "99. Por depurar"
INDICE = SALIDA / "Indice_Por_Depurar.csv"
PLAN = SALIDA / "Plan_F3_Imagenes.xlsx"
TRABAJO = SALIDA / "f3"
CACHE_FALTAN = TRABAJO / "dhash_faltan.json"  # clave: nombre_nuevo → [dhash, ancho, alto] o None
CACHE_VOLUMEN = TRABAJO / "dhash_volumen.json"  # clave: ruta en el volumen → dhash
CACHE_MUESTRA = TRABAJO / "muestra_sha1.json"  # clave: nombre_nuevo → [ruta en volumen, ¿idéntico?]
RAIZ_VOLUMEN = ("Y:/Galería/FOTOS", "Y:/Galería/ORQUIDEAS_GUIA", "Y:/Galería/_revisar_manualmente")
UMBRAL_VARIANTE = 3
LADO_ORIGINAL = 1600
TAM_MUESTRA, TAM_MAXIMO_MUESTRA = 200, 80e6  # shortcut: sin los archivos enormes; ampliar si la muestra falla


def clave(t):
    return unicodedata.normalize("NFC", t).lower()


def guardar(ruta, datos):
    tmp = ruta.with_suffix(".tmp")
    tmp.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    tmp.replace(ruta)


def leer(ruta):
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def archivos_volumen():
    """(nombre original, tamaño) → ruta física hoy. El nombre de Fotos_Unificadas es otro: sale de staging_escaneo."""
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    unificadas = {e.name for e in os.scandir("Y:/Galería/Fotos_Unificadas")}
    mapa = {}
    for nombre, tam, ruta in con.execute("""SELECT s.nombre_archivo, s.tamano_bytes, f.ruta_actual FROM staging_escaneo s
                                            JOIN fotos f ON f.ruta_original = s.ruta_completa"""):
        if PureWindowsPath(ruta).name in unificadas:
            mapa[(clave(nombre), tam)] = ruta
    for base in RAIZ_VOLUMEN:
        for actual, _, archivos in os.walk(base):
            for a in archivos:
                ruta = os.path.join(actual, a)
                mapa.setdefault((clave(a), os.path.getsize(ruta)), ruta)
    return mapa


def cargar_imagenes(sp):
    en_disco = {clave(e.name): e for e in os.scandir(larga(sp / CARPETA))}
    d = pd.read_csv(INDICE, encoding="utf-8-sig")
    i = d[d.accion == "IMAGEN F3"].copy()
    i["disco"] = i.nombre_nuevo.map(lambda n: en_disco[clave(n)].path)
    i["tamano"] = i.nombre_nuevo.map(lambda n: en_disco[clave(n)].stat().st_size)
    i["original"] = i.ruta_original.map(lambda r: clave(r.rsplit("/", 1)[-1]))
    i["origen"] = i.ruta_original.str.split("/").str[:2].str.join("/")
    volumen = archivos_volumen()
    i["ruta_volumen"] = [volumen.get(k) for k in zip(i.original, i.tamano)]
    return i


def dhash_archivo(ruta):
    with Image.open(ruta) as img:
        ancho, alto = img.size
        img.draft("RGB", (600, 600))  # JPEG: decodifica reducido, mucho más rápido
        return str(dhash(img)), ancho, alto


def de_la_nube(ruta, trabajo):
    """Lee un archivo de OneDrive y lo vuelve a dejar solo en la nube."""
    if shutil.disk_usage("C:/").free < LIBRE_MINIMO:
        raise SystemExit("Queda poco disco: OneDrive no alcanzó a liberar. Volver a correr más tarde.")
    try:
        return trabajo(ruta)
    finally:
        liberar_espacio(Path(ruta))


def hashes_faltan(faltan):
    cache = leer(CACHE_FALTAN)
    pendientes = [f for f in faltan.itertuples() if f.nombre_nuevo not in cache]
    print(f"dHash de lo que falta: {len(pendientes):,} por leer", flush=True)

    def uno(f):
        try:
            return f.nombre_nuevo, de_la_nube(f.disco, dhash_archivo)
        except SystemExit:
            raise
        except Exception as e:  # imagen dañada o RAW que PIL no abre: queda para revisión
            return f.nombre_nuevo, None if "cannot identify" in str(e) else ["error", str(e)[:80]]

    with ThreadPoolExecutor(6) as hilos:
        for n, (nombre, r) in enumerate(hilos.map(uno, pendientes), 1):
            cache[nombre] = r
            if n % 50 == 0 or n == len(pendientes):
                guardar(CACHE_FALTAN, cache)
                print(f"  {n:,}/{len(pendientes):,}", flush=True)


def hashes_volumen(volumen):
    cfg = cargar_config(obligatorio=True)
    espejo = Path(cfg["ruta_espejo_local_fotos"])
    previos = leer(CACHE_HASH)  # dHash ya calculados por foto_id en cruce_fotos_inat.py
    cache = leer(CACHE_VOLUMEN)
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    for foto_id, ruta in con.execute("SELECT id, ruta_actual FROM fotos"):
        if str(foto_id) in previos:
            cache.setdefault(ruta, previos[str(foto_id)])
    pendientes = [r for r in volumen if r not in cache]
    print(f"dHash del volumen: {len(pendientes):,} por leer", flush=True)

    def uno(ruta):
        local = espejo / PureWindowsPath(ruta).name
        try:
            return ruta, dhash_archivo(local if local.exists() else ruta)[0]
        except Exception:  # video, RAW o documento: no entra en la comparación
            return ruta, None

    with ThreadPoolExecutor(6) as hilos:
        for n, (ruta, h) in enumerate(hilos.map(uno, pendientes), 1):
            cache[ruta] = h
            if n % 250 == 0 or n == len(pendientes):
                guardar(CACHE_VOLUMEN, cache)
                print(f"  {n:,}/{len(pendientes):,}", flush=True)


def muestra_sha1(en_volumen):
    cache = leer(CACHE_MUESTRA)
    candidatas = en_volumen[(en_volumen.tamano < TAM_MAXIMO_MUESTRA) & (en_volumen.tamano > 0)]
    # Por carpeta de origen: la coincidencia podría fallar justo en lo que no viene de Bases de datos/FOTOS
    sel = (candidatas.groupby("origen", group_keys=False)
           .apply(lambda g: g.sample(max(1, round(TAM_MUESTRA * len(g) / len(candidatas))), random_state=1)))
    pendientes = [f for f in sel.itertuples() if f.nombre_nuevo not in cache]
    print(f"Muestra SHA-1: {len(sel):,}, {len(pendientes):,} por leer", flush=True)
    sha = lambda p: hashlib.sha1(Path(p).read_bytes()).hexdigest()

    def uno(f):
        return f.nombre_nuevo, [f.ruta_volumen, de_la_nube(f.disco, sha) == sha(f.ruta_volumen)]

    with ThreadPoolExecutor(4) as hilos:
        for n, (nombre, r) in enumerate(hilos.map(uno, pendientes), 1):
            cache[nombre] = r
            if n % 20 == 0 or n == len(pendientes):
                guardar(CACHE_MUESTRA, cache)
                print(f"  {n:,}/{len(pendientes):,}", flush=True)


def clasificar(i):
    i = i.copy()
    i["concurso"] = i.ruta_original.str.contains("Naturalista", case=False)
    faltan = i[i.ruta_volumen.isna()].drop_duplicates(["original", "tamano"])
    cache = leer(CACHE_FALTAN)
    vol = {r: int(h) for r, h in leer(CACHE_VOLUMEN).items() if h}
    rutas_vol, hashes_vol = list(vol), list(vol.values())
    info = {}  # (original, tamaño) → (acción, foto parecida, distancia, lado mayor)
    con_hash = [f for f in faltan.itertuples() if cache.get(f.nombre_nuevo) and cache[f.nombre_nuevo][0] != "error"]
    dist = distancias_hash([int(cache[f.nombre_nuevo][0]) for f in con_hash], hashes_vol) if con_hash and vol else None
    for n, f in enumerate(con_hash):
        lado = max(cache[f.nombre_nuevo][1:3])
        j = int(dist[n].argmin()) if dist is not None else None
        d = int(dist[n, j]) if j is not None else None
        if d is not None and d <= UMBRAL_VARIANTE:
            info[(f.original, f.tamano)] = ("VARIANTE", rutas_vol[j], d, lado)
        else:
            info[(f.original, f.tamano)] = ("COPIAR AL VOLUMEN" if lado >= LADO_ORIGINAL else "REVISAR", None, None, lado)
    for f in faltan.itertuples():
        if (f.original, f.tamano) not in info:
            sin_leer = f.nombre_nuevo not in cache
            info[(f.original, f.tamano)] = ("SIN LEER" if sin_leer else "VACIA", None, None, None)

    def accion(f):
        if f.tamano == 0:
            return "VACIA", None, None, None
        if isinstance(f.ruta_volumen, str):
            return "YA EN VOLUMEN", f.ruta_volumen, None, None
        hallada = info[(f.original, f.tamano)]
        return ("CONCURSO: conservar", *hallada[1:]) if f.concurso else hallada

    r = [accion(f) for f in i.itertuples()]
    i["accion_f3"], i["foto_volumen"], i["distancia_dhash"], i["lado_mayor"] = zip(*r)
    i["repetida"] = i.duplicated(["original", "tamano"], keep="first")
    return i


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    TRABAJO.mkdir(exist_ok=True)
    i = cargar_imagenes(sp)
    if "--hashes" in sys.argv:
        hashes_faltan(i[i.ruta_volumen.isna() & (i.tamano > 0)].drop_duplicates(["original", "tamano"]))
        hashes_volumen(sorted({r for r in archivos_volumen().values()}))
        muestra_sha1(i[i.ruta_volumen.notna()])

    p = clasificar(i)
    assert len(p) == len(i)
    resumen = (p.groupby("accion_f3").agg(archivos=("tamano", "size"), sin_repetidas=("repetida", lambda s: (~s).sum()),
                                          GB=("tamano", lambda s: round(s.sum() / 1e9, 2))).reset_index())
    muestra = leer(CACHE_MUESTRA)
    malas = [k for k, v in muestra.items() if not v[1]]
    print(resumen.to_string(index=False))
    print(f"Muestra SHA-1: {len(muestra)} leídas, {len(malas)} distintas")
    columnas = ["accion_f3", "concurso", "repetida", "nombre_nuevo", "tamano", "lado_mayor", "origen", "ruta_original",
                "foto_volumen", "distancia_dhash"]
    with pd.ExcelWriter(PLAN) as xl:
        resumen.to_excel(xl, sheet_name="Resumen", index=False)
        p[columnas].sort_values(["accion_f3", "origen", "nombre_nuevo"]).to_excel(xl, sheet_name="Imagenes", index=False)
        pd.DataFrame({"nombre_nuevo": malas}).to_excel(xl, sheet_name="Muestra distinta", index=False)
    print(f"Plan: {PLAN}")


if __name__ == "__main__":
    main()
