# -*- coding: utf-8 -*-
"""Autor y título de cada foto del concurso Naturalista ITESO (regla de Maya, 3-nov): liga cada archivo del volumen con
el formulario de inscripción y con su otra versión. Nunca descarta una foto ni trata la versión con crédito como duplicado.

Fuentes (copias locales de SharePoint; solo nombre, seudónimo, categoría y título, sin correos ni teléfonos):
  2023  Formulario "(1-48)" + "BD y rubrica para jueces" (Hoja3 une nombre, seudónimo y título de finalistas).
        Carpetas del volumen = seudónimo, archivo = título (exacto, parecido por erratas del nombre de archivo, o el único
        título que le queda a esa persona). "Fotos Participantes" y las copias sueltas traen el autor en el nombre y su título
        sale de la misma foto en la carpeta del participante (dHash). "Fotos Premiación" son del evento: no entran.
  2025  Formulario (una fila por foto, con liga a su observación de iNaturalist). El archivo termina en las siglas del
        autor, que pueden repetirse entre personas. La fila de cada foto se decide, en orden, por:
        (1) foto igual a la de su observación (dHash contra iNaturalist), (2) siglas + especie de la observación,
        (3) última foto que le queda a esa persona. Lo demás queda en REVISAR con su sugerencia.
        Si las siglas del archivo no son de la persona, el parecido de la foto no basta: queda en REVISAR.
  Resultado (lugar, mención, finalista): galeria-naturalista.csv.
  salida/concurso/correcciones_a_mano.csv (foto_id, autor, titulo, nota): lo que alguien resolvió viendo la foto; gana
  sobre todo lo demás. Es donde se resuelven las filas AUTOR y REVISAR del plan.

Plan (salida/concurso/Plan_Creditos_Concurso.xlsx), una fila por foto:
  ALTA     autor y título seguros
  AUTOR    autor seguro, título por revisar
  REVISAR  no se escribe nada; trae sugerencia para resolver a mano
Al aplicar: tabla nueva fotos_concurso y fotos.autor_id solo si estaba vacío (nunca pisa otro autor).
Los dHash y lo bajado de iNaturalist se guardan en salida/concurso/ (resumible). Lee las fotos del espejo local, no de Y:.

Uso: python creditos_concurso.py   (plan en seco)
     cambiar EJECUTAR_REAL a True después de revisar el plan, y volver a correr (no duplica).
"""
import csv
import difflib
import json
import re
import shutil
import sqlite3
import sys
import time
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from datetime import date
from io import BytesIO
from pathlib import Path

import openpyxl
import pandas as pd
from PIL import Image

EJECUTAR_REAL = False

sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.rutas import RUTA_BD, SALIDA, cargar_config  # noqa: E402
from cruce_fotos_inat import dhash  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
CARPETA = SALIDA / "concurso"
CACHE_HASH = CARPETA / "dhash_fotos.json"
CACHE_INAT = CARPETA / "observaciones_inat.json"
PLAN = CARPETA / "Plan_Creditos_Concurso.xlsx"
LOCAL = Path.home() / "CampusLab_SharePoint_Local" / "Actividades e intervenciones" / "Concurso Naturalista"
FORM23 = next((LOCAL / "2023_Foto_Naturalista-ITESO").glob("Naturalista ITESO 2023. Concurso*(1-48).xlsx"))
BD23 = next(LOCAL.rglob("BD y rubrica para jueces NATURALISTA ITESO 2023.xlsx"))
FORM25 = next((SALIDA / "reestructura_nuevos").glob("Naturalista ITESO convocatoria*"))
GALERIA = SALIDA / "liferay_subir" / "naturalista" / "galeria-naturalista.csv"
A_MANO = CARPETA / "correcciones_a_mano.csv"
IGUAL = 6        # bits de dHash para decir que es la misma foto (de 64)
PAR_CREDITO = 12  # la versión con crédito agrega su pie, así que cambia más
EVENTO = {"Fotos Premiación"}


def norm(x):
    x = unicodedata.normalize("NFKD", str(x or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", x).strip()


def filas_hoja(ruta, hoja, inicio=0):
    wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)
    f = list(wb[hoja].iter_rows(values_only=True))
    cab = [str(c or "").replace("\xa0", " ").strip() for c in f[inicio]]
    return cab, f[inicio + 1:]


def personas_2023():
    """seudónimo normalizado -> {nombre, seudonimo, titulos}. Une el formulario y la lista de finalistas."""
    p = {}

    def agrega(seud, nombre, titulo=None):
        k = norm(seud)
        if not k:
            return
        d = p.setdefault(k, {"nombre": str(nombre or "").strip(), "seudonimo": str(seud).strip(), "titulos": []})
        if titulo and str(titulo).strip() not in d["titulos"]:
            d["titulos"].append(str(titulo).strip())

    cab, f = filas_hoja(FORM23, "Listado de participantes")
    n, s = cab.index("Nombre completo"), cab.index("Seudónimo")
    tit = [i for i, c in enumerate(cab) if c.startswith("Título de la FOTO")]
    for r in f:
        for i in tit:
            agrega(r[s], r[n], r[i])
    cab, f = filas_hoja(BD23, "Hoja3", 1)
    for r in f:
        if r[0] and r[0] != "Nombre":
            agrega(r[1], r[0], r[2])
    return p


def fotos_de(c, carpeta):
    return c.execute("""SELECT f.id, f.ruta_actual, f.ruta_original, f.autor_id FROM fotos f WHERE f.ruta_original LIKE ?
                        AND f.id NOT IN (SELECT foto_id FROM archivos_no_procesables)""", (f"%{carpeta}%",)).fetchall()


def hashes(ids_rutas):
    espejo = Path(cargar_config()["ruta_espejo_local_fotos"])
    cache = json.loads(CACHE_HASH.read_text(encoding="utf-8")) if CACHE_HASH.exists() else {}
    faltan = [(i, r) for i, r in ids_rutas if str(i) not in cache]
    print(f"dHash: {len(ids_rutas)} fotos, faltan {len(faltan)}")
    for n, (i, r) in enumerate(faltan, 1):
        p = espejo / Path(r).name
        try:
            with Image.open(p) as im:
                cache[str(i)] = dhash(im)
        except Exception:
            cache[str(i)] = None  # no está en el espejo o no abre
        if n % 25 == 0:
            CACHE_HASH.write_text(json.dumps(cache), encoding="utf-8")
    CACHE_HASH.write_text(json.dumps(cache), encoding="utf-8")
    return {int(k): v for k, v in cache.items()}


def dist(a, b):
    return 64 if a is None or b is None else bin(a ^ b).count("1")


def observaciones(ids):
    """obs_id -> {taxon, hashes}: especie y dHash de las fotos de cada observación del formulario."""
    d = json.loads(CACHE_INAT.read_text(encoding="utf-8")) if CACHE_INAT.exists() else {}
    faltan = [i for i in ids if i not in d]
    print(f"Observaciones: {len(ids)}, faltan {len(faltan)}")
    for k in range(0, len(faltan), 100):
        u = "https://api.inaturalist.org/v1/observations?per_page=200&id=" + ",".join(faltan[k:k + 100])
        j = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "CampusLab-ITESO"}), timeout=60))
        for o in j["results"]:
            hs = []
            for ph in o.get("photos", []):
                try:
                    b = urllib.request.urlopen(urllib.request.Request(ph["url"].replace("square", "medium"), headers={"User-Agent": "CampusLab-ITESO"}), timeout=40).read()
                    hs.append(dhash(Image.open(BytesIO(b))))
                except Exception:
                    pass
                time.sleep(0.3)
            d[str(o["id"])] = {"taxon": (o.get("taxon") or {}).get("name", ""), "hashes": hs}
            CACHE_INAT.write_text(json.dumps(d), encoding="utf-8")
        for i in faltan[k:k + 100]:
            d.setdefault(i, {"taxon": "", "hashes": []})
        time.sleep(1)
    CACHE_INAT.write_text(json.dumps(d), encoding="utf-8")
    return d


class Resultados(dict):
    """(edición, título) -> resultado; el formulario a veces alarga el título que salió publicado."""

    def get(self, k, d=""):
        return next((v for (e, t), v in self.items() if e == k[0] and (t == k[1] or k[1].startswith(t + " "))), d)


def resultados():
    r = Resultados()
    with open(GALERIA, encoding="utf-8-sig", newline="") as f:
        for x in csv.DictReader(f):
            if x["Título"]:
                r[(x["Edición"], norm(x["Título"]))] = x["Resultado"]
    return r


def correcciones(plan):
    if not A_MANO.exists():
        return
    with open(A_MANO, encoding="utf-8-sig", newline="") as f:
        M = {int(x["foto_id"]): x for x in csv.DictReader(f)}
    por_id = {r["foto_id"]: r for r in plan}
    faltan = sorted(set(M) - set(por_id))
    if faltan:
        print("Correcciones a mano sin foto en el plan:", faltan)
    for i, m in M.items():
        if i in por_id:
            por_id[i].update(nivel="ALTA", autor=m["autor"].strip(), titulo=m["titulo"].strip(), fuente="a mano: " + m.get("nota", ""), sugerencia="")


def fila(foto, edicion, version, nivel, autor="", titulo="", seudonimo="", categoria="", par=None, fuente="", sugerencia="", res=""):
    return {"foto_id": foto[0], "edicion": edicion, "version": version, "nivel": nivel, "autor": autor, "titulo": titulo, "seudonimo": seudonimo,
            "categoria": categoria, "resultado": res, "par_foto_id": par, "fuente": fuente, "sugerencia": sugerencia,
            "archivo": Path(foto[2]).name, "carpeta": Path(foto[2]).parent.name, "autor_id_actual": foto[3]}


def plan_2023(c, res):
    P = personas_2023()
    F = fotos_de(c, "Concurso Naturalista 2023")
    H = hashes([(f[0], f[1]) for f in F])
    titulos = defaultdict(list)
    for k, d in P.items():
        for t in d["titulos"]:
            titulos[norm(t)].append(k)
    sal, por_hash, sueltas = [], [], []
    for f in F:
        partes = f[2].split("Concurso Naturalista 2023\\")[1].split("\\")
        stem = Path(partes[-1]).stem
        if partes[0] in EVENTO:
            continue
        if partes[0] == "Fotos Participantes":
            sueltas.append((f, stem))
            continue
        carpeta, t = (partes[0] if len(partes) > 1 else ""), norm(re.sub(r"^\d+\s*[.-]+\s*", "", stem))
        k = norm(carpeta)
        if k not in P:  # carpeta con el nombre real (Roberto Olvera) en vez del seudónimo
            cand = [x for x, d in P.items() if carpeta and norm(d["nombre"]).startswith(k)]
            k = cand[0] if len(cand) == 1 else k
        titulo = None
        if k in P:
            titulo = next((x for x in P[k]["titulos"] if norm(x) == t or t in norm(x) or norm(x) in t), None) or \
                next(iter(difflib.get_close_matches(t, [norm(x) for x in P[k]["titulos"]], 1, 0.7)), None)
            if titulo and titulo not in P[k]["titulos"]:
                titulo = next(x for x in P[k]["titulos"] if norm(x) == titulo)
        elif t in titulos and len(set(titulos[t])) == 1:  # archivo suelto con el título
            k = titulos[t][0]
            titulo = next(x for x in P[k]["titulos"] if norm(x) == t)
        if k in P and titulo:
            sal.append(fila(f, "2023", "original", "ALTA", P[k]["nombre"], titulo, P[k]["seudonimo"], fuente="formulario 2023: seudónimo + título", res=res.get(("2023", norm(titulo)), "")))
            por_hash.append((H.get(f[0]), sal[-1]))
        elif k in P:
            sal.append(fila(f, "2023", "original", "AUTOR", P[k]["nombre"], "", P[k]["seudonimo"], fuente="formulario 2023: seudónimo", sugerencia=f"título: {stem}"))
            por_hash.append((H.get(f[0]), sal[-1]))
        elif not carpeta:
            sueltas.append((f, stem))
        else:
            sal.append(fila(f, "2023", "original", "REVISAR", sugerencia=f"sin persona en el formulario; título probable: {stem}"))
    # el único título que le queda a una persona con una sola foto sin título
    quedan = defaultdict(list)
    for x in sal:
        if x["nivel"] == "AUTOR":
            quedan[norm(x["seudonimo"])].append(x)
    for k, xs in quedan.items():
        usados = {norm(x["titulo"]) for x in sal if norm(x["seudonimo"]) == k and x["titulo"]}
        libres = [t for t in P[k]["titulos"] if norm(t) not in usados]
        if len(xs) == 1 and len(libres) == 1:
            xs[0].update(nivel="ALTA", titulo=libres[0], fuente="único título restante de esa persona", sugerencia="", resultado=res.get(("2023", norm(libres[0])), ""))
    for f, stem in sueltas:
        crudo = stem.rsplit("-", 1)[-1] if "-" in stem else stem.rsplit("_", 1)[-1]
        if "_" in stem and re.fullmatch(r"[A-ZÁÉÍÓÚÑ][a-záéíóúñ]+", crudo):  # Luis_Ponciano
            crudo = "_".join(stem.split("_")[-2:])
        autor = norm(re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", crudo.replace("_", " ")))
        autor = re.sub(r"\s*\d+$", "", autor)
        cerca = sorted(((dist(H.get(f[0]), h), x) for h, x in por_hash), key=lambda z: z[0])
        d0 = cerca[0][0] if cerca else 64
        if d0 <= IGUAL and (len(cerca) < 2 or cerca[1][0] > d0 or cerca[1][1]["titulo"] == cerca[0][1]["titulo"]):
            x = cerca[0][1]
            sal.append(fila(f, "2023", "renombrada", x["nivel"], x["autor"], x["titulo"], x["seudonimo"], par=x["foto_id"], fuente=f"misma foto que la del participante (dHash {d0})", sugerencia=x["sugerencia"], res=x["resultado"]))
            continue
        quien = [k for k, d in P.items() if autor and set(autor.split()) <= set(norm(d["nombre"]).split())]
        if len(quien) == 1:
            sal.append(fila(f, "2023", "renombrada", "AUTOR", P[quien[0]]["nombre"], "", P[quien[0]]["seudonimo"], fuente="autor en el nombre del archivo", sugerencia=f"sin título: dHash más cercano {d0}"))
        else:
            sal.append(fila(f, "2023", "renombrada", "REVISAR", sugerencia=f"autor en el archivo: {autor}; {len(quien)} coincidencias"))
    return sal


def siglas(nombre):
    """Iniciales de un nombre completo, con y sin partículas."""
    p = norm(nombre).split()
    sin = [w for w in p if w not in ("de", "del", "la", "las", "los", "y")]
    return {"".join(w[0] for w in p).upper(), "".join(w[0] for w in sin).upper()}


def plan_2025(c, res):
    cab, crudo = filas_hoja(FORM25, "Sheet1")
    col = {k: next(i for i, x in enumerate(cab) if x.startswith(k)) for k in ("Id", "Nombre completo", "Pseudónimo", "Categoría", "Título de la fotografía", "Liga a la observación")}
    R = []
    for r in crudo:
        if not r[col["Id"]] or not r[col["Nombre completo"]]:
            continue
        m = re.search(r"observations/(\d+)", str(r[col["Liga a la observación"]]))
        R.append({"id": r[col["Id"]], "nombre": str(r[col["Nombre completo"]]).strip(), "seud": str(r[col["Pseudónimo"]] or "").strip(), "cat": str(r[col["Categoría"]] or "").strip(),
                  "titulo": str(r[col["Título de la fotografía"]] or "").strip(), "obs": m.group(1) if m else None})
    O = observaciones(sorted({r["obs"] for r in R if r["obs"]}))
    F = [f for f in fotos_de(c, "Concurso Naturalista 2025")]
    H = hashes([(f[0], f[1]) for f in F])
    # unidades: una foto con sus versiones (original y con crédito)
    U = {}
    for f in F:
        U.setdefault(norm(Path(f[2]).stem), []).append(f)
    tiene = lambda u, t: any(("con credito" in x[2]) == t for x in u)
    solas = [k for k, u in U.items() if len(u) == 1]
    for k in solas:  # el mismo archivo con otro nombre: se une por dHash
        if k not in U:
            continue
        a = U[k]
        cand = sorted((dist(H.get(a[0][0]), H.get(b[0][0])), j) for j, b in U.items() if j != k and len(b) == 1 and tiene(b, not tiene(a, True)))
        if cand and cand[0][0] <= PAR_CREDITO and (len(cand) < 2 or cand[1][0] - cand[0][0] >= 4):
            U[k] = a + U.pop(cand[0][1])
    unidades = []
    for k, u in U.items():
        m = re.search(r"_([A-ZÁÉÍÓÚÑ]{2,8})\d*$", max((Path(x[2]).stem for x in u), key=len))
        unidades.append({"clave": k, "fotos": u, "sigla": norm(m.group(1)).upper() if m else "", "hash": [H.get(x[0]) for x in u], "fila": None, "por": ""})
    por_sigla = defaultdict(list)
    for r in R:
        for s in siglas(r["nombre"]):
            por_sigla[s].append(r)
    libre = {id(r): True for r in R}
    d_min = lambda u, r: min((dist(a, b) for a in u["hash"] for b in O.get(r["obs"] or "", {}).get("hashes", [])), default=64)

    def especie(u, r):
        t = norm(O.get(r["obs"] or "", {}).get("taxon", "")).split()
        return any(w in u["clave"].split() for w in t if len(w) > 3)

    def asigna(u, r, por):
        u["fila"], u["por"] = r, por
        libre[id(r)] = False

    pares = sorted(((d_min(u, r), n, i, u, r) for n, u in enumerate(unidades) for i, r in enumerate(R)), key=lambda z: z[:3])
    for d, _, _, u, r in pares:  # (1) foto igual a la de su observación
        if d > IGUAL:
            break
        if u["fila"] is None and libre[id(r)] and (not u["sigla"] or u["sigla"] in siglas(r["nombre"])):
            asigna(u, r, f"foto igual a la de su observación (dHash {d})")
    for _ in range(3):  # (2) y (3): al asignar una se destraban otras
        for u in unidades:
            if u["fila"] is not None or u["sigla"] not in por_sigla:
                continue
            cand = [r for r in por_sigla[u["sigla"]] if libre[id(r)]]
            esp = [r for r in cand if especie(u, r)]
            rivales = [v for v in unidades if v["fila"] is None and v["sigla"] == u["sigla"]]
            if len(esp) == 1 and sum(especie(v, esp[0]) for v in rivales) == 1:
                asigna(u, esp[0], "siglas + especie de la observación")
            elif len(cand) == 1 and len(rivales) == 1:
                asigna(u, cand[0], "única foto restante de esa persona")
    sal = []
    for u in unidades:
        orig = [x for x in u["fotos"] if "con credito" not in x[2]]
        cred = [x for x in u["fotos"] if "con credito" in x[2]]
        for x in u["fotos"]:
            ver = "con_credito" if x in cred else "original"
            otra = (orig if x in cred else cred)
            par = otra[0][0] if otra else None
            r = u["fila"]
            if r:
                sal.append(fila(x, "2025", ver, "ALTA", r["nombre"], r["titulo"], r["seud"], r["cat"], par, u["por"], res=res.get(("2025", norm(r["titulo"])), "")))
                continue
            gente = {q["nombre"] for q in por_sigla.get(u["sigla"], [])}
            libres = [q for q in por_sigla.get(u["sigla"], []) if libre[id(q)]]
            sug = "; ".join(f"{q['titulo']} ({O.get(q['obs'] or '', {}).get('taxon', '')}, dHash {d_min(u, q)})" for q in libres)[:300]
            if len(gente) == 1:
                q = next(iter(por_sigla[u["sigla"]]))
                sal.append(fila(x, "2025", ver, "AUTOR", q["nombre"], "", q["seud"], par=par, fuente="siglas del archivo (una sola persona)", sugerencia="título entre: " + sug))
            else:
                sal.append(fila(x, "2025", ver, "REVISAR", par=par, sugerencia=f"siglas {u['sigla'] or 'sin siglas'}: {sorted(gente)}; {sug}"))
    sin = [r for r in R if libre[id(r)]]
    print(f"2025: {len(R)} filas del formulario, {len(sin)} sin foto ligada")
    return sal, sin


def aplicar(c, plan):
    resp = RUTA_BD.with_name(f"campuslab_volumen_respaldo_{date.today():%Y%m%d}_antes_creditos.db")
    if not resp.exists():
        shutil.copy2(RUTA_BD, resp)
    print("Respaldo:", resp.name)
    c.execute("""CREATE TABLE IF NOT EXISTS fotos_concurso (
        foto_id INTEGER PRIMARY KEY, edicion TEXT NOT NULL, version TEXT NOT NULL, par_foto_id INTEGER,
        autor TEXT, titulo TEXT, seudonimo TEXT, categoria TEXT, resultado TEXT, nivel TEXT, fuente TEXT)""")
    c.commit()
    aut = {norm(n): i for i, n in c.execute("SELECT id, nombre FROM autores")}
    for r in plan:
        if r["nivel"] == "REVISAR":
            continue
        c.execute("""INSERT OR REPLACE INTO fotos_concurso VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                  (r["foto_id"], r["edicion"], r["version"], r["par_foto_id"], r["autor"], r["titulo"] or None, r["seudonimo"], r["categoria"], r["resultado"], r["nivel"], r["fuente"]))
        k = norm(r["autor"])
        i = aut.get(k) or next((v for n, v in aut.items() if set(n.split()) <= set(k.split()) and len(n.split()) >= 2), None)
        if i is None:
            i = aut[k] = c.execute("INSERT INTO autores (nombre) VALUES (?)", (r["autor"],)).lastrowid
        c.execute("UPDATE fotos SET autor_id=? WHERE id=? AND autor_id IS NULL", (i, r["foto_id"]))
        c.commit()
    print("Aplicado.")


def main():
    CARPETA.mkdir(exist_ok=True)
    c = sqlite3.connect(RUTA_BD)
    res = resultados()
    p23 = plan_2023(c, res)
    p25, sin = plan_2025(c, res)
    plan = p23 + p25
    correcciones(plan)
    with pd.ExcelWriter(PLAN) as x:
        pd.DataFrame(plan).sort_values(["edicion", "nivel", "foto_id"]).to_excel(x, sheet_name="Plan", index=False)
        pd.DataFrame(sin).drop(columns=["id"]).to_excel(x, sheet_name="Formulario sin foto", index=False)
    print(Counter((r["edicion"], r["nivel"]) for r in plan))
    print("Resultados ligados:", Counter((r["edicion"], r["resultado"]) for r in plan if r["resultado"]))
    print("Plan:", PLAN)
    if not EJECUTAR_REAL:
        print("En seco. Revisar el plan y cambiar EJECUTAR_REAL a True.")
        return
    aplicar(c, plan)


if __name__ == "__main__":
    main()
