# -*- coding: utf-8 -*-
"""Acomoda los originales del volumen como la Fototeca de SharePoint (pedido de Remi, 1-dic): hoy viven todos planos en
Y:\\Galería\\Fotos_Unificadas y parecen un volcado.

Destino: Y:\\Galería\\Fototeca\\<carpeta>\\<id> <descripción>.<ext>, con la MISMA carpeta que su copia de 1024 px en
SharePoint ("08. Fototeca y Derechos de Autor/Copias de consulta (1024 px)"), decidida por destino() de copias_consulta.py:
  Aves | Arboles | Orquideas | Suculentas | Flores | Insectos | Otros animales | Otras plantas / <especie>
  Concursos/<año>/Original | Con credito      (regla de Maya: nunca se juntan)
  Actividades/<evento>      Sin identificar/<grupo>
  más Audiovisuales/ y Documentos/ para lo que no es foto (tabla archivos_no_procesables).
El nombre empieza con el id de la tabla fotos (5 dígitos): se busca igual en el volumen, en SharePoint y en el Excel.

Mover dentro del volumen es renombrar: no ocupa espacio ni copia nada. Por cada foto, en este orden: renombra el
archivo, actualiza fotos.ruta_actual, guarda la ruta vieja en fotos_rutas_previas y renombrados_fisicos, y renombra su
copia del espejo local (resolver_ruta_legible la busca por nombre). Se comitea foto por foto: resumible.
Solo mueve lo que está en Fotos_Unificadas; RECORRIDO_2026 y ONEDRIVE_LP (originales fuera del volumen) van aparte.

python acomodar_fototeca.py            plan en seco: salida/fototeca/Plan_Fototeca.xlsx
python acomodar_fototeca.py --real     respaldo de la BD y mueve (pide la red del ITESO)
python acomodar_fototeca.py --revertir regresa cada archivo a su ruta anterior (usa renombrados_fisicos)
"""
import os
import re
import sqlite3
import sys
from datetime import datetime
from pathlib import Path, PureWindowsPath

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from copias_consulta import destino, limpio, lista, tipo_por_especie  # noqa: E402

RAIZ = r"Y:\Galería\Fototeca"
PLAN = SALIDA / "fototeca" / "Plan_Fototeca.xlsx"
MOTIVO = "acomodo Fototeca 1-dic"
APARTE = {"audiovisual": "Audiovisuales", "documento": "Documentos"}


def fotos():
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    f = pd.read_sql("""SELECT f.id, f.ruta_actual, f.ruta_original, f.estado, f.tipo_sugerido, f.reino_sugerido, f.especie_id,
                              e.nombre_cientifico esp, e.grupo, a.nombre autor, k.edicion, k.version, k.titulo,
                              k.autor autor_concurso, n.categoria no_foto
                       FROM fotos f LEFT JOIN especies e ON e.id = f.especie_id
                       LEFT JOIN autores a ON a.id = f.autor_id
                       LEFT JOIN fotos_concurso k ON k.foto_id = f.id
                       LEFT JOIN archivos_no_procesables n ON n.foto_id = f.id""", con)
    f["autor"] = f.autor_concurso.fillna(f.autor)
    f["foto_volumen"] = f.ruta_actual
    return f


def plan():
    f = fotos()
    tipos = tipo_por_especie(f)
    arboles, orquideas, flores = (lista(n) for n in ("Lista_Arboles_ITESO.csv", "Lista_Orquideas_ITESO.csv", "Lista_Flores_Primavera.csv"))
    f = f[f.ruta_actual.str.contains(r"\\Fotos_Unificadas\\", regex=True)].copy()
    filas = []
    for x in f.itertuples():
        carpeta, nombre = destino(x, arboles, orquideas, flores, tipos)
        nombre = re.sub(r"\s*\(\d+\)$", "", nombre)  # destino() pone el id al final; aquí va al principio
        if x.no_foto in APARTE:
            carpeta = APARTE[x.no_foto]
        ext = PureWindowsPath(x.ruta_actual).suffix.lower()
        nueva = f"{RAIZ}\\{carpeta.replace('/', chr(92))}\\{x.id:05d} {limpio(nombre, 70)}{ext}"
        filas.append({"id": x.id, "carpeta": carpeta, "ruta_actual": x.ruta_actual, "ruta_nueva": nueva,
                      "estado": x.estado, "especie": x.esp, "especie_id": x.especie_id, "autor": x.autor})
    p = pd.DataFrame(filas)
    # Una especie, una carpeta: destino() decide por el tipo de cada foto y partía especies (Stanhopea radiosa quedaba en
    # Insectos, Orquideas y Otros animales). La sección sale de especies_taxonomia (taxonomia_especies.py): colección del
    # sitio si está publicada, si no por clase y familia.
    secciones = ("Aves", "Arboles", "Orquideas", "Suculentas", "Flores", "Insectos", "Otros animales", "Otras plantas")
    p["seccion"] = p.carpeta.str.split("/").str[0]
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    tax = dict(con.execute("SELECT especie_id, seccion FROM especies_taxonomia WHERE seccion != 'Sin grupo'"))
    con_esp = p.especie.notna() & p.seccion.isin(secciones) & p.especie_id.isin(list(tax))
    for i in p.index[con_esp]:
        p.at[i, "carpeta"] = f"{tax[p.at[i, 'especie_id']]}/{limpio(p.at[i, 'especie'], 60)}"
        p.at[i, "ruta_nueva"] = str(PureWindowsPath(RAIZ, *p.at[i, "carpeta"].split("/"), PureWindowsPath(p.at[i, "ruta_nueva"]).name))
    p = p.drop(columns="seccion")
    assert p.ruta_nueva.str.lower().is_unique, "dos fotos con el mismo destino"
    return p


def mover(p):
    cfg = cargar_config()
    espejo = Path(cfg["ruta_espejo_local_fotos"]) if cfg.get("ruta_espejo_local_fotos") else None
    con = sqlite3.connect(RUTA_BD, timeout=60)
    hoy = datetime.now().isoformat(timespec="seconds")
    hechas = ya = faltan = 0
    for n, x in enumerate(p.itertuples(), 1):
        actual = con.execute("SELECT ruta_actual FROM fotos WHERE id = ?", (x.id,)).fetchone()[0]
        if actual == x.ruta_nueva:
            ya += 1
            continue
        if not os.path.exists(x.ruta_actual):
            if os.path.exists(x.ruta_nueva):  # se movió y se cortó antes de guardar en la BD
                pass
            else:
                faltan += 1
                print("NO EXISTE:", x.id, x.ruta_actual)
                continue
        else:
            os.makedirs(os.path.dirname(x.ruta_nueva), exist_ok=True)
            assert not os.path.exists(x.ruta_nueva), x.ruta_nueva
            os.rename(x.ruta_actual, x.ruta_nueva)
        con.execute("UPDATE fotos SET ruta_actual = ? WHERE id = ?", (x.ruta_nueva, x.id))
        con.execute("INSERT OR IGNORE INTO fotos_rutas_previas (foto_id, ruta, motivo, registrada) VALUES (?, ?, ?, ?)",
                    (x.id, x.ruta_actual, MOTIVO, hoy[:10]))
        con.execute("INSERT INTO renombrados_fisicos (foto_id, ruta_anterior, ruta_nueva, fecha) VALUES (?, ?, ?, ?)",
                    (x.id, x.ruta_actual, x.ruta_nueva, hoy))
        con.commit()
        if espejo:
            viejo, nuevo = espejo / PureWindowsPath(x.ruta_actual).name, espejo / PureWindowsPath(x.ruta_nueva).name
            if viejo.exists() and not nuevo.exists():
                viejo.rename(nuevo)
        hechas += 1
        if n % 250 == 0:
            print(f"  {n:,}/{len(p):,}", flush=True)
    print(f"Movidas: {hechas:,}; ya estaban: {ya:,}; sin archivo: {faltan:,}")


def revertir():
    con = sqlite3.connect(RUTA_BD, timeout=60)
    espejo = Path(cargar_config()["ruta_espejo_local_fotos"])
    filas = con.execute("SELECT id, foto_id, ruta_anterior, ruta_nueva FROM renombrados_fisicos WHERE ruta_nueva LIKE ? ORDER BY id DESC",
                        (RAIZ + "%",)).fetchall()
    for rid, fid, antes, ahora in filas:
        if con.execute("SELECT ruta_actual FROM fotos WHERE id = ?", (fid,)).fetchone()[0] != ahora:
            continue
        if os.path.exists(ahora) and not os.path.exists(antes):
            os.rename(ahora, antes)
        con.execute("UPDATE fotos SET ruta_actual = ? WHERE id = ?", (antes, fid))
        con.commit()
        nuevo, viejo = espejo / PureWindowsPath(ahora).name, espejo / PureWindowsPath(antes).name
        if nuevo.exists() and not viejo.exists():
            nuevo.rename(viejo)
    print(f"Revertidas: {len(filas):,}")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    if "--revertir" in sys.argv:
        return revertir()
    p = plan()
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    p["seccion"] = p.carpeta.str.split("/").str[0]
    resumen = p.groupby("seccion").agg(fotos=("id", "size"), carpetas=("carpeta", "nunique")).reset_index()
    with pd.ExcelWriter(PLAN) as xl:
        resumen.to_excel(xl, sheet_name="Resumen", index=False)
        p.drop(columns="seccion").to_excel(xl, sheet_name="Movimientos", index=False)
    print(resumen.to_string(index=False))
    print(f"Total: {len(p):,}. Ruta más larga: {p.ruta_nueva.str.len().max()}. Plan: {PLAN}")
    if "--real" not in sys.argv:
        print("Plan en seco: no se movió nada.")
        return
    if not os.path.isdir(r"Y:\Galería"):
        raise SystemExit("Sin acceso a Y:\\ (red del ITESO).")
    respaldo = Path(RUTA_BD).with_name(f"campuslab_volumen_respaldo_{datetime.now():%Y%m%d}_antes_fototeca.db")
    if not respaldo.exists():
        sqlite3.connect(RUTA_BD).execute(f"VACUUM INTO '{respaldo}'")
    mover(p)


if __name__ == "__main__":
    main()
