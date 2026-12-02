# -*- coding: utf-8 -*-
"""Rangos taxonómicos de cada especie de la BD (pedido de Remi, 1-dic: poder filtrar por clase, orden, familia...).

Tabla nueva especies_taxonomia (una fila por especies.id): taxon_id de iNaturalist, nombre aceptado, rango, reino, filo,
clase, orden, familia, genero, nombre común en español, seccion (Aves, Arboles, Orquideas... la carpeta de la Fototeca),
fuente y fecha. Fuente: iNaturalist (la que usa el sitio); el taxon_id sale de inat_nombres_resueltos y, si no está,
de una búsqueda exacta por nombre. Lo consultado se guarda en salida/taxonomia/inat_cache.json: volver a correr no
repite consultas. Solo lectura de la API abierta de iNaturalist (sin token).

Sección: la colección del sitio si la especie está publicada; si no, por taxonomía (clase Aves, clase Insecta,
familia Orchidaceae, Cactaceae/Crassulaceae o géneros de agave y yuca = Suculentas, resto de Animalia = Otros animales,
Fungi = Hongos, resto de Plantae = Otras plantas).

python taxonomia_especies.py         plan en seco: salida/taxonomia/Taxonomia_especies.xlsx
python taxonomia_especies.py --real  escribe la tabla especies_taxonomia (la reescribe completa)
"""
import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.rutas import RUTA_BD, SALIDA  # noqa: E402

CARPETA = SALIDA / "taxonomia"
CACHE = CARPETA / "inat_cache.json"
ESPECIES_SITIO = SALIDA / "liferay_subir" / "especies" / "especies.json"
RANGOS = ["kingdom", "phylum", "class", "order", "family", "genus"]
COLUMNAS = ["reino", "filo", "clase", "orden", "familia", "genero"]
COLECCION = {"Árboles": "Arboles", "Palmas": "Palmas", "Aves": "Aves", "Orquídeas": "Orquideas", "Suculentas": "Suculentas",
             "Flores de La Primavera": "Flores", "Insectos": "Insectos"}
ERRATAS = {"Astur cooperi": "Astur cooperii"}  # nombre en la BD -> como lo escribe iNaturalist
SUCULENTAS_GENERO = {"Agave", "Yucca", "Aloe", "Furcraea", "Manfreda", "Dasylirion", "Beaucarnea", "Sansevieria", "Dracaena"}


def api(ruta):
    req = urllib.request.Request("https://api.inaturalist.org/v1" + ruta, headers={"User-Agent": "CampusLabITESO/1.0"})
    time.sleep(1.1)  # la API pide no pasar de ~1 consulta por segundo
    return json.loads(urllib.request.urlopen(req, timeout=40).read())["results"]


def seccion(t, publicada):
    if publicada:
        return COLECCION[publicada]
    if t.get("clase") == "Aves":
        return "Aves"
    if t.get("clase") == "Insecta":
        return "Insectos"
    if t.get("familia") == "Orchidaceae":
        return "Orquideas"
    if t.get("familia") in ("Cactaceae", "Crassulaceae") or t.get("genero") in SUCULENTAS_GENERO:
        return "Suculentas"
    if t.get("familia") == "Arecaceae":
        return "Palmas"
    if t.get("reino") == "Animalia":
        return "Otros animales"
    if t.get("reino") == "Fungi":
        return "Hongos"
    if t.get("reino") == "Plantae":
        return "Otras plantas"
    return "Sin grupo"


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    CARPETA.mkdir(parents=True, exist_ok=True)
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {"nombre": {}, "taxon": {}}
    con = sqlite3.connect(RUTA_BD, timeout=60)
    esp = pd.read_sql("SELECT id, nombre_cientifico FROM especies", con)
    resueltos = {b.lower(): t for b, t in con.execute("SELECT binomio, taxon_id FROM inat_nombres_resueltos WHERE taxon_id IS NOT NULL")}
    sitio = {}
    for e in json.loads(ESPECIES_SITIO.read_text(encoding="utf-8"))["especies"]:
        sitio[e["sci"].lower()] = e["grupo"]
        if e.get("inat"):
            sitio[f"t{e['inat']}"] = e["grupo"]

    def limpio(n):
        n = ERRATAS.get(str(n), str(n or ""))
        w = n.replace(";", " ").replace("×", " ").split()
        return w[0] if len(w) > 1 and w[1].rstrip(".") == "sp" else " ".join(w[:2])  # "Xylocopa sp." -> el género

    plano = lambda x: re.sub(r"[^a-z]", "", x.lower())  # noqa: E731  (iNat escribe los híbridos con ×)

    # 1. taxon_id por especie
    for n in esp.nombre_cientifico:
        b = limpio(n)
        if not b or b.lower() in resueltos or b in cache["nombre"]:
            continue
        try:
            res = api("/taxa?" + urllib.parse.urlencode({"q": b, "per_page": 5}))
        except Exception as err:
            print("iNaturalist no respondió:", str(err)[:60])
            break
        exacto = [x for x in res if plano(x["name"]) == plano(b)]
        cache["nombre"][b] = exacto[0]["id"] if exacto else None
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    tid = {i: resueltos.get(limpio(n).lower()) or cache["nombre"].get(limpio(n)) for i, n in zip(esp.id, esp.nombre_cientifico)}

    # 2. linaje de cada taxon, de 30 en 30
    faltan = sorted({str(t) for t in tid.values() if t and str(t) not in cache["taxon"]})
    for k in range(0, len(faltan), 30):
        try:
            res = api("/taxa/" + ",".join(faltan[k:k + 30]) + "?all_names=true")
        except Exception as err:
            print("iNaturalist no respondió:", str(err)[:60])
            break
        for x in res:
            anc = {a.get("rank"): a["name"] for a in x.get("ancestors", [])}
            anc[x["rank"]] = x["name"]
            es = [m["name"] for m in x.get("names", []) if m.get("locale") in ("es-MX", "es") and m.get("is_valid", True)]
            cache["taxon"][str(x["id"])] = {"nombre": x["name"], "rango": x["rank"], **{c: anc.get(r, "") for c, r in zip(COLUMNAS, RANGOS)},
                                            "comun": es[0] if es else ""}
        CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        print(f"  linajes {min(k + 30, len(faltan))}/{len(faltan)}", flush=True)

    filas = []
    for i, n in zip(esp.id, esp.nombre_cientifico):
        t = tid.get(i)
        x = cache["taxon"].get(str(t), {}) if t else {}
        pub = sitio.get(f"t{t}") or sitio.get(limpio(n).lower())
        filas.append({"especie_id": i, "nombre_bd": n, "taxon_id": t, "nombre_aceptado": x.get("nombre"), "rango": x.get("rango"),
                      **{c: x.get(c) or None for c in COLUMNAS}, "nombre_comun_es": x.get("comun") or None,
                      "seccion": seccion(x, pub), "fuente": "iNaturalist" if x else None, "fecha": date.today().isoformat()})
    t = pd.DataFrame(filas)
    t.to_excel(CARPETA / "Taxonomia_especies.xlsx", index=False)
    print(t.seccion.value_counts().to_string())
    print(f"Con linaje: {t.reino.notna().sum()} de {len(t)}. Sin taxón: {t.taxon_id.isna().sum()}")
    if "--real" not in sys.argv:
        print("Plan en seco: no se escribió la tabla.")
        return
    t.to_sql("especies_taxonomia", con, if_exists="replace", index=False)
    con.execute("CREATE UNIQUE INDEX IF NOT EXISTS especies_taxonomia_id ON especies_taxonomia (especie_id)")
    con.commit()
    print("Tabla especies_taxonomia escrita.")


if __name__ == "__main__":
    main()
