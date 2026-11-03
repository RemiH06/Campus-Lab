# -*- coding: utf-8 -*-
"""Alta en la BD de las fotos del recorrido de inventario 2026 (SW Maps), con autoría de Remi (LRH).

Entrada por salida de campo (una carpeta por fecha en config ruta_fotos_recorrido):
  <fecha>/extraido/<Proyecto>_PHOTOS.csv + Media/   (export ZIP de SW Maps: hora y GPS por foto)
  salida/inventario_arboles/recorrido_2026/marcas.jsonl   (hojas de campo, bajado con hojas_campo/respaldo.sh)

Liga cada foto con la placa marcada en las hojas de campo: entre las marcadas de 3 min antes a 8 min después de
la foto, la más cercana en el espacio, si está a <= MAX_M metros de su coordenada del ArcGIS. La liga es
INEQUIVOCA si además el árbol del ArcGIS más cercano a la foto es esa placa; si hay otro más cerca, AMBIGUA.

Acciones del plan:
  CONFIRMAR   liga inequívoca: foto usable con la especie del inventario (Remi confirmó en campo que está y es
              esa especie); fila en identificaciones_revisadas. Crea la especie si no existe (CREAR ESPECIE).
  PENDIENTE   liga ambigua, sin marca o placa en PENDIENTES: foto pendiente, sin especie.
Todas: fila en fotos (autor Lambda Remiel Heredia, LRH, origen recorrido_2026, ruta_actual RECORRIDO_2026\\<convención>),
fotos_originales (ruta relativa a ruta_fotos_recorrido) y fotos_placa (placa, distancia, liga). La foto se copia
al espejo local con el nombre de la convención para que la abran las herramientas (resolver_ruta_legible).

Uso: python alta_recorrido_2026.py 2026-11-03   (plan en seco: salida/inventario_arboles/recorrido_2026/Plan_Alta_<fecha>.xlsx)
     cambiar EJECUTAR_REAL a True después de revisar el plan, y volver a correr (resumible, no duplica).
"""
import csv
import hashlib
import json
import math
import shutil
import sqlite3
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402

AUTOR = "Lambda Remiel Heredia"
INICIALES = "LRH"
FUENTE = "recorrido_2026"
PREFIJO = "RECORRIDO_2026"
MAX_M = 10
VENTANA = (timedelta(minutes=-3), timedelta(minutes=8))  # marca menos foto
CST = timezone(timedelta(hours=-6))
# Placas con duda abierta: sus fotos no se confirman (1898: letrero del Arboretum dice P. douglasiana, 3-nov)
PENDIENTES = {"1898": "letrero del Arboretum dice Pinus douglasiana; inventario dice P. devoniana"}
INVENTARIO = SALIDA / "inventario_arboles"
DATOS = INVENTARIO / "hojas_campo" / "datos_campo.json"
MARCAS = INVENTARIO / "recorrido_2026" / "marcas.jsonl"

M, COS = 111320, math.cos(math.radians(20.607))


def distancia(la1, lo1, la2, lo2):
    return math.hypot((la1 - la2) * M, (lo1 - lo2) * M * COS)


def binomio(s):
    return " ".join((s or "").replace("×", " ").split()[:2]).lower()


def marcas_vigentes():
    ultima = {}
    for linea in MARCAS.read_text(encoding="utf-8").splitlines():
        m = json.loads(linea)
        if m["placa"] not in ultima or m["ts"] >= ultima[m["placa"]]["ts"]:
            ultima[m["placa"]] = m
    return [m for m in ultima.values() if m["estado"] != "borrar"]


def nombre_convencion(ruta_original):
    """{RAMA}-{autor}-{especie}-{hash6}, como las del volumen; la especie se pone en el renombrado físico."""
    return f"ESPECIE-{INICIALES}-SINESP-{hashlib.sha1(ruta_original.encode()).hexdigest()[:6]}.jpg"


def armar_plan(c, fecha):
    raiz = Path(cargar_config(obligatorio=True)["ruta_fotos_recorrido"])
    carpeta = raiz / fecha / "extraido"
    csv_fotos = next(carpeta.glob("*_PHOTOS.csv"))
    arboles = {a["placa"]: a | {"zona": z["nombre"]} for z in json.loads(DATOS.read_text(encoding="utf-8"))["jardines"]
               for a in z["arboles"] if a["lat"] is not None}
    marcas = [(datetime.fromisoformat(m["ts"].replace("Z", "+00:00")), m["placa"]) for m in marcas_vigentes()
              if m["estado"] == "revisado" and m["placa"] in arboles]
    especies = {}
    for i, n in c.execute("SELECT id, nombre_cientifico FROM especies"):
        especies.setdefault(binomio(n), i)
    plan = []
    for r in csv.DictReader(open(csv_fotos, encoding="utf-8-sig")):
        t = datetime.strptime(r["Time"][:19], "%m/%d/%Y %H:%M:%S").replace(tzinfo=CST)
        la, lo = float(r["Latitude"]), float(r["Longitude"])
        rel = f"{fecha}/extraido/Media/{r['Photo File']}"
        cand = [(distancia(la, lo, arboles[p]["lat"], arboles[p]["lon"]), p) for tm, p in marcas
                if VENTANA[0] <= tm - t <= VENTANA[1]]
        dist, placa = min(cand) if cand else (None, None)
        if dist is not None and dist > MAX_M:
            dist, placa = None, None
        cerca = sorted((distancia(la, lo, a["lat"], a["lon"]), p) for p, a in arboles.items())[:3]
        liga = "" if not placa else ("INEQUIVOCA" if cerca[0][1] == placa else "AMBIGUA")
        a = arboles.get(placa, {})
        if placa in PENDIENTES:
            accion, motivo = "PENDIENTE", PENDIENTES[placa]
        elif liga == "INEQUIVOCA":
            accion, motivo = "CONFIRMAR", "placa marcada en campo; el árbol más cercano del ArcGIS es esa placa"
        elif liga == "AMBIGUA":
            accion, motivo = "PENDIENTE", f"hay otro árbol más cerca que la placa marcada ({cerca[0][1]}, {cerca[0][0]:.0f} m)"
        else:
            accion, motivo = "PENDIENTE", "sin placa marcada cerca (árbol sin placa o no marcado)"
        esp_id = especies.get(binomio(a.get("cien"))) if accion == "CONFIRMAR" else None
        plan.append({
            "Accion": accion, "Especie": a.get("cien", ""), "Especie en BD": ("sí" if esp_id else "CREAR ESPECIE") if accion == "CONFIRMAR" else "",
            "especie_id": esp_id, "Placa": placa or "", "Liga": liga, "Distancia a la placa (m)": round(dist, 1) if dist is not None else None,
            "Árboles más cercanos": "; ".join(f"{p} {arboles[p]['comun']} {d:.0f} m" for d, p in cerca),
            "Motivo": motivo, "Hora": t.strftime("%H:%M:%S"), "Lat": la, "Lon": lo, "Foto": r["Photo File"],
            "Original (relativa)": rel, "Nombre nuevo": nombre_convencion(f"{PREFIJO}/{rel}"),
            "Común": a.get("comun", ""), "Zona": a.get("zona", ""), "_origen": carpeta / "Media" / r["Photo File"]})
    return pd.DataFrame(plan)


def ejecutar(c, plan, espejo: Path, fecha):
    c.execute("""CREATE TABLE IF NOT EXISTS fotos_placa (foto_id INTEGER PRIMARY KEY REFERENCES fotos(id),
                 placa TEXT NOT NULL, zona TEXT, liga TEXT, distancia_m REAL, fuente TEXT, fecha TEXT)""")
    if not c.execute("SELECT 1 FROM autores WHERE nombre = ?", (AUTOR,)).fetchone():
        c.execute("INSERT INTO autores (nombre, iniciales) VALUES (?, ?)", (AUTOR, INICIALES))
    autor_id = c.execute("SELECT id FROM autores WHERE nombre = ?", (AUTOR,)).fetchone()[0]
    c.commit()
    for _, p in plan.iterrows():
        esp_id = p.especie_id
        if p.Accion == "CONFIRMAR" and pd.isna(esp_id):  # especie nueva: se crea una vez (o ya la creó otra corrida)
            c.execute("""INSERT OR IGNORE INTO especies (nombre_cientifico, nombre_comun, grupo, sugerido_por, fuente_validacion)
                         VALUES (?, ?, 'arboles', 'inventario ArcGIS 2014-2018', 'recorrido 2026 (placa en campo)')""",
                      (p.Especie, p["Común"]))
            esp_id = c.execute("SELECT id FROM especies WHERE nombre_cientifico = ?", (p.Especie,)).fetchone()[0]
        ruta_actual = f"{PREFIJO}\\{p['Nombre nuevo']}"
        destino = espejo / p["Nombre nuevo"]
        if not destino.exists():
            shutil.copy2(p._origen, destino)
        confirmar = p.Accion == "CONFIRMAR"
        c.execute("""INSERT OR IGNORE INTO fotos (ruta_actual, ruta_original, autor_id, especie_id, tomada_en_iteso,
                     estado, tamano_bytes, origen) VALUES (?, ?, ?, ?, 1, ?, ?, ?)""",
                  (ruta_actual, f"{PREFIJO}/{p['Original (relativa)']}", autor_id, int(esp_id) if confirmar else None,
                   "usable" if confirmar else "pendiente", Path(p._origen).stat().st_size, FUENTE))
        foto_id = c.execute("SELECT id FROM fotos WHERE ruta_actual = ?", (ruta_actual,)).fetchone()[0]
        c.execute("INSERT OR IGNORE INTO fotos_originales VALUES (?, ?, ?, ?)",
                  (foto_id, FUENTE, p["Original (relativa)"], "SW Maps, foto propia"))
        if p.Placa:
            c.execute("INSERT OR IGNORE INTO fotos_placa VALUES (?, ?, ?, ?, ?, ?, ?)",
                      (foto_id, p.Placa, p.Zona, p.Liga, p["Distancia a la placa (m)"], "hojas de campo + GPS SW Maps", fecha))
        if confirmar and not c.execute("SELECT 1 FROM identificaciones_revisadas WHERE foto_id = ?", (foto_id,)).fetchone():
            c.execute("""INSERT INTO identificaciones_revisadas (foto_id, especie_sugerida, decision, revisor, fecha)
                         VALUES (?, ?, 'confirmada (recorrido 2026, placa en campo)', ?, datetime('now'))""",
                      (foto_id, p.Especie, f"{INICIALES} (en campo, {fecha})"))
        c.commit()  # una fila a la vez: no bloquear a las demás herramientas


def main():
    fecha = sys.argv[1]
    espejo = Path(cargar_config(obligatorio=True)["ruta_espejo_local_fotos"])
    c = sqlite3.connect(RUTA_BD)
    plan = armar_plan(c, fecha)
    salida = INVENTARIO / "recorrido_2026" / f"Plan_Alta_{fecha}.xlsx"
    plan.drop(columns=["_origen", "especie_id"]).sort_values(["Accion", "Hora"]).to_excel(salida, index=False)
    print(plan.Accion.value_counts().to_string())
    conf = plan[plan.Accion == "CONFIRMAR"]
    print(f"\nA confirmar: {len(conf)} fotos de {conf.Placa.nunique()} placas; especies nuevas en la BD: "
          f"{sorted(conf[conf['Especie en BD'] == 'CREAR ESPECIE'].Especie.unique())}")
    print(f"Plan: {salida}")
    if not EJECUTAR_REAL:
        print("En seco. Revisar el plan y cambiar EJECUTAR_REAL a True.")
        return
    ejecutar(c, plan, espejo, fecha)
    print("Hecho:", c.execute("SELECT COUNT(*) FROM fotos_originales WHERE fuente = ?", (FUENTE,)).fetchone()[0],
          "fotos del recorrido en la BD")


if __name__ == "__main__":
    main()
