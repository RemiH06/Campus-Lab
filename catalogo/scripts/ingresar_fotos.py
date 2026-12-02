# -*- coding: utf-8 -*-
"""Subir fotos nuevas en un solo paso: volumen, SharePoint, base de datos e índice (pedido de Remi, 1-dic).

Cómo se usa (para cualquier persona del equipo):
  1. En SharePoint, dentro de "00. Bandeja de entrada/Fotos nuevas", crea una carpeta para el lote, por ejemplo
     "2026-12-05 Aves Arboretum - Juan Gabriel", y pon ahí las fotos tal como salieron de la cámara o el celular.
  2. Corre  python ingresar_fotos.py  (dentro de la red del ITESO). La primera vez crea en el lote el archivo
     "datos del lote.xlsx" con una fila por foto. Llénalo: autor (obligatorio), especie si la sabes, lugar, si es del
     concurso (año) y título. Una fila con autor vacío toma el autor de la fila de arriba.
  3. Vuelve a correrlo: muestra el plan (qué foto va a dónde, cuáles están repetidas). Si está bien,
     python ingresar_fotos.py --real
  Por cada foto que no esté repetida: la da de alta en la tabla fotos (estado pendiente: la especie se confirma
  después en 8040), copia el original a su carpeta de Y:\\Galería\\Fototeca con su id al principio del nombre, deja
  su copia de 1024 px en la misma carpeta de "08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)" y, al
  final, regenera el índice de fotos. Nunca borra ni mueve nada de la bandeja: escribe "procesado.txt" en el lote.

Repetidas: mismo tamaño y mismo SHA-1 que una foto que ya está en la base (o en el mismo lote).
Necesita la red del ITESO (Y:) y OneDrive.exe corriendo.
"""
import hashlib
import os
import re
import shutil
import sqlite3
import sys
import unicodedata
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import pandas as pd
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from aplicar_reestructura_sharepoint import larga, onedrive_corriendo  # noqa: E402
from copias_consulta import LADO, CALIDAD, RAW, jpeg_de_raw, limpio  # noqa: E402

BANDEJA = "00. Bandeja de entrada/Fotos nuevas"
COPIAS = "08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)"
FOTOTECA = Path(r"Y:\Galería\Fototeca")
DATOS = "datos del lote.xlsx"
HECHO = "procesado.txt"
EXT = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".heic", ".webp"} | set(RAW)
COLUMNAS = ["archivo", "autor", "especie", "lugar", "concurso_anio", "titulo", "notas"]
LOG = SALIDA / "ingresos" / "log_ingresos.csv"


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def fecha_exif(p):
    try:
        with Image.open(p) as im:
            ex = im.getexif()
            v = ex.get_ifd(0x8769).get(36867) or ex.get(306)  # DateTimeOriginal, DateTime
            return datetime.strptime(v, "%Y:%m:%d %H:%M:%S").isoformat() if v else None
    except Exception:
        return None


def lotes(base):
    raiz = base / BANDEJA
    raiz.mkdir(parents=True, exist_ok=True)
    return [d for d in sorted(raiz.iterdir()) if d.is_dir() and not (d / HECHO).exists()]


def plantilla(lote):
    fotos = sorted(f.name for f in lote.iterdir() if f.suffix.lower() in EXT)
    pd.DataFrame({"archivo": fotos, **{c: "" for c in COLUMNAS[1:]}}).to_excel(lote / DATOS, index=False)
    print(f"  Creado {DATOS} con {len(fotos)} fotos: llénalo y vuelve a correr.")


def leer_datos(lote):
    d = pd.read_excel(lote / DATOS, dtype=str).fillna("")
    faltan = set(COLUMNAS) - set(d.columns)
    assert not faltan, f"{lote.name}: a '{DATOS}' le faltan columnas {faltan}"
    d["autor"] = d.autor.replace("", pd.NA).ffill().fillna("")
    return d


def plan_lote(con, lote, autores, especies, taxo, por_tamano):
    d = leer_datos(lote)
    filas, vistos = [], {}
    for x in d.itertuples():
        p = lote / x.archivo
        r = {"lote": lote.name, "archivo": x.archivo, "accion": "", "motivo": "", "autor": x.autor, "especie": x.especie}
        if not p.exists():
            r.update(accion="ERROR", motivo="el archivo no está en el lote")
        elif not x.autor:
            r.update(accion="ERROR", motivo="falta el autor")
        else:
            tam, h = p.stat().st_size, sha1(p)
            iguales = [fid for fid, ruta in por_tamano.get(tam, []) if os.path.exists(ruta) and sha1(ruta) == h]
            if iguales:
                r.update(accion="REPETIDA", motivo=f"igual a la foto {iguales[0]}")
            elif h in vistos:
                r.update(accion="REPETIDA", motivo=f"igual a {vistos[h]} del mismo lote")
            else:
                vistos[h] = x.archivo
                eid = especies.get(norm(x.especie)) if x.especie else None
                seccion = taxo.get(eid)
                if x.concurso_anio.strip():
                    carpeta = f"Concursos/{x.concurso_anio.strip()[:4]}/Original"
                elif eid and seccion and seccion != "Sin grupo":
                    carpeta = f"{seccion}/{limpio(x.especie, 60)}"
                else:
                    carpeta = "Sin identificar/Sin grupo"
                desc = x.titulo or x.especie or Path(x.archivo).stem
                r.update(accion="ALTA", carpeta=carpeta, descripcion=f"{limpio(desc, 44)} - {limpio(x.autor, 28)}", sha1=h, tamano=tam,
                         autor_id=autores.get(norm(x.autor)), especie_id=eid, lugar=x.lugar, concurso=x.concurso_anio.strip()[:4],
                         titulo=x.titulo, notas=x.notas, ruta_lote=str(p),
                         motivo=("autor nuevo; " if norm(x.autor) not in autores else "") + ("especie nueva; " if x.especie and not eid else ""))
        filas.append(r)
    return filas


def copia_consulta(origen, destino):
    datos = Path(origen).read_bytes()
    if Path(origen).suffix.lower() in RAW:
        datos = jpeg_de_raw(datos)
    with Image.open(BytesIO(datos)) as img:
        img.draft("RGB", (LADO * 2, LADO * 2))
        c = ImageOps.exif_transpose(img).convert("RGB")
    c.thumbnail((LADO, LADO), Image.LANCZOS)
    os.makedirs(larga(Path(destino).parent), exist_ok=True)
    c.save(larga(destino), "JPEG", quality=CALIDAD, optimize=True)


def dar_de_alta(con, r, sp):
    if r["autor_id"] is None:
        r["autor_id"] = con.execute("INSERT INTO autores (nombre, notas) VALUES (?, ?)", (r["autor"], f"alta por ingresar_fotos {date.today()}")).lastrowid
    if r["especie"] and r["especie_id"] is None:
        r["especie_id"] = con.execute("INSERT INTO especies (nombre_cientifico, sugerido_por) VALUES (?, 'ingresar_fotos')", (r["especie"],)).lastrowid
    fid = con.execute("""INSERT INTO fotos (ruta_actual, ruta_original, autor_id, especie_id, tomada_en_iteso, estado, tamano_bytes,
                                            fecha_alta, origen) VALUES ('', ?, ?, ?, 1, 'pendiente', ?, ?, 'ingresar_fotos')""",
                      (f"BANDEJA\\{r['lote']}\\{r['archivo']}", r["autor_id"], r["especie_id"], r["tamano"], date.today().isoformat())).lastrowid
    ext = Path(r["archivo"]).suffix.lower()
    nombre = f"{fid:05d} {r['descripcion']}"
    vol = FOTOTECA.joinpath(*r["carpeta"].split("/"), nombre + ext)
    os.makedirs(vol.parent, exist_ok=True)
    shutil.copy2(r["ruta_lote"], vol)
    assert sha1(vol) == r["sha1"], f"la copia de {r['archivo']} no coincide"
    con.execute("UPDATE fotos SET ruta_actual = ? WHERE id = ?", (str(vol), fid))
    if r["concurso"]:
        con.execute("INSERT INTO fotos_concurso (foto_id, edicion, version, autor, titulo, fuente) VALUES (?, ?, 'original', ?, ?, 'ingresar_fotos')",
                    (fid, int(r["concurso"]), r["autor"], r["titulo"] or None))
    con.commit()  # foto por foto: si se corta, lo ya dado de alta queda bien y se detecta como repetida al volver a correr
    try:
        copia_consulta(vol, sp / COPIAS / r["carpeta"] / f"{nombre}.jpg")
    except Exception as e:  # el original ya está a salvo; la copia se puede rehacer con copias_consulta.py
        r["motivo"] += f"sin copia de consulta: {str(e)[:60]}"
    r.update(foto_id=fid, ruta_volumen=str(vol), fecha_toma=fecha_exif(vol))
    return r


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    real = "--real" in sys.argv
    sp = Path(cargar_config(obligatorio=True)["ruta_sharepoint_sincronizado"])
    if not onedrive_corriendo():
        raise SystemExit("OneDrive.exe no está corriendo: ábrelo y vuelve a intentar.")
    if not os.path.isdir(r"Y:\Galería"):
        raise SystemExit("Sin acceso a Y:\\Galería: hay que estar en la red del ITESO.")
    con = sqlite3.connect(RUTA_BD, timeout=60)
    autores = {norm(n): i for i, n in con.execute("SELECT id, nombre FROM autores")}
    especies = {norm(n): i for i, n in con.execute("SELECT id, nombre_cientifico FROM especies")}
    taxo = dict(con.execute("SELECT especie_id, seccion FROM especies_taxonomia"))
    por_tamano = {}
    for fid, tam, ruta in con.execute("SELECT id, tamano_bytes, ruta_actual FROM fotos WHERE tamano_bytes IS NOT NULL"):
        por_tamano.setdefault(tam, []).append((fid, ruta))
    todas = []
    for lote in lotes(sp):
        print(f"Lote: {lote.name}")
        if not (lote / DATOS).exists():
            plantilla(lote)
            continue
        filas = plan_lote(con, lote, autores, especies, taxo, por_tamano)
        errores = [f for f in filas if f["accion"] == "ERROR"]
        for f in filas:
            print(f"  {f['accion']:9} {f['archivo']:40} {f.get('carpeta', '')}  {f['motivo']}")
        if errores:
            print(f"  {len(errores)} con error: corrige '{DATOS}' y vuelve a correr. No se subió nada de este lote.")
            continue
        if real:
            filas = [dar_de_alta(con, f, sp) if f["accion"] == "ALTA" else f for f in filas]
            (lote / HECHO).write_text(f"Procesado el {datetime.now():%Y-%m-%d %H:%M} por ingresar_fotos.py: "
                                      f"{sum(f['accion'] == 'ALTA' for f in filas)} fotos nuevas, "
                                      f"{sum(f['accion'] == 'REPETIDA' for f in filas)} repetidas.\n", encoding="utf-8")
        todas += filas
    if not todas:
        print("No hay lotes listos.")
        return
    if not real:
        print("Plan en seco: no se subió nada. Si está bien: python ingresar_fotos.py --real")
        return
    LOG.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(todas).drop(columns=["ruta_lote"], errors="ignore").to_csv(LOG, mode="a", header=not LOG.exists(), index=False, encoding="utf-8-sig")
    import indice_fototeca  # el índice se regenera completo con lo recién dado de alta
    f, esp = indice_fototeca.datos()
    indice_fototeca.escribir(f, esp)
    shutil.copy2(indice_fototeca.SALIDA_X, FOTOTECA / indice_fototeca.SALIDA_X.name)
    shutil.copy2(indice_fototeca.SALIDA_X, larga(sp / COPIAS / indice_fototeca.SALIDA_X.name))
    print(f"Listo. Log en {LOG}. Siguiente: confirmar especies en 8040 y, si hubo especies nuevas, correr taxonomia_especies.py --real.")


if __name__ == "__main__":
    main()
