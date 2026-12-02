# -*- coding: utf-8 -*-
"""Lleva al volumen los originales que todavía viven fuera (decisión de Remi y Maya, 1-dic: "van al volumen").

  A. Recorrido 2026 (ruta_actual RECORRIDO_2026\\...): las fotos de SW Maps que solo están en perso/recorrido_2026.
  B. Altas de Luis Ponciano (ruta_actual ONEDRIVE_LP\\...): solo están en su OneDrive personal.
  Para A y B: se copian a su carpeta de la Fototeca (misma regla que acomodar_fototeca.py) y cambia ruta_actual.
  C. Fotos de Luis que en el volumen eran una copia más ligera (tabla fotos_originales): el original de su OneDrive
     reemplaza a la copia ligera en la MISMA ruta de la Fototeca; la ligera se mueve a
     Y:\\Galería\\_duplicados_por_borrar\\Fototeca copias ligeras\\ (no se borra) y queda en fotos_rutas_previas.

Cada copia se verifica con SHA-1 (contra fotos_luis_ponciano.sha1 cuando existe). Después de leer un archivo de
OneDrive se pide "Liberar espacio" (attrib -P +U): la laptop no tiene lugar para 50 GB. Foto por foto, resumible.
Nunca mueve, renombra ni borra nada en OneDrive ni en perso/.

python originales_al_volumen.py          plan en seco: salida/fototeca/Plan_Originales.xlsx
python originales_al_volumen.py --real   copia (red del ITESO)
"""
import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path, PureWindowsPath

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from copias_consulta import GRUPO_TIPO, limpio  # noqa: E402

FOTOTECA = Path(r"Y:\Galería\Fototeca")
LIGERAS = Path(r"Y:\Galería\_duplicados_por_borrar\Fototeca copias ligeras")
PLAN = SALIDA / "fototeca" / "Plan_Originales.xlsx"


def sha1(p):
    h = hashlib.sha1()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def liberar(p):
    subprocess.run(["attrib", "-P", "+U", str(p)], capture_output=True)


def plan():
    cfg = cargar_config(obligatorio=True)
    base_lp, base_rec = Path(cfg["ruta_fotos_luis_ponciano"]), Path(cfg["ruta_fotos_recorrido"])
    con = sqlite3.connect(f"file:{RUTA_BD}?mode=ro", uri=True)
    f = pd.read_sql("""SELECT f.id, f.ruta_actual, f.ruta_original, f.tipo_sugerido, e.nombre_cientifico esp, a.nombre autor,
                              t.seccion, o.ruta_relativa original_lp, l.sha1 sha1_lp, l.bytes bytes_lp
                       FROM fotos f LEFT JOIN especies e ON e.id = f.especie_id LEFT JOIN autores a ON a.id = f.autor_id
                       LEFT JOIN especies_taxonomia t ON t.especie_id = f.especie_id
                       LEFT JOIN fotos_originales o ON o.foto_id = f.id AND o.fuente = 'onedrive_luis_ponciano'
                       LEFT JOIN fotos_luis_ponciano l ON l.ruta_relativa = o.ruta_relativa""", con)
    filas = []
    for x in f.itertuples():
        if x.ruta_actual.startswith(("RECORRIDO_2026", "ONEDRIVE_LP")):
            if x.ruta_actual.startswith("RECORRIDO_2026"):
                origen = base_rec / x.ruta_original.split("/", 1)[1]
                caso = "A recorrido"
            else:
                origen = base_lp / x.ruta_original.split("/", 1)[1]
                caso = "B alta Luis"
            if x.esp and x.seccion and x.seccion != "Sin grupo":
                carpeta, desc = f"{x.seccion}/{limpio(x.esp, 60)}", x.esp
            else:
                carpeta, desc = f"Sin identificar/{GRUPO_TIPO.get(x.tipo_sugerido, 'Sin grupo')}", PureWindowsPath(x.ruta_original).stem
            nombre = f"{x.id:05d} {limpio(desc, 44)} - {limpio(x.autor or 'Sin autor', 28)}{origen.suffix.lower()}"
            filas.append({"id": x.id, "caso": caso, "origen": str(origen), "destino": str(FOTOTECA.joinpath(*carpeta.split("/"), nombre)),
                          "sha1_esperado": x.sha1_lp, "bytes": x.bytes_lp})
        elif isinstance(x.original_lp, str) and x.ruta_actual.startswith(str(FOTOTECA)):
            filas.append({"id": x.id, "caso": "C original de Luis", "origen": str(base_lp / x.original_lp), "destino": x.ruta_actual,
                          "sha1_esperado": x.sha1_lp, "bytes": x.bytes_lp})
    p = pd.DataFrame(filas)
    p["original_repetido"] = p.duplicated("origen", keep="first")  # dos fotos del catálogo con el mismo original
    return p


def una(con, x):
    fila = con.execute("SELECT ruta_actual, tamano_bytes FROM fotos WHERE id = ?", (x.id,)).fetchone()
    if x.caso.startswith("C"):
        if fila[1] == x.bytes and os.path.exists(x.destino) and os.path.getsize(x.destino) == x.bytes:
            return "ya estaba"
        ligera = LIGERAS / PureWindowsPath(x.destino).name
        os.makedirs(LIGERAS, exist_ok=True)
        if os.path.exists(x.destino) and not ligera.exists():
            os.rename(x.destino, ligera)
        tmp = x.destino + ".tmp"
        shutil.copyfile(x.origen, tmp)
        liberar(x.origen)
        if x.sha1_esperado and sha1(tmp) != x.sha1_esperado:
            os.remove(tmp)
            os.rename(ligera, x.destino)
            return "SHA-1 distinto: se dejó la copia ligera"
        os.replace(tmp, x.destino)
        con.execute("UPDATE fotos SET tamano_bytes = ? WHERE id = ?", (os.path.getsize(x.destino), x.id))
        con.execute("INSERT OR IGNORE INTO fotos_rutas_previas (foto_id, ruta, motivo, registrada) VALUES (?, ?, ?, ?)",
                    (x.id, str(ligera), "copia ligera sustituida por el original de Luis", date.today().isoformat()))
    else:
        if fila[0] == x.destino:
            return "ya estaba"
        os.makedirs(os.path.dirname(x.destino), exist_ok=True)
        tmp = x.destino + ".tmp"
        shutil.copyfile(x.origen, tmp)
        if x.caso.startswith("B"):
            liberar(x.origen)
        if sha1(tmp) != (x.sha1_esperado or sha1(x.origen)):
            os.remove(tmp)
            return "SHA-1 distinto: no se copió"
        os.replace(tmp, x.destino)
        con.execute("UPDATE fotos SET ruta_actual = ?, tamano_bytes = ? WHERE id = ?", (x.destino, os.path.getsize(x.destino), x.id))
        con.execute("INSERT OR IGNORE INTO fotos_rutas_previas (foto_id, ruta, motivo, registrada) VALUES (?, ?, ?, ?)",
                    (x.id, fila[0], "original llevado al volumen", date.today().isoformat()))
    con.commit()
    return "copiada"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    p = plan()
    PLAN.parent.mkdir(parents=True, exist_ok=True)
    p.to_excel(PLAN, index=False)
    print(p.groupby("caso").agg(fotos=("id", "size"), GB=("bytes", lambda b: round(b.sum() / 1e9, 1))).to_string())
    print(f"Plan: {PLAN}")
    if "--real" not in sys.argv:
        print("Plan en seco: no se copió nada.")
        return
    con = sqlite3.connect(RUTA_BD, timeout=60)
    res = {}
    for n, x in enumerate(p.itertuples(), 1):
        try:
            r = una(con, x)
        except Exception as e:  # se anota y sigue: al volver a correr se reintenta
            r = f"ERROR {str(e)[:80]}"
        res[r] = res.get(r, 0) + 1
        if r.startswith(("ERROR", "SHA")):
            print(x.id, r, flush=True)
        if n % 50 == 0:
            print(f"  {n}/{len(p)} {res}", flush=True)
    print("Resultado:", res)


if __name__ == "__main__":
    main()
