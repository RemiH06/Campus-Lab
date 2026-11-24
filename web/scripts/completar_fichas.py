"""
Pasa a especies.json los textos de las fichas viejas que no entraron: las que traían el nombre científico con errata,
las que no están en el inventario ni en la lista de árboles, las palmas y las que nunca se bajaron (nada las enlazaba).

Fuente: el respaldo de Contenidos Web (catalogo/salida/respaldos_liferay/contenidos_web_22nov.json).
Trabaja sobre el especies.json ya generado (no cambia fotos ni créditos existentes) y generar_datos_especies.py lo
llama al final, así que regenerar no pierde estos textos. Solo llena lo vacío; nunca pisa un texto que ya está.

  python web/scripts/completar_fichas.py             plan en seco
  python web/scripts/completar_fichas.py --escribir  actualiza especies.json y escribe mapa_fichas.csv (ficha -> especie)
"""
import collections
import csv
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scraper_fichas as sf  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RESPALDO = REPO / "catalogo" / "salida" / "respaldos_liferay" / "contenidos_web_22nov.json"
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
CARPETAS = {17321058: "Árboles", 19838447: "Palmas", 19849764: "Orquídeas"}
# Fichas con errata en el nombre científico (ortografía, o autores en lugar del epíteto): ID de la ficha -> nombre
CORRECCION = {
    17432316: "Ficus membranacea", 17432537: "Schefflera actinophylla", 17435022: "Psidium sartorianum",
    17435265: "Asteraceae", 17471855: "Erythrina sp.", 17472040: "Erythrina americana", 17477406: "Datura arborea",
    17811470: "Pithecellobium dulce", 17854297: "Ficus elastica", 17854341: "Hura sp.", 17991017: "Citrus × limon",
    17997238: "Eriobotrya japonica", 17997529: "Hibiscus rosa-sinensis", 17999275: "Melia azedarach",
    17999406: "Bauhinia sp.", 18105841: "Tabebuia impetiginosa", 18106306: "Yucca sp.",
    19025048: "Sideroxylon capiri",  # la ficha dice Mastichodendron capiri, su nombre anterior
    19026467: "Erythrina crista-galli", 19839318: "Syagrus romanzoffiana", 19839772: "Phoenix roebelenii",
    18001708: "Roseodendron donnell-smithii", 18001181: "Schinus terebinthifolius", 19241781: "Podocarpus reichei",
}
NO_ES_FICHA = {17429548, 19838594, 19839637, 19871430, 19871575, 19982846, 19984434}  # pruebas, plantillas base y listados
# iNaturalist las une con otra especie que sí está; aquí cada ficha conserva la suya
SIN_UNIR = {"eugenia myrtifolia", "eugenia uniflora"}
RASGOS = [("altura", "altura"), ("tronco", "tronco"), ("estipite", "Estípite"), ("copa", "copa"), ("ramas", "ramas"), ("hojas", "hojas"), ("flores", "flores"),
          ("frutos", "frutos"), ("fruto", "frutos"), ("reproduccion", "Reproducción"), ("distribucion", "Distribución"), ("habitat", "Hábitat"),
          ("estatus_de_proteccion", "Estatus de protección"), ("meses_de_floracion", "Meses de floración"), ("ubicacion", "Ubicación"),
          ("descripcion", "Descripción"), ("sinonimos", "Sinónimos"), ("caracteristicas_generales", "Características generales"),
          ("informacion_adicional", "Información adicional"), ("informacion_adicionales", "Información adicional")]


def plano(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def binomio(s):
    return " ".join(re.sub(r"[;]|\bx\b", " ", plano(s).split("(")[0] if "(" in plano(s).split(" ", 1)[-1] else plano(s)).split()[:2])


def limpio(s):
    s = re.sub(r"\s*Para mayor informaci[oó]n,?\s*consult[ae]r?\s*(a\s+|en\s+)?i?naturalist\s*\.?\s*$", "", s or "", flags=re.I)
    s = re.sub(r"\s+([.,;])(?!\d)", r"\1", re.sub(r"\s+", " ", s)).strip()
    mitad = len(s) // 2
    if len(s) > 40 and s[:mitad].strip() == s[mitad:].strip():  # una ficha trae el mismo texto pegado dos veces
        s = s[:mitad].strip()
    return s if len(s) > 2 else ""


def fichas():
    for i in json.loads(RESPALDO.read_text(encoding="utf-8"))["contenidos"]:
        if i.get("structuredContentFolderId") not in CARPETAS or i["id"] in NO_ES_FICHA:
            continue
        datos = {f["name"]: f["contentFieldValue"].get("data", "") for f in i["contentFields"]}
        campos, _ = sf.parsear(" ".join(str(v) for v in datos.values()))
        yield i["id"], i["title"], datos.get("titulo", ""), CARPETAS[i["structuredContentFolderId"]], campos


def completar(especies, taxon):
    """Completa la lista de especies y devuelve [(id de la ficha, título, id de la especie, qué pasó)]."""
    por_nombre = {binomio(e["sci"]): e for e in especies}
    por_taxon = {e["inat"]: e for e in especies if e["inat"]}
    ids, salida = {e["id"] for e in especies}, []
    for fid, titulo, pagina, grupo, c in fichas():
        sci = CORRECCION.get(fid) or c.get("nombre_cientifico", "")
        if fid not in CORRECCION:
            w = re.sub(r"[;]", " ", sci).split()
            sci = f"{w[0].capitalize()} {w[1].lower()}" if len(w) > 1 else ""
        b = binomio(sci)
        if not b:
            salida.append((fid, titulo, "", "sin nombre científico"))
            continue
        t = taxon.get(b)
        e = por_nombre.get(b) or (por_taxon.get(t) if t and b not in SIN_UNIR else None)
        nuevo = e is None
        if nuevo:
            ident = re.sub(r"[^a-z0-9]+", "-", b).strip("-")
            assert ident not in ids, ident
            ids.add(ident)
            e = {"id": ident, "sci": sci, "inat": None if b == "eugenia myrtifolia" else t, "com": (c.get("nombre_comun") or pagina or sci).strip(),
                 "fam": "", "ori": "", "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": grupo}
            especies.append(e)
            por_nombre[b] = e
        usados = 0
        # Con más de 2 rasgos ya trae su ficha (o la de otra con el mismo nombre): no se mezclan dos textos
        if len([k for k in e["ras"] if k not in ("En el campus", "Nota")]) <= 2:
            for campo, rasgo in RASGOS:
                v = limpio(c.get(campo))
                if v and rasgo not in e["ras"]:
                    e["ras"][rasgo], usados = v, usados + 1
            e["ori"] = e["ori"] or limpio(c.get("lugar_de_origen"))
            e["fam"] = e["fam"] or (c.get("familia") or "").split(" ")[0].capitalize()
        salida.append((fid, titulo, e["id"], "nueva" if nuevo else ("texto agregado" if usados else "ya estaba")))
    return salida


def fotos(especies):
    """Para las especies sin ninguna foto: una por parte, con las mismas reglas que generar_datos_especies.py. Devuelve los JPG escritos."""
    import generar_datos_especies as g
    from PIL import Image, ImageOps
    con = sqlite3.connect(f"file:{Path(g.guia.RUTA_BD).as_posix()}?mode=ro", uri=True)
    espejo = Path(json.loads(g.guia.RUTA_CONFIG.read_text(encoding="utf-8"))["ruta_espejo_local_fotos"])
    tx, por = taxones(), collections.defaultdict(list)
    for fid, ruta, rori, peso, sci, autor, parte, estrella in con.execute("""
            SELECT f.id, f.ruta_actual, f.ruta_original, f.tamano_bytes, e.nombre_cientifico, a.nombre, p.parte, d.foto_id IS NOT NULL
            FROM fotos f JOIN especies e ON e.id = f.especie_id LEFT JOIN autores a ON a.id = f.autor_id
            LEFT JOIN partes_arbol_etiquetas p ON p.foto_id = f.id LEFT JOIN fotos_destacadas d ON d.foto_id = f.id
            WHERE f.estado = 'usable' AND f.id NOT IN (SELECT foto_id FROM archivos_no_procesables) AND COALESCE(f.tomada_en_iteso, 1) != 0"""):
        if g.foto_publicable(rori, autor)[0]:
            b = binomio(sci)
            por[b].append((estrella, bool(autor), peso or 0, fid, ruta, autor or "", parte))
            if b in tx:
                por[tx[b]].append(por[b][-1])
    escritas = []
    (ESPECIES.parent / "fotos").mkdir(exist_ok=True)
    for e in especies:
        fs = [] if e["fotos"] else por.get(binomio(e["sci"])) or (por.get(e["inat"]) if e["inat"] else None) or []
        elegidas = {p: max(f for f in fs if f[6] == p) for p in g.PARTES if any(f[6] == p for f in fs)} if e["grupo"] in ("Árboles", "Palmas") else {}
        if not elegidas and fs:
            elegidas = {"general": max(fs)}
        for parte, f in elegidas.items():
            nombre = f"{e['id']}-{g.PARTES.get(parte, 'foto')}"
            origen, destino = espejo / Path(f[4]).name, ESPECIES.parent / "fotos" / f"{nombre}.jpg"
            if not origen.exists():
                print("  sin copia en el espejo:", nombre, f[3])
                continue
            with Image.open(origen) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((g.LADO, g.LADO), Image.LANCZOS)
                im.save(destino, "JPEG", quality=82, optimize=True, progressive=True)
            e["fotos"][parte] = {"f": nombre, "a": f[5]}
            escritas.append((nombre + ".jpg", f[3], f[5], e["sci"], e["grupo"], "espejo"))
    return escritas


def taxones():
    con = sqlite3.connect(f"file:{(REPO / 'experimentos' / 'bd' / 'campuslab_volumen.db').as_posix()}?mode=ro", uri=True)
    return {binomio(b): t for b, t in con.execute("SELECT binomio, taxon_id FROM inat_nombres_resueltos WHERE taxon_id IS NOT NULL")}


if __name__ == "__main__":
    datos = json.loads(ESPECIES.read_text(encoding="utf-8"))
    antes = len(datos["especies"])
    res = completar(datos["especies"], taxones())
    print(collections.Counter(r[3] for r in res), antes, "->", len(datos["especies"]))
    for r in res:
        if r[3] != "ya estaba":
            print(*r, sep=" | ")
    if "--escribir" in sys.argv:
        import generar_datos_especies as g
        g.completar_desde_inat({e["id"]: e for e in datos["especies"]})  # linaje, familia y nombre común de las nuevas
        nuevas = fotos(datos["especies"])
        print("fotos nuevas:", *[f"{n[0]} (foto {n[1]}, {n[2] or 'sin autor'})" for n in nuevas], sep="\n  ")
        with open(ESPECIES.parent / "lista_subida.csv", "a", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(nuevas)
        datos["especies"].sort(key=lambda e: (e["grupo"], e["sci"]))
        ESPECIES.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        with open(ESPECIES.parent / "mapa_fichas.csv", "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["id", "titulo", "especie", "resultado"])
            w.writerows(res)
        print("Escrito", ESPECIES)
