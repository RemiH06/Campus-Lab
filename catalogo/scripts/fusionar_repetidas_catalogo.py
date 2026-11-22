# -*- coding: utf-8 -*-
"""Fusiona las filas de fotos que apuntan al mismo archivo (SHA-1 idéntico en Fotos_Unificadas), para que el volumen
tenga cada foto una sola vez sin perder nada de lo que se sabe de ella (pedido de Remi, 10-nov).

Casi todas vienen de la migración original, que copió la misma foto desde la carpeta de autor y desde la de especie.
Por grupo se conserva una fila (la confirmada y con más datos) y se le pasa todo lo de las otras:
- fotos: autor, especie, evento y espacio vacíos se llenan; el estado pasa a usable si la especie final ya estaba
  confirmada en alguna fila.
- Historial (identificaciones, intentos de Pl@ntNet/iNaturalist/BioCLIP, renombrados, rutas previas): se reapunta todo.
- Tablas de una fila por foto: si solo la tiene la repetida, se reapunta; si las dos y dicen lo mismo, se queda una;
  la ★ se suma; los datos calculados (embedding, dimensiones, detección) se quedan los de la conservada.
- REVISAR, y no se toca el grupo, si las filas dicen cosas distintas en algo decidido por una persona: especie, autor,
  grupo de espécimen confirmado (regla: no desagrupar sin preguntar), parte del árbol, crédito del concurso, placa.
La fila que se va queda en fotos_fusionadas (fila completa en JSON) y su archivo pasa a la cuarentena
Y:\\Galería\\_duplicados_por_borrar\\Fotos_Unificadas; su ruta original se guarda en fotos_rutas_previas.

Uso: python fusionar_repetidas_catalogo.py   (plan en seco: salida/f3/Plan_Fusion_Catalogo.xlsx)
     cambiar EJECUTAR_REAL a True después de revisarlo. Necesita la red del ITESO para aplicar. Resumible.
"""
import json
import os
import shutil
import sqlite3
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd

EJECUTAR_REAL = False

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA  # noqa: E402
from consolidar_volumen import CACHE, CUARENTENA  # noqa: E402

PLAN = SALIDA / "f3" / "Plan_Fusion_Catalogo.xlsx"
DESTINO_CUARENTENA = CUARENTENA / "Fotos_Unificadas"
HISTORIAL = ("identificaciones_revisadas", "renombrados_fisicos")  # varias filas por foto: se reapuntan todas
# Una fila por foto (PRIMARY KEY foto_id), resultado de un cálculo o de un modelo: gana la de la que queda
CALCULADAS = ("especimen_embeddings", "fotos_dimensiones", "deteccion_animal_en_planta", "archivos_no_procesables",
              "plantnet_intentos", "bioclip_intentos_ave", "inaturalist_intentos")
# Decididas por una persona: columnas que deben coincidir para quedarse con una sola fila
HUMANAS = {"especimen_grupos_confirmados": ["grupo_id"], "partes_arbol_etiquetas": ["parte"],
           "fotos_originales": ["fuente", "ruta_relativa"], "fotos_placa": ["placa"],
           # version no cuenta: 'original' (carpeta del seudónimo) y 'renombrada' (Fotos Participantes) son el mismo
           # archivo byte a byte; la versión con crédito impreso es otro archivo y nunca cae aquí (regla de Maya)
           "fotos_concurso": ["edicion", "autor", "titulo"], "revision_animal_en_planta": ["decision"],
           "fotos_para_descargar": [], "fotos_destacadas": []}
CAMPOS = ("autor_id", "especie_id", "evento_id", "espacio_id")


def filas_por_foto(con, tabla, ids):
    marcas = ",".join("?" * len(ids))
    cur = con.execute(f"SELECT * FROM {tabla} WHERE foto_id IN ({marcas})", ids)
    nombres = [d[0] for d in cur.description]
    salida = defaultdict(list)
    for fila in cur:
        d = dict(zip(nombres, fila))
        salida[d["foto_id"]].append(d)
    return salida


def grupos_repetidos(con):
    cache = json.loads(CACHE.read_text(encoding="utf-8"))
    por_hash = defaultdict(list)
    for i, ruta, tam in con.execute("SELECT id, ruta_actual, tamano_bytes FROM fotos WHERE ruta_actual LIKE 'Y:%'"):
        c = cache.get(ruta)
        if c and c[0] == tam:
            por_hash[c[1]].append(i)
    return {h: sorted(ids) for h, ids in por_hash.items() if len(ids) > 1}


def planear(con):
    fotos = {r[0]: dict(zip([d[0] for d in con.execute("SELECT * FROM fotos LIMIT 0").description], r))
             for r in con.execute("SELECT * FROM fotos")}
    nombres = dict(con.execute("SELECT id, nombre_cientifico FROM especies"))
    grupos = grupos_repetidos(con)
    todos = [i for ids in grupos.values() for i in ids]
    por_tabla = {t: filas_por_foto(con, t, todos) for t in (*HISTORIAL, *CALCULADAS, *HUMANAS)}
    filas = []
    for h, ids in grupos.items():
        def peso(i):  # confirmada, luego la del concurso en su carpeta original, luego la que tiene más datos
            original = any(c["version"] == "original" for c in por_tabla["fotos_concurso"].get(i, []))
            return (fotos[i]["estado"] == "usable", original, sum(len(por_tabla[t].get(i, [])) for t in por_tabla), -i)
        queda = max(ids, key=peso)
        motivos = []
        for campo in ("especie_id", "autor_id"):
            valores = {fotos[i][campo] for i in ids} - {None}
            if len(valores) > 1:
                motivos.append(f"{campo} distinto: {sorted(valores)}")
        for t, cols in HUMANAS.items():
            versiones = {tuple(f[c] for c in cols) for i in ids for f in por_tabla[t].get(i, [])}
            if len(versiones) > 1:
                motivos.append(f"{t} distinto: {sorted(map(str, versiones))[:3]}")
        especie = next((fotos[i]["especie_id"] for i in [queda, *ids] if fotos[i]["especie_id"]), None)
        # Nunca pisar un rechazo a mano: si la decisión más reciente sobre la especie final, en cualquier copia, fue
        # rechazarla, el grupo lo ve una persona
        sobre_final = sorted((d["fecha"] or "", d["decision"]) for i in ids
                             for d in por_tabla["identificaciones_revisadas"].get(i, [])
                             if especie and d["especie_sugerida"] == nombres.get(especie))
        if sobre_final and sobre_final[-1][1] == "rechazada":
            motivos.append("la última decisión sobre la especie final es un rechazo")
        usable = any(fotos[i]["estado"] == "usable" and fotos[i]["especie_id"] == especie for i in ids)
        for i in ids:
            if i == queda:
                continue
            pasa = [t for t in por_tabla if por_tabla[t].get(i) and (t in HISTORIAL or not por_tabla[t].get(queda))]
            filas.append({
                "grupo": h[:10], "accion": "REVISAR" if motivos else "FUSIONAR", "motivo": "; ".join(motivos),
                "foto_que_se_va": i, "foto_que_queda": queda,
                "estado_final": "usable" if usable else fotos[queda]["estado"],
                "especie_final": especie,
                "campos_que_se_llenan": ", ".join(c for c in CAMPOS if fotos[queda][c] is None and fotos[i][c]),
                "datos_que_pasan": ", ".join(pasa),
                "ruta_que_se_va": fotos[i]["ruta_actual"], "ruta_original_que_se_va": fotos[i]["ruta_original"],
                "ruta_que_queda": fotos[queda]["ruta_actual"], "origen": fotos[i]["origen"]})
    return pd.DataFrame(filas), fotos


def aplicar_grupo(con, g, fotos):
    queda = int(g.foto_que_queda.iloc[0])
    con.execute("BEGIN")
    for f in g.itertuples():
        se_va = int(f.foto_que_se_va)
        if con.execute("SELECT 1 FROM fotos WHERE id = ?", (se_va,)).fetchone() is None:
            continue  # ya fusionada en una corrida anterior
        fila = fotos[se_va]
        for c in CAMPOS:
            con.execute(f"UPDATE fotos SET {c} = ? WHERE id = ? AND {c} IS NULL", (fila[c], queda))
        for t in HISTORIAL:
            con.execute(f"UPDATE {t} SET foto_id = ? WHERE foto_id = ?", (queda, se_va))
        con.execute("UPDATE OR IGNORE fotos_rutas_previas SET foto_id = ? WHERE foto_id = ?", (queda, se_va))
        for t in (*CALCULADAS, *HUMANAS):  # PRIMARY KEY foto_id: pasa si la conservada no tiene; si tiene, es igual
            con.execute(f"UPDATE OR IGNORE {t} SET foto_id = ? WHERE foto_id = ?", (queda, se_va))
            con.execute(f"DELETE FROM {t} WHERE foto_id = ?", (se_va,))
        con.execute("UPDATE OR IGNORE pistas_nombre_archivo SET foto_id = ? WHERE foto_id = ?", (queda, se_va))
        con.execute("DELETE FROM pistas_nombre_archivo WHERE foto_id = ?", (se_va,))
        con.execute("UPDATE fotos_concurso SET par_foto_id = ? WHERE par_foto_id = ?", (queda, se_va))
        con.execute("UPDATE fotos_luis_ponciano SET parecida_a_foto_id = ? WHERE parecida_a_foto_id = ?",
                    (queda, se_va))
        con.execute("INSERT OR IGNORE INTO fotos_rutas_previas VALUES (?, ?, 'fila fusionada', ?)",
                    (queda, fila["ruta_original"] or fila["ruta_actual"], str(date.today())))
        con.execute("INSERT OR IGNORE INTO fotos_fusionadas VALUES (?, ?, ?, ?)",
                    (se_va, queda, json.dumps(fila, ensure_ascii=False, default=str), str(date.today())))
        con.execute("DELETE FROM fotos WHERE id = ?", (se_va,))
    con.execute("UPDATE fotos SET estado = ?, especie_id = COALESCE(especie_id, ?) WHERE id = ?",
                (g.estado_final.iloc[0], None if pd.isna(g.especie_final.iloc[0]) else int(g.especie_final.iloc[0]),
                 queda))
    con.commit()  # grupo por grupo: si se corta, lo hecho queda completo y lo demás se retoma


def mover_a_cuarentena(con):
    """Archivo de cada fila ya fusionada que siga en Fotos_Unificadas (incluye las de corridas cortadas)."""
    DESTINO_CUARENTENA.mkdir(parents=True, exist_ok=True)
    movidos = 0
    for (fila,) in con.execute("SELECT fila_json FROM fotos_fusionadas"):
        origen = Path(json.loads(fila)["ruta_actual"])
        if origen.exists():
            os.replace(origen, DESTINO_CUARENTENA / origen.name)
            movidos += 1
    return movidos


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    con = sqlite3.connect(RUTA_BD, timeout=60, isolation_level=None)
    plan, fotos = planear(con)
    resumen = plan.groupby("accion").agg(filas=("foto_que_se_va", "size"), grupos=("grupo", "nunique"))
    with pd.ExcelWriter(PLAN) as xl:
        resumen.to_excel(xl, sheet_name="Resumen")
        plan[plan.accion == "REVISAR"].to_excel(xl, sheet_name="Revisar", index=False)
        plan.to_excel(xl, sheet_name="Todas", index=False)
    print(resumen.to_string())
    print("Estado final de las que quedan:", plan.drop_duplicates("grupo").estado_final.value_counts().to_dict())
    print(f"Plan: {PLAN}")
    if not EJECUTAR_REAL:
        print("Plan en seco: EJECUTAR_REAL = False, no se tocó nada.")
        return
    if not CUARENTENA.parent.exists():
        raise SystemExit("Sin acceso a Y: (red del ITESO).")
    resp = RUTA_BD.with_name(f"campuslab_volumen_respaldo_{date.today():%Y%m%d}_antes_fusion.db")
    if not resp.exists():
        shutil.copy2(RUTA_BD, resp)
    con.execute("""CREATE TABLE IF NOT EXISTS fotos_fusionadas (foto_id INTEGER PRIMARY KEY, fusionada_en INTEGER NOT NULL,
                   fila_json TEXT NOT NULL, fecha TEXT)""")
    hechos = 0
    for _, g in plan[plan.accion == "FUSIONAR"].groupby("grupo"):
        aplicar_grupo(con, g, fotos)
        hechos += 1
    print(f"Grupos fusionados: {hechos:,}; archivos a cuarentena: {mover_a_cuarentena(con):,}. Respaldo: {resp.name}")


if __name__ == "__main__":
    main()
