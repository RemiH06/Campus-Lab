"""
Agrega especies y fotos a especies.json SIN regenerarlo: parte del archivo publicado y no cambia ninguna foto ni crédito
que ya tenga una especie.

Qué hace:
  1. Sinónimos: si una foto confirmada está con otro nombre de la misma especie (GBIF, iNaturalist), y la especie
     publicada no tiene foto, le pone esa foto. También corrige la errata del nombre publicado si la hay.
  2. Especies nuevas: las que tienen foto confirmada en la BD, nombre aceptado en GBIF y grupo claro (lista NUEVAS,
     revisada a mano el 28-nov; las dudosas se quedan fuera hasta que Remi decida).
  Las fotos siguen la misma regla que generar_datos_especies.py: la ★ primero, luego con autor, luego la más pesada;
  y la regla de Maya (concurso solo con autor, nunca la versión con crédito impreso).

Uso (desde la raíz del repo):
  python web/scripts/agregar_especies.py            plan en seco: dice qué cambiaría
  python web/scripts/agregar_especies.py --real     respalda especies.json, escribe fotos nuevas y el json
Salida: catalogo/salida/liferay_subir/especies/ (fotos nuevas listadas en agregadas_<fecha>.csv)
"""
import argparse
import collections
import csv
import json
import shutil
import sqlite3
import sys
from datetime import date
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(REPO / "web" / "scripts"), str(REPO / "catalogo" / "herramientas" / "rutas_jardines"),
                str(REPO / "catalogo" / "scripts"), str(REPO / "catalogo")]
import guia  # noqa: E402
import generar_datos_especies as G  # noqa: E402

# nombre en la BD -> id de la especie publicada (mismo taxón según GBIF o iNaturalist)
SINONIMOS = {
    "laelia rubescens": ("laelia-rubecens", "Laelia rubescens"),  # la publicada traía la errata "rubecens"
    "astur cooperi": ("accipiter-cooperii", None),  # el gavilán de Cooper pasó de Accipiter a Astur
    "kigelia africana": ("kigelia-pinnata", None),  # ya tiene foto: no cambia
}
# binomio en la BD -> colección. Solo los claros: nombre aceptado, grupo evidente y al menos una foto publicable
NUEVAS = {
    "Aves": ["Charadrius vociferus", "Melanerpes formicivorus", "Piranga flava", "Empidonax oberholseri", "Amazona albifrons",
             "Corthylio calendula"],
    "Insectos": ["Danaus plexippus", "Zerene cesonia", "Echinargus isola", "Stilpnochlora couloniana", "Heraclides rumiko",
                 "Ascia monuste", "Papilio garamas", "Eulaema polychroma", "Dione vanillae", "Acanthocephala alata",
                 "Schistocerca flavofasciata", "Melanoplus differentialis", "Filodes fulvidorsalis", "Epilachna tredecimnotata",
                 "Cecropterus dorantes"],
    "Árboles": ["Plumeria alba", "Carica papaya", "Trema micranthum", "Bauhinia purpurea", "Casuarina cunninghamiana",
                "Albizia julibrissin", "Celtis australis", "Leucaena leucocephala", "Acacia mearnsii"],
    "Suculentas": ["Agave americana", "Agave parryi", "Echeveria elegans", "Euphorbia tirucalli"],
    "Palmas": ["Chamaedorea pochutlensis"],
    # 1-dic (Remi y Maya): colección nueva para lo que no cabe en las demás. Fuera a propósito: árboles por confirmar con
    # Juan Gabriel (Erythrina, Fraxinus americana, Ficus retusa, Cordia gerascanthus, Bauhinia tomentosa, Karwinskia),
    # Hura crepitans (la foto es de capulín), Trichilia americana (conflicto con el Cedro rojo de Luis), orquídeas y
    # suculentas con especialistas, Cucumis y Tropaeolum (revisión de nivel 2), géneros "sp." y sinónimos ya publicados.
    "Biodiversidad general": [
        # plantas de jardín, ornato y huerto
        "Acanthus mollis", "Acmella repens", "Allamanda cathartica", "Amorpha fruticosa", "Argemone ochroleuca",
        "Asclepias curassavica", "Bidens alba", "Bidens pilosa", "Bougainvillea glabra", "Brassica oleracea",
        "Brunfelsia pauciflora", "Calliandra californica", "Cosmos sulphureus", "Cucurbita pepo", "Dahlia coccinea",
        "Dahlia pinnata", "Dianthera secunda", "Euphorbia leucocephala", "Helianthus annuus", "Hibiscus mutabilis",
        "Ipomoea intrapilosa", "Ipomoea purpurea", "Jasminum laurifolium", "Jatropha cuneata", "Lactuca sativa",
        "Lantana camara", "Lavandula dentata", "Mimosa pudica", "Phytolacca icosandra", "Pseudognaphalium californicum",
        "Salvia leucantha", "Stevia viscida", "Tabernaemontana divaricata", "Tagetes lucida", "Taraxacum campylodes",
        "Thunbergia grandiflora", "Trifolium repens", "Zinnia elegans", "Zinnia peruviana", "Ananas comosus",
        "Canna hybrida", "Strelitzia reginae", "Tradescantia sillamontana", "Tradescantia zebrina", "Pteris quadriaurita",
        # mamíferos, arañas, reptiles, anfibios y crustáceos
        "Artibeus jamaicensis", "Didelphis virginiana", "Felis catus", "Otospermophilus variegatus", "Sciurus aureogaster",
        "Tadarida brasiliensis", "Argiope argentata", "Argiope blanda", "Micrathena gracilis", "Misumenops iners",
        "Neoscona oaxacensis", "Physocyclus globosus", "Anolis nebulosus", "Crotalus basiliscus", "Sceloporus albiventris",
        "Craugastor occidentalis", "Lithobates psilonota", "Armadillidium vulgare",
        # hongos
        "Conocybe apala", "Coprinellus disseminatus", "Coprinus comatus", "Heliocybe sulcata", "Lactarius indigo",
    ],
}


def fotos_bd(con):
    """binomio en minúsculas -> fotos confirmadas y publicables (misma consulta que el generador)."""
    filas = con.execute("""
        SELECT f.id, f.ruta_actual, f.ruta_original, f.tamano_bytes, e.nombre_cientifico, e.nombre_comun, a.nombre, p.parte,
               CASE WHEN d.foto_id IS NULL THEN 0 ELSE 1 END
        FROM fotos f JOIN especies e ON e.id = f.especie_id
        LEFT JOIN autores a ON a.id = f.autor_id
        LEFT JOIN partes_arbol_etiquetas p ON p.foto_id = f.id
        LEFT JOIN fotos_destacadas d ON d.foto_id = f.id
        WHERE f.estado = 'usable' AND f.id NOT IN (SELECT foto_id FROM archivos_no_procesables)
          AND COALESCE(f.tomada_en_iteso, 1) != 0""").fetchall()
    por = collections.defaultdict(list)
    for fid, ruta, rori, peso, sci, comun, autor, parte, estrella in filas:
        if G.foto_publicable(rori, autor)[0]:
            por[guia.binomio(sci).lower()].append({"id": fid, "ruta": ruta, "peso": peso or 0, "autor": autor or "",
                                                   "parte": parte, "estrella": estrella, "comun": (comun or "").strip()})
    return por


def elegir(fs, grupo):
    orden = lambda f: (f["estrella"], bool(f["autor"]), f["peso"])  # noqa: E731
    elegidas = {}
    if grupo in ("Árboles", "Palmas"):
        for parte in G.PARTES:
            c = [f for f in fs if f["parte"] == parte]
            if c:
                elegidas[parte] = max(c, key=orden)
    if not elegidas and fs:
        elegidas["general"] = max(fs, key=orden)
    return elegidas


def main(real):
    ruta_json = G.SALIDA / "especies.json"
    datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    especies = datos["especies"]
    por_id = {e["id"]: e for e in especies}
    con = sqlite3.connect(guia.RUTA_BD)
    por = fotos_bd(con)
    espejo = Path(json.loads(guia.RUTA_CONFIG.read_text(encoding="utf-8"))["ruta_espejo_local_fotos"])
    escribir, filas = [], []  # (nombre, ruta de origen), filas del CSV

    def poner(e, fs):
        for parte, f in elegir(fs, e["grupo"]).items():
            nombre = f"{e['id']}-{G.PARTES.get(parte, 'foto')}"
            p = espejo / Path(f["ruta"]).name
            escribir.append((nombre, p if p.exists() else Path(f["ruta"])))
            e["fotos"][parte] = {"f": nombre, "a": f["autor"]}
            filas.append([f"{nombre}.jpg", f["id"], f["autor"], e["sci"], e["grupo"], "nueva" if e.get("_nueva") else "sinónimo"])

    for b, (eid, nombre_ok) in SINONIMOS.items():
        e = por_id[eid]
        if nombre_ok and e["sci"] != nombre_ok:
            print(f"Nombre corregido: {e['sci']} -> {nombre_ok}")
            e["sci"] = nombre_ok
        if e["fotos"]:
            print(f"{e['sci']}: ya tiene foto, no cambia")
        elif por.get(b):
            poner(e, por[b])

    E = {}
    for grupo, lista in NUEVAS.items():
        for sci in lista:
            fs = por.get(sci.lower(), [])
            if not fs:
                print(f"SIN FOTO PUBLICABLE, no se agrega: {sci}")
                continue
            if G.slug(sci) in por_id:  # agregada en una corrida anterior
                continue
            e = {"id": G.slug(sci), "sci": sci, "inat": None, "com": next((f["comun"] for f in fs if f["comun"]), ""), "fam": "", "ori": "",
                 "ras": {}, "n": 0, "jar": {}, "fotos": {}, "grupo": grupo, "_nueva": True}
            E[sci.lower()] = e
    G.completar_desde_inat(E)  # id de iNaturalist, nombre común, familia, linaje; saca de Insectos lo que no es insecto
    for b, e in E.items():
        poner(e, por[b])
        e.pop("_nueva")
        e["com"] = e["com"] or e["sci"]
        especies.append(e)

    print(f"\nEspecies nuevas: {len(E)} {dict(collections.Counter(e['grupo'] for e in E.values()))}")
    print(f"Fotos por escribir: {len(escribir)}")
    for f in filas:
        print("  ", f)
    if not real:
        print("\nPlan en seco: no se escribió nada. Con --real se respalda y se escribe.")
        return
    respaldo = G.SALIDA / f"especies_antes_{date.today():%d%b}.json".lower()
    if not respaldo.exists():
        shutil.copy2(ruta_json, respaldo)
    malas = []
    G.SALIDA.joinpath("fotos").mkdir(exist_ok=True)
    for nombre, ruta in escribir:
        from PIL import Image, ImageOps
        destino = G.SALIDA / "fotos" / f"{nombre}.jpg"
        try:
            with Image.open(ruta) as im:
                im.draft("RGB", (G.LADO, G.LADO))
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((G.LADO, G.LADO), Image.LANCZOS)
                im.save(destino.with_suffix(".tmp"), "JPEG", quality=82, optimize=True, progressive=True)
                destino.with_suffix(".tmp").replace(destino)
        except Exception as err:
            malas.append(nombre)
            print("No se pudo leer:", nombre, ruta, str(err)[:80])
    for e in especies:
        e["fotos"] = {p: v for p, v in e["fotos"].items() if v["f"] not in malas}
    especies.sort(key=lambda e: (e["grupo"], e["sci"]))
    datos["generado"] = date.today().isoformat()
    ruta_json.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with open(G.SALIDA / f"agregadas_{date.today():%Y%m%d}.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["archivo", "foto_id", "autor", "especie", "coleccion", "motivo"])
        w.writerows(f for f in filas if f[0][:-4] not in malas)
    print(f"Escrito. Respaldo en {respaldo.name}. Fallaron: {malas or 'ninguna'}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--real", action="store_true")
    main(ap.parse_args().real)
