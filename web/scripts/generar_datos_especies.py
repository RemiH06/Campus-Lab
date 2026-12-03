"""
Genera el archivo único de especies del sitio, con todas las colecciones:

  especies.json      una fila por especie con su campo grupo (Árboles, Palmas, Aves, Orquídeas, Suculentas,
                     Flores de La Primavera, Insectos). Lo leen Mosaico de especies y la ficha (?id=<especie>).
  fotos/             <especie>-<parte>.jpg a 1600 px como máximo
  lista_subida.csv   qué archivo va a Documentos y Medios, de qué foto salió y su autor
  Reporte_especies.xlsx   lo que quedó fuera y por qué

Uso (desde la raíz del repo):
  python web/scripts/generar_datos_especies.py           plan en seco: cuenta y reporta, no escribe fotos
  python web/scripts/generar_datos_especies.py --fotos   escribe especies.json y las fotos (resumible)

Se puede volver a correr sin perder nada: lo publicado es la base y lo regenerado solo agrega especies nuevas, llena
huecos y actualiza los conteos del inventario (fusion_especies.py). Antes de escribir deja especies_antes_generar_<fecha>.json.

Salida (gitignorada): catalogo/salida/liferay_subir/especies/

No toca arboles.json ni mapa-campus.json: esos dos los usan Mapa 2D y Mapa chico, que unen cada punto del mapa con
la especie por su posición en el archivo.

Regla de Maya (3-nov): las fotos del concurso Naturalista solo se publican con su autor. Mientras no se apliquen los
créditos de catalogo/scripts/creditos_concurso.py, las del concurso sin autor se quedan fuera, igual que las que
llevan el crédito impreso. Al aplicar los créditos basta con volver a correr este script.
"""
import argparse
import collections
import csv
import html
import json
import re
import shutil
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from PIL import Image, ImageOps

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "catalogo" / "herramientas" / "rutas_jardines"))
sys.path.insert(0, str(REPO / "catalogo" / "scripts"))
sys.path.insert(0, str(REPO / "catalogo"))
import guia  # noqa: E402
from inaturalist_iteso import nuestros_nombres  # noqa: E402
from fusion_especies import fusionar, resumen  # noqa: E402

SALIDA = REPO / "catalogo" / "salida" / "liferay_subir" / "especies"
ARBOLES = REPO / "catalogo" / "salida" / "liferay_subir" / "arboles" / "arboles.json"
AVES_HTML = REPO / "web" / "sitio_actual" / "campuslab" / "componentes" / "5157578__AVES_CONTENIDO_HTML.html"
LADO = 1600
LINAJE = ["kingdom", "phylum", "class", "order", "family", "genus"]  # en este orden se guarda "lin" de cada especie
PARTES = {"arbol_completo": "arbol-completo", "tronco": "tronco", "hoja": "hoja", "flor": "flor", "fruto": "fruto"}
GRUPOS = {"aves": "Aves", "orquideas": "Orquídeas", "suculentas": "Suculentas", "flores_primavera": "Flores de La Primavera"}
PALMAS = {  # sacadas de la lista de árboles (Remi, 3-nov). binomio -> nombre común y nota
    "roystonea regia": ("Palma reina", ""), "washingtonia robusta": ("Palma abanico", ""),
    "dypsis lutescens": ("Palma areca", ""), "bismarckia nobilis": ("Palma bismarckia", ""),
    "phoenix canariensis": ("Palma canaria", ""), "phoenix roebelenii": ("Palma canaria enana", ""),
    "syagrus romanzoffiana": ("Palma coco plumoso", ""), "arecastrum romanzoffianum": ("Palma coco plumoso", ""),
    "caryota urens": ("Palma cola de pescado", ""), "dypsis decaryi": ("Palma triangular", ""),
    "ravenala madagascariensis": ("Palma del caminante", "No es una palma en sentido botánico: pertenece a la familia Strelitziaceae, la de las aves del paraíso."),
}
CAMPOS_ORQUIDEA = [("distribucion", "Distribución"), ("habitat", "Hábitat"), ("estatus_de_proteccion", "Estatus de protección"),
                   ("meses_de_floracion", "Meses de floración"), ("ubicacion", "Ubicación"), ("descripcion", "Descripción"),
                   ("sinonimos", "Sinónimos"), ("informacion_adicional", "Información adicional")]


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", guia.norm(s)).strip("-")


def texto(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()


def estatus_aves():
    """binomio -> estatus de la página actual de aves ('Residente', 'Migratoria', 'Residente/Endémica')."""
    t = texto(re.sub(r"<script.*?</script>|<style.*?</style>", " ", AVES_HTML.read_text(encoding="utf-8", errors="replace"), flags=re.S))
    return {guia.binomio(m[0]).lower(): m[1] for m in re.findall(r"([A-Z][a-zñ]+ [a-z-]+) Estatus en ITESO y México:\s*([A-Za-zÁ-úñ/]+)", t)}


def fotos_publicadas():
    """Las tarjetas de las páginas actuales de aves y orquídeas: llave de iNaturalist -> (foto, autor). Esas fotos ya están en
    Documentos y Medios con su crédito, así que cubren a las especies sin foto confirmada sin subir nada nuevo."""
    salida = {}
    for archivo in ("5157578__AVES_CONTENIDO_HTML.html", "19984432__CL_ORQUIDEAS_CONTENIDO_HTML.html"):
        t = (AVES_HTML.parent / archivo).read_text(encoding="utf-8", errors="replace")
        css = dict(re.findall(r"\.(card-body_\d+_\d+)\s*\{[^}]*?background-image:\s*url\([\"']?([^\"')]+)", t))
        for clase, resto in re.findall(r'class="card-body (card-body_\d+_\d+)"(.*?)(?=class="card-body card-body_|$)', t, re.S):
            url, taxon, cred = css.get(clase, ""), re.search(r"taxa/(\d+)", resto), re.search(r'class="txt_fecha"[^>]*>\s*Foto:\s*([^<]*)', resto)
            if not url or not taxon or not cred or "sin_foto" in url:
                continue
            autor = cred[1].strip().rstrip(".")
            if not autor or "identific" in autor.lower() or "sin autor" in autor.lower():
                continue
            f = url.split("/documents/d/campuslab/")[1] if "/documents/d/campuslab/" in url else "/documents/" + url.split("/documents/")[1].split("?")[0]
            salida[f"t{taxon[1]}"] = (f, autor)
    return salida


def consulta_inat(ruta):
    r = urllib.request.Request("https://api.inaturalist.org/v1" + ruta, headers={"User-Agent": "CampusLabITESO/1.0"})
    time.sleep(1)  # la API pide no pasar de un par de consultas por segundo
    return json.loads(urllib.request.urlopen(r, timeout=30).read())["results"]


def completar_desde_inat(E):
    """Llena solo lo vacío: id de iNaturalist, nombre común en español y familia. Guarda lo consultado para no repetirlo."""
    cache_ruta = SALIDA / "inat_taxones.json"
    cache = json.loads(cache_ruta.read_text(encoding="utf-8")) if cache_ruta.exists() else {}
    SALIDA.mkdir(parents=True, exist_ok=True)
    faltan = [e for e in E.values() if not e["inat"] or not e["fam"] or e["com"] in ("", e["sci"]) or e["grupo"] == "Insectos"]
    for e in faltan:
        if e["inat"] or e["sci"] in cache.get("por_nombre", {}):
            continue
        try:
            q = urllib.parse.quote(e["sci"])
            res = [x for x in consulta_inat(f"/taxa?q={q}&rank=species&per_page=3") if x["name"].lower() == e["sci"].lower()]
        except Exception as err:
            print("iNaturalist no respondió:", str(err)[:60])
            break
        cache.setdefault("por_nombre", {})[e["sci"]] = res[0]["id"] if res else None
    for e in faltan:
        e["inat"] = e["inat"] or cache.get("por_nombre", {}).get(e["sci"])
    # el linaje se pide para todas las especies: con él se dibuja el árbol taxonómico de cada colección
    ids = sorted({str(e["inat"]) for e in E.values() if e["inat"] and "lin" not in cache.get("taxones", {}).get(str(e["inat"]), {})})
    for i in range(0, len(ids), 25):
        try:
            res = consulta_inat("/taxa/" + ",".join(ids[i : i + 25]) + "?all_names=true")
        except Exception as err:
            print("iNaturalist no respondió:", str(err)[:60])
            break
        for x in res:
            nombres_es = [n["name"] for n in x.get("names", []) if n.get("locale") in ("es-MX", "es") and n.get("is_valid", True)]
            nombres_es.sort(key=lambda n: 0 if n else 1)
            fam = next((a["name"] for a in x.get("ancestors", []) if a.get("rank") == "family"), "")
            rango = {a.get("rank"): a["name"] for a in x.get("ancestors", [])}
            cache.setdefault("taxones", {})[str(x["id"])] = {"com": nombres_es[0] if nombres_es else "", "fam": fam, "clase": x.get("iconic_taxon_name") or "",
                                                            "lin": [rango.get(r, "") for r in LINAJE]}
    cache_ruta.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    n = [0, 0]
    for e in faltan:
        c = cache.get("taxones", {}).get(str(e["inat"]))
        if not c:
            continue
        if e["com"] in ("", e["sci"]) and c["com"]:
            e["com"], n[0] = c["com"][0].upper() + c["com"][1:], n[0] + 1
        if not e["fam"] and c["fam"]:
            e["fam"], n[1] = c["fam"], n[1] + 1
    print(f"De iNaturalist: {n[0]} nombres comunes y {n[1]} familias")
    for e in E.values():
        lin = cache.get("taxones", {}).get(str(e["inat"]), {}).get("lin")
        if lin and any(lin):
            e["lin"] = lin
    por_genero = {e["lin"][5]: e["lin"] for e in E.values() if e.get("lin") and e["lin"][5]}
    por_familia = {e["lin"][4]: e["lin"] for e in E.values() if e.get("lin") and e["lin"][4]}
    for e in E.values():
        if e.get("lin"):
            continue
        genero = e["sci"].split()[0]
        if genero in por_genero:
            e["lin"] = por_genero[genero]
        elif e["fam"] in por_familia:
            e["lin"] = por_familia[e["fam"]][:5] + [genero]
    print(f"Con linaje taxonómico: {sum(1 for e in E.values() if e.get('lin'))} de {len(E)} (con el heredado de su género o familia)")
    # En Insectos solo quedan los que iNaturalist ubica en la clase Insecta: la etiqueta de la foto dejaba pasar arañas,
    # cochinillas, un murciélago y hasta una orquídea fotografiada con un insecto encima
    fuera = [k for k, e in E.items() if e["grupo"] == "Insectos" and cache.get("taxones", {}).get(str(e["inat"]), {}).get("clase") != "Insecta"]
    for k in fuera:
        del E[k]
    print(f"Fuera de Insectos por no ser insectos: {len(fuera)}")


def cantos_publicados():
    """Los cantos de la página actual de aves: llave de iNaturalist -> {f: ruta en Documentos y Medios, xc: número de xeno-canto}.
    Ya están publicados (y respaldados en SharePoint, 04/Audios de aves (xeno-canto)); solo se usan los del sitio campuslab."""
    t = AVES_HTML.read_text(encoding="utf-8", errors="replace")
    salida = {}
    for resto in re.findall(r'class="card-body card-body_\d+_\d+"(.*?)(?=class="card-body card-body_|$)', t, re.S):
        taxon, src = re.search(r"taxa/(\d+)", resto), re.search(r'<source src="([^"]+\.(?:mp3|wav|ogg|m4a))[^"]*"', resto)
        if not taxon or not src or "/documents/" not in src[1] or "/documents/770373/" in src[1]:  # 770373 es otro sitio y no es público
            continue
        ruta = "/documents/" + src[1].split("/documents/", 1)[1]
        xc = re.search(r"XC(\d+)", ruta)
        salida[f"t{taxon[1]}"] = {"f": ruta, "xc": xc[1] if xc else ""}
        nombre = re.search(r"taxa/\d+-([A-Za-z]+)-([a-z-]+)", resto)  # el enlace trae también el nombre: sirve cuando el número de taxón cambió
        if nombre:
            salida[f"{nombre[1]} {nombre[2]}".lower()] = salida[f"t{taxon[1]}"]
        comun = re.search(r'class="txt_titulo"[^>]*>\s*(?:<[^>]+>\s*)*([^<]+)', resto)
        if comun:
            salida["com:" + guia.norm(texto(comun[1]))] = salida[f"t{taxon[1]}"]
    return salida


def familias(con):
    """especie (id) -> familia y clase, subiendo por el árbol de GBIF."""
    nodo = {k: (r, n, p) for k, r, n, p in con.execute("SELECT gbif_key, rango, nombre_cientifico, gbif_key_padre FROM taxonomia_nodos")}
    salida = {}
    for eid, key in con.execute("SELECT id, gbif_key FROM especies WHERE gbif_key IS NOT NULL"):
        fam = cla = None
        vistos = 0
        while key in nodo and vistos < 12:
            r, n, key2 = nodo[key]
            fam = n if r == "FAMILY" else fam
            cla = n if r == "CLASS" else cla
            key, vistos = key2, vistos + 1
        salida[eid] = (fam, cla)
    return salida


def foto_publicable(ruta_original, autor):
    """(sí o no, motivo). Regla de Maya: concurso solo con autor y nunca la versión con crédito impreso."""
    r = (ruta_original or "").lower()
    if "con credito" in r or "con crédito" in r:
        return False, "crédito impreso"
    if "concurso naturalista" in r and not autor:
        return False, "concurso sin autor"
    return True, ""


def especies_publicadas():
    """El especies.json actual (lo publicado o lo último preparado): la base de la fusión."""
    ruta = SALIDA / "especies.json"
    return json.loads(ruta.read_text(encoding="utf-8"))["especies"] if ruta.exists() else []


def armar(especies):
    """Lo regenerado, con los mismos retoques que lo publicado: nombre común, stickers, textos de fichas viejas y erratas."""
    import completar_fichas  # textos de las fichas viejas que no entran por el inventario ni por las listas
    import corregir_nombres_especies  # erratas de nombre (2-dic): los id no cambian

    con_sticker = {p.stem[:-3] for p in (SALIDA / "stickers").glob("*-st.webp")}  # stickers ya subidos: `<id>-st`
    for e in especies:
        e["com"] = e["com"] or e["sci"]
        if e["id"] in con_sticker:
            e["st"] = 1
    completar_fichas.completar(especies, completar_fichas.taxones())
    corregir_nombres_especies.aplicar(especies, log=lambda *_: None)
    return especies


def construir(escribir):
    con = sqlite3.connect(guia.RUTA_BD)
    con.row_factory = sqlite3.Row
    nombres, _ = nuestros_nombres(con)
    con.row_factory = None
    taxon = {b.lower(): t for b, t in con.execute("SELECT binomio, taxon_id FROM inat_nombres_resueltos WHERE taxon_id IS NOT NULL")}
    llave = lambda b: f"t{taxon[b.lower()]}" if b.lower() in taxon else b.lower()  # noqa: E731
    espejo = Path(json.loads(guia.RUTA_CONFIG.read_text(encoding="utf-8"))["ruta_espejo_local_fotos"])
    fam_cla = familias(con)
    aves_est = estatus_aves()
    fichas = json.loads(guia.FICHAS.read_text(encoding="utf-8"))
    ficha_arbol = {llave(guia.binomio(v["campos"].get("nombre_cientifico", ""))): v["campos"] for v in fichas.values() if v["tipo"] == "arbol"}
    ficha_orq = {llave(guia.binomio(v["campos"].get("nombre_cientifico", ""))): v["campos"] for v in fichas.values() if v["tipo"] == "orquidea"}

    # 1. Las especies de cada colección
    E = {}
    for e in json.loads(ARBOLES.read_text(encoding="utf-8"))["especies"]:
        k = llave(guia.binomio(e["sci"]))
        c = ficha_arbol.get(k, {})
        ras = dict(e["ras"])
        for origen, destino in (("fruto", "frutos"), ("reproduccion", "Reproducción"), ("informacion_adicional", "Información adicional")):
            if c.get(origen) and destino not in ras:
                ras[destino] = c[origen]
        E[k] = {**e, "ras": ras, "fotos": {}, "grupo": "Árboles"}
    for b, (original, grupo, comun, inat) in nombres.items():
        if grupo not in GRUPOS:
            continue
        k = llave(b)
        if k in E:
            continue
        E[k] = {"id": slug(b), "sci": original, "inat": inat or (int(k[1:]) if k[0] == "t" and k[1:].isdigit() else None), "com": (comun or "").strip(),
                "fam": "", "ori": "", "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": GRUPOS[grupo]}
        if grupo == "aves" and aves_est.get(b.lower()):
            E[k]["ras"]["Estatus en el ITESO"] = aves_est[b.lower()]
    for k, c in ficha_orq.items():
        b = guia.binomio(c.get("nombre_cientifico", ""))
        if not b:
            continue
        e = E.setdefault(k, {"id": slug(b), "sci": c.get("nombre_cientifico", "").strip(), "inat": int(k[1:]) if k[0] == "t" and k[1:].isdigit() else None,
                             "com": (c.get("nombre_comun") or "").strip(), "fam": "Orchidaceae", "ori": "", "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": "Orquídeas"})
        e["fam"] = "Orchidaceae"
        e["com"] = e["com"] or (c.get("nombre_comun") or "").strip()
        e["ras"].update({et: c[campo] for campo, et in CAMPOS_ORQUIDEA if c.get(campo) and not c[campo].startswith("Para mayor informaci")})
        e["sci"] = guia.binomio(c.get("nombre_cientifico", "")) or e["sci"]
    with open(REPO / "catalogo" / "listas" / "Palmas_por_jardin.csv", encoding="utf-8") as fh:  # inventario por jardín de iteso.mx (group_id=13064352)
        palmas_por_jardin = list(csv.DictReader(fh))
    for b, (comun, nota) in PALMAS.items():
        k = llave(b)
        if b == "arecastrum romanzoffianum" and llave("syagrus romanzoffiana") in E:
            continue
        e = E.get(k)
        if e:
            e["grupo"] = "Palmas"
        else:
            e = E[k] = {"id": slug(b), "sci": nombres.get(b, (b.capitalize(),))[0].rstrip(";"), "inat": int(k[1:]) if k[0] == "t" and k[1:].isdigit() else None,
                        "com": comun, "fam": "Arecaceae", "ori": "", "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": "Palmas"}
        e["com"], e["sci"] = comun, e["sci"].rstrip(";")
        conteo = [f for f in palmas_por_jardin if f["binomio"] == b]
        if conteo:
            e["n"] = sum(int(f["cantidad"]) for f in conteo)
            e["jar"] = {f["jardin_inventario"]: int(f["cantidad"]) for f in conteo}
            e["ras"]["En el campus"] = f"{e['n']} " + ("ejemplar" if e["n"] == 1 else "ejemplares") + " según el inventario publicado por el ITESO"
        if nota:
            e["fam"] = "Strelitziaceae"
            e["ras"]["Nota"] = nota

    # 2. Las fotos confirmadas
    filas = con.execute("""
        SELECT f.id, f.ruta_actual, f.ruta_original, f.tamano_bytes, f.tipo_sugerido, e.id, e.nombre_cientifico, e.nombre_comun, a.nombre, p.parte,
               CASE WHEN d.foto_id IS NULL THEN 0 ELSE 1 END
        FROM fotos f JOIN especies e ON e.id = f.especie_id
        LEFT JOIN autores a ON a.id = f.autor_id
        LEFT JOIN partes_arbol_etiquetas p ON p.foto_id = f.id
        LEFT JOIN fotos_destacadas d ON d.foto_id = f.id
        WHERE f.estado = 'usable' AND f.id NOT IN (SELECT foto_id FROM archivos_no_procesables)
          AND COALESCE(f.tomada_en_iteso, 1) != 0
    """).fetchall()
    por_especie, fuera = collections.defaultdict(list), collections.Counter()
    tipos = collections.defaultdict(collections.Counter)
    for fid, ruta, rori, peso, tipo, eid, sci, comun, autor, parte, estrella in filas:
        b = guia.binomio(sci)
        if not b or " " not in b or b.endswith(" sp") or b.endswith(" sp."):
            continue
        k = llave(b)
        tipos[k][tipo] += 1
        ok, motivo = foto_publicable(rori, autor)
        if not ok:
            fuera[motivo] += 1
            continue
        por_especie[k].append({"id": fid, "ruta": ruta, "peso": peso or 0, "autor": autor or "", "parte": parte, "estrella": estrella, "eid": eid, "sci": sci, "comun": comun})
    # Insectos: los que GBIF ubica en la clase Insecta o, sin ese dato, casi todas sus fotos son de insecto
    for k, fs in por_especie.items():
        if k in E:
            continue
        cla = fam_cla.get(fs[0]["eid"], (None, None))[1]
        total = sum(tipos[k].values())
        if cla == "Insecta" or (cla is None and tipos[k]["insecto"] / total >= 0.6):
            b = guia.binomio(fs[0]["sci"])
            E[k] = {"id": slug(b), "sci": fs[0]["sci"], "inat": int(k[1:]) if k[0] == "t" and k[1:].isdigit() else None, "com": (fs[0]["comun"] or "").strip(),
                    "fam": "", "ori": "", "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": "Insectos"}
    for k, e in E.items():
        if not e["fam"] and por_especie.get(k):
            e["fam"] = fam_cla.get(por_especie[k][0]["eid"], (None, None))[0] or ""

    completar_desde_inat(E)

    # 3. Una foto por parte (árboles y palmas) o una general: ★, luego con autor, luego la más pesada
    orden = lambda f: (f["estrella"], bool(f["autor"]), f["peso"])  # noqa: E731
    lectura = {}

    def local(f):
        p = espejo / Path(f["ruta"]).name
        if p.exists():
            return p, True
        return Path(f["ruta"]), False

    sub, ids = [], {}
    for k, e in sorted(E.items(), key=lambda t: (t[1]["grupo"], t[1]["sci"])):
        assert e["id"] not in ids, f"id repetido: {e['id']} ({e['sci']} y {ids[e['id']]})"
        ids[e["id"]] = e["sci"]
        fs = por_especie.get(k, [])
        elegidas = {}
        if e["grupo"] in ("Árboles", "Palmas"):
            for parte in PARTES:
                c = [f for f in fs if f["parte"] == parte]
                if c:
                    elegidas[parte] = max(c, key=orden)
        if not elegidas and fs:
            elegidas["general"] = max(fs, key=orden)
        for parte, f in elegidas.items():
            nombre = f"{e['id']}-{PARTES.get(parte, 'foto')}"
            ruta, en_espejo = local(f)
            lectura[nombre] = (ruta, en_espejo)
            e["fotos"][parte] = {"f": nombre, "a": f["autor"]}
            sub.append([f"{nombre}.jpg", f["id"], f["autor"], e["sci"], e["grupo"], "espejo" if en_espejo else "volumen"])

    # Las aves y orquídeas sin foto confirmada toman la que ya publica su página actual (no hay que subirla)
    publicadas = fotos_publicadas()
    reusadas = 0
    for k, e in E.items():
        if e["grupo"] in ("Aves", "Orquídeas") and not e["fotos"] and (f"t{e['inat']}" in publicadas or k in publicadas):
            f, autor = publicadas.get(k) or publicadas[f"t{e['inat']}"]
            e["fotos"]["general"] = {"f": f, "a": autor}
            reusadas += 1
    print(f"Fotos reusadas de las páginas actuales de aves y orquídeas: {reusadas}")
    cantos = cantos_publicados()
    for k, e in E.items():
        c = cantos.get(k) or cantos.get(f"t{e['inat']}") or cantos.get(e["sci"].lower()) or cantos.get("com:" + guia.norm(e["com"]))
        if e["grupo"] == "Aves" and c:
            e["canto"] = c
    # crédito y licencia (y los cantos descargados para las que no tenían) de web/scripts/descargar_cantos.py
    ruta_cantos = SALIDA / "cantos.json"
    extra = json.loads(ruta_cantos.read_text(encoding="utf-8")) if ruta_cantos.exists() else {}
    for e in E.values():
        x = extra.get(e["id"])
        if e["grupo"] != "Aves" or not x:
            continue
        if not e.get("canto") and x.get("f"):
            e["canto"] = {"f": x["f"], "xc": x["xc"]}
        if e.get("canto") and str(e["canto"].get("xc")) == str(x.get("xc")):
            e["canto"]["rec"], e["canto"]["lic"] = x.get("rec", ""), x.get("lic", "")
    print(f"Aves con canto: {sum(1 for e in E.values() if e.get('canto'))}")

    # 4. Reporte y salida
    res = collections.defaultdict(lambda: [0, 0, 0, 0])
    for e in E.values():
        r = res[e["grupo"]]
        r[0] += 1
        r[1] += bool(e["fotos"])
        r[2] += len(e["fotos"])
    for s in sub:
        res[s[4]][3] += s[5] == "volumen"
    print(f"{'Colección':26}{'especies':>9}{'con foto':>9}{'fotos':>7}{'por leer de Y:':>16}")
    for g, r in sorted(res.items()):
        print(f"{g:26}{r[0]:>9}{r[1]:>9}{r[2]:>7}{r[3]:>16}")
    sin_autor = sum(1 for s in sub if not s[2])
    print(f"Total: {len(E)} especies, {len(sub)} fotos ({sin_autor} sin autor en la BD). Fuera por la regla de Maya: {dict(fuera)}")
    if not escribir:
        _, rep = fusionar(especies_publicadas(), armar([dict(e) for e in E.values()]))
        print(resumen(rep))
        print("Plan en seco: no se escribió nada. Con --fotos se escriben especies.json y las fotos.")
        return

    (SALIDA / "fotos").mkdir(parents=True, exist_ok=True)
    errores = []

    def una(par):
        nombre, ruta = par
        destino = SALIDA / "fotos" / f"{nombre}.jpg"
        try:
            with Image.open(ruta) as im:
                im.draft("RGB", (LADO, LADO))  # en JPEG decodifica a menor escala: varias veces más rápido
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((LADO, LADO), Image.LANCZOS)
                temporal = destino.with_suffix(".tmp")
                im.save(temporal, "JPEG", quality=82, optimize=True, progressive=True)
                temporal.replace(destino)
        except Exception as err:  # el catálogo trae archivos dañados; se reportan y la especie queda sin esa foto
            errores.append((nombre, str(err)[:80]))

    faltan = [(n, r) for n, (r, _) in sorted(lectura.items()) if not (SALIDA / "fotos" / f"{n}.jpg").exists()]
    print(f"Fotos por generar: {len(faltan)}", flush=True)
    with ThreadPoolExecutor(6) as ex:
        for i, _ in enumerate(ex.map(una, faltan), 1):
            if i % 50 == 0:
                print(i, "fotos", flush=True)
    malas = {n for n, _ in errores}
    for e in E.values():
        e["fotos"] = {p: v for p, v in e["fotos"].items() if v["f"] not in malas}
    # Lo publicado es la base: la fusión solo agrega y llena huecos (fusion_especies.py). Respaldo antes de escribir.
    especies, rep = fusionar(especies_publicadas(), armar(list(E.values())))
    print(resumen(rep))
    ruta = SALIDA / "especies.json"
    if ruta.exists():
        shutil.copy2(ruta, ruta.with_name(f"especies_antes_generar_{date.today():%Y%m%d}.json"))
    especies.sort(key=lambda e: (e["grupo"], e["sci"]))
    datos = {"generado": date.today().isoformat(), "fuente": "Inventario ArcGIS, fichas del sitio, listas de Campus Lab y fotos confirmadas", "especies": especies}
    ruta.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with open(SALIDA / "lista_subida.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "foto_id", "autor", "especie", "coleccion", "lectura"])
        w.writerows(s for s in sub if s[0][:-4] not in malas)
    print(f"Escrito en {SALIDA}. Errores de lectura: {errores or 'ninguno'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--fotos", action="store_true", help="escribe especies.json y las fotos")
    construir(ap.parse_args().fotos)
