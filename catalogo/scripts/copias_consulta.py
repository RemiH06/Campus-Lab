# -*- coding: utf-8 -*-
"""Copias de consulta de 1024 px e índice de fotos para el equipo (F3, paso 1). Lo que viene de Plan_F3_Imagenes.xlsx
como YA EN VOLUMEN: el original se queda en el volumen, y en SharePoint va una copia por foto.

Carpetas (aprobadas por Remi, 4-nov), dentro de "08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)":
  Aves, Arboles, Orquideas, Suculentas, Flores, Insectos, Otros animales, Otras plantas: con especie confirmada, una
      carpeta por especie.
  Concursos/<año>/Original | Con credito: nunca se juntan (regla de Maya, 3-nov); el nombre lleva título y autor.
  Actividades/<evento>: fotos de eventos sin especie.
  Sin identificar/<grupo>: lo que no está confirmado. Sin catalogar: lo que no está en la tabla fotos.
La copia se regenera desde la BD: si cambia una especie, se vuelve a correr.

python copias_consulta.py             plan en seco: salida/f3/Plan_Copias_Consulta.xlsx. No genera nada.
python copias_consulta.py --generar   genera las copias en salida/f3/copias_consulta/ (no toca SharePoint). Resumible.
Con EJECUTAR_REAL = True, además copia las generadas y el índice a la carpeta sincronizada. Resumible.
"""
import hashlib
import os
import re
import shutil
import sqlite3
import sys
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path, PureWindowsPath

import pandas as pd
from PIL import Image, ImageOps

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.bd import resolver_ruta_legible  # noqa: E402
from comun.rutas import LISTAS, RUTA_BD, SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402

Image.MAX_IMAGE_PIXELS = None  # fotos propias del volumen, algunas muy grandes
PLAN_F3 = SALIDA / "Plan_F3_Imagenes.xlsx"
PLAN = SALIDA / "f3" / "Plan_Copias_Consulta.xlsx"
LOCAL = SALIDA / "f3" / "copias_consulta"
DESTINO = "08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)"
INDICE = "Indice de fotos.xlsx"
LADO, CALIDAD = 1024, 85
MAX_NOMBRE = 80  # regla del mapa del SharePoint
RAW = (".nef", ".cr2", ".cr3", ".dng", ".arw")
GRUPO_TIPO = {"pajaro": "Aves", "arbol": "Arboles", "orquidea": "Orquideas", "suculenta": "Suculentas", "flor": "Flores",
              "insecto": "Insectos", "otro_animal": "Otros animales", "otra_planta": "Otras plantas",
              "semilla": "Otras plantas"}


def limpio(t, maximo=MAX_NOMBRE):
    """Sin caracteres que SharePoint rechaza; NFC para que no choquen dos nombres iguales."""
    t = unicodedata.normalize("NFC", str(t))
    t = re.sub(r'[\\/:*?"<>|#%~&{}]|\s+', " ", t).strip(" .")
    return t[:maximo].rstrip(" .") or "Sin nombre"


def lista(nombre):
    return set(pd.read_csv(LISTAS / nombre, encoding="utf-8-sig").nombre_cientifico.dropna().str.strip())


def tipo_por_especie(fotos):
    """Si la foto no trae tipo, el más común de las otras fotos de su especie."""
    con_tipo = fotos[fotos.especie_id.notna() & fotos.tipo_sugerido.isin(GRUPO_TIPO)]
    return con_tipo.groupby("especie_id").tipo_sugerido.agg(lambda s: s.mode().iloc[0]).to_dict()


def destino(f, arboles, orquideas, flores, tipos):
    """Regresa (carpeta relativa, nombre sin extensión)."""
    marca = f"({int(f.id)})" if pd.notna(f.id) else f"({hashlib.sha1(f.foto_volumen.encode()).hexdigest()[:6]})"
    ruta = f.ruta_original if isinstance(f.ruta_original, str) else f.foto_volumen  # sin fila en fotos: NaN
    if pd.isna(f.id):
        concurso = re.search(r"Naturalista\s*(20\d\d)", ruta)
        stem = PureWindowsPath(ruta).stem
        carpeta = f"Concursos/{concurso[1]}/Sin ficha" if concurso else "Sin identificar/Sin catalogar"
        return carpeta, f"{limpio(stem, 60)} {marca}"
    if pd.notna(f.edicion):
        version = "Con credito" if f.version == "con_credito" else "Original"
        titulo = f.titulo if pd.notna(f.titulo) else PureWindowsPath(ruta).stem
        return f"Concursos/{int(f.edicion)}/{version}", f"{limpio(titulo, 40)} - {limpio(f.autor, 28)} {marca}"
    autor = limpio(f.autor, 28) if pd.notna(f.autor) else "Sin autor"
    tipo = f.tipo_sugerido if f.tipo_sugerido in GRUPO_TIPO else tipos.get(f.especie_id)
    if f.estado == "usable" and pd.notna(f.esp):
        if f.esp in orquideas:
            grupo = "Orquideas"
        elif f.esp in arboles or f.grupo == "arboles":
            grupo = "Arboles"
        elif f.esp in flores:
            grupo = "Flores"
        else:
            grupo = GRUPO_TIPO.get(tipo, "Otras plantas" if str(f.reino_sugerido).lower().startswith("plant") else None)
        if grupo:
            return f"{grupo}/{limpio(f.esp, 60)}", f"{limpio(f.esp, 44)} - {autor} {marca}"
    if "EVENTOS" in PureWindowsPath(f.ruta_actual).name.split("-")[0] and pd.isna(f.esp):
        partes = PureWindowsPath(ruta).parts
        evento = partes[partes.index("EVENTOS") + 1] if "EVENTOS" in partes[:-2] else "Otros"
        return f"Actividades/{limpio(evento, 50)}", f"{limpio(PureWindowsPath(ruta).stem, 40)} {marca}"
    return f"Sin identificar/{GRUPO_TIPO.get(tipo, 'Sin grupo')}", f"{limpio(PureWindowsPath(ruta).stem, 44)} - {autor} {marca}"


def construir_plan():
    i = pd.read_excel(PLAN_F3, sheet_name="Imagenes")
    v = i[i.accion_f3 == "YA EN VOLUMEN"].drop_duplicates("foto_volumen")[["foto_volumen", "ruta_original", "origen"]]
    v = v.rename(columns={"ruta_original": "ruta_sharepoint"})
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    fotos = pd.read_sql("""SELECT f.id, f.ruta_actual, f.ruta_original, f.estado, f.tipo_sugerido, f.reino_sugerido,
                                  f.especie_id, e.nombre_cientifico esp, e.grupo, a.nombre autor, k.edicion, k.version,
                                  k.titulo, k.autor autor_concurso
                           FROM fotos f LEFT JOIN especies e ON e.id = f.especie_id
                           LEFT JOIN autores a ON a.id = f.autor_id
                           LEFT JOIN fotos_concurso k ON k.foto_id = f.id""", con)
    fotos["autor"] = fotos.autor_concurso.fillna(fotos.autor)  # el nombre completo que dio cada participante
    tipos = tipo_por_especie(fotos)
    arboles, orquideas, flores = (lista(n) for n in
                                  ("Lista_Arboles_ITESO.csv", "Lista_Orquideas_ITESO.csv", "Lista_Flores_Primavera.csv"))
    p = v.merge(fotos, left_on="foto_volumen", right_on="ruta_actual", how="left")
    r = [destino(f, arboles, orquideas, flores, tipos) for f in p.itertuples()]
    p["carpeta"], p["nombre"] = zip(*r)
    p["copia"] = p.carpeta + "/" + p.nombre + ".jpg"
    assert p.copia.str.lower().is_unique, "dos fotos con la misma copia"
    return p


def jpeg_de_raw(datos):
    """El RAW de cámara trae un JPEG de vista previa: se usa el más grande, sin dependencia nueva."""
    mejor, inicio = b"", datos.find(b"\xff\xd8\xff")
    while inicio != -1:
        fin = datos.find(b"\xff\xd9", inicio)
        if fin == -1:
            break
        if fin - inicio > len(mejor):
            mejor = datos[inicio:fin + 2]
        inicio = datos.find(b"\xff\xd8\xff", fin)
    return mejor


def generar(f):
    salida = LOCAL / f.copia
    if salida.exists():
        return f.copia, ""
    origen = resolver_ruta_legible(f.foto_volumen)
    if origen is None:
        return f.copia, "sin acceso al original"
    try:
        datos = Path(origen).read_bytes()
        if Path(origen).suffix.lower() in RAW:
            datos = jpeg_de_raw(datos)
        with Image.open(BytesIO(datos)) as img:
            img.draft("RGB", (LADO * 2, LADO * 2))  # JPEG: decodifica reducido, mucho más rápido
            copia = ImageOps.exif_transpose(img).convert("RGB")
        copia.thumbnail((LADO, LADO), Image.LANCZOS)
        salida.parent.mkdir(parents=True, exist_ok=True)
        temporal = salida.with_suffix(".tmp")
        copia.save(temporal, "JPEG", quality=CALIDAD, optimize=True)
        temporal.replace(salida)
        return f.copia, ""
    except Exception as e:  # imagen dañada o RAW sin vista previa: queda anotada, la foto sigue en el volumen
        return f.copia, str(e)[:100]


def indice(p, errores):
    filas = p[~p.copia.isin(errores)].copy()
    filas["autor"] = filas.autor.fillna("Sin autor")
    filas = filas.rename(columns={"esp": "especie", "foto_volumen": "original_en_volumen", "edicion": "concurso"})
    columnas = ["copia", "especie", "autor", "titulo", "concurso", "version", "estado", "id", "original_en_volumen",
                "ruta_sharepoint"]
    filas[columnas].sort_values("copia").to_excel(LOCAL / INDICE, index=False)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = construir_plan()
    p["seccion"] = p.carpeta.str.split("/").str[0]
    resumen = p.groupby("seccion").agg(fotos=("copia", "size"), carpetas=("carpeta", "nunique")).reset_index()
    with pd.ExcelWriter(PLAN) as xl:
        resumen.to_excel(xl, sheet_name="Resumen", index=False)
        p[["copia", "estado", "esp", "autor", "titulo", "foto_volumen"]].to_excel(xl, sheet_name="Copias", index=False)
    print(resumen.to_string(index=False))
    print(f"Plan: {PLAN}")
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    largo = (len(str(sp)) + 1 + len(DESTINO) + 1 + p.copia.str.len()).max()
    print(f"Ruta más larga: {largo}")
    assert largo < 256, "rutas demasiado largas para OneDrive"

    if "--generar" in sys.argv or EJECUTAR_REAL:
        LOCAL.mkdir(parents=True, exist_ok=True)
        errores = {}
        with ThreadPoolExecutor(6) as hilos:
            for n, (copia, error) in enumerate(hilos.map(generar, p.itertuples()), 1):
                if error:
                    errores[copia] = error
                if n % 250 == 0 or n == len(p):
                    print(f"  {n:,}/{len(p):,}, {len(errores)} con error", flush=True)
        pd.Series(errores, name="error").to_csv(SALIDA / "f3" / "Errores_Copias.csv", encoding="utf-8-sig")
        indice(p, errores)
        peso = sum(f.stat().st_size for f in LOCAL.rglob("*.jpg"))
        print(f"Generadas: {len(p) - len(errores):,}, {peso / 1e9:.2f} GB, muestra en {LOCAL}")

    if not EJECUTAR_REAL:
        print("EJECUTAR_REAL = False: no se copió nada a SharePoint.")
        return
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo.")
    base = sp / DESTINO
    hechas = 0
    for f in sorted(LOCAL.rglob("*")):
        if f.is_file() and f.suffix != ".tmp":
            d = base / f.relative_to(LOCAL)
            os.makedirs(larga(d.parent), exist_ok=True)
            if not os.path.exists(larga(d)) or f.name == INDICE:
                shutil.copy2(f, larga(d))
                hechas += 1
    print(f"Copiados a SharePoint: {hechas:,}")


if __name__ == "__main__":
    main()
