"""Interacciones entre especies DENTRO del campus, con los datos y el casado de LinNeo.

    python catalogo/scripts/interacciones_linneo.py            # cruza en Pixilate y arma el JSON
    python catalogo/scripts/interacciones_linneo.py --local    # solo rearma el JSON con lo ya bajado

Regla de Remi: si hay que identificar, cargar o crear textos, se usa LinNeo
(`iroFactory/35.LinNeo`). Aquí no se casa nada a mano:

1. Las 650 especies de `especies.json` se casan contra el árbol de GBIF de LinNeo con su propio
   `match.match_taxon` (nombre + reino; si el nombre es sinónimo, va a su aceptado).
2. Los pares de GloBI (`biodiversity_data/globi/pairs.parquet`, CC0) ya los casó LinNeo en
   `v2/enriched/globi_names.parquet`; se repite la consulta de `04_export.interactions` (con su
   filtro de direcciones dudosas) y se quedan los pares donde los DOS lados son del campus:
   - nivel "especie": ambos lados son especies del campus;
   - nivel "genero": un lado es un género que tiene especies en el campus (GloBI solo dio el
     género), el otro es especie o género del campus. Es más débil: se muestra aparte.

Los datos viven en el WSL de Pixilate (`~/srv/linneo`): la parte de DuckDB corre allá
(`--remoto`, la lanza este mismo script por SSH) y regresa un CSV chico.

Salida: `salida/interacciones/` (nombres sin casar, CSV crudo) y
`salida/liferay_subir/especies/interacciones.json` (NO se sube solo).
"""
import csv
import json
import subprocess
import sys
from collections import Counter
from datetime import date
from pathlib import Path

LINNEO = "/home/pixilate2/srv/linneo"
REMOTO_DIR = "C:/Users/Pixilate2/campuslab_interacciones"   # Windows de Pixilate
REMOTO_WSL = "/mnt/c/Users/Pixilate2/campuslab_interacciones"

# Etiquetas de LinNeo (frontend/src/components/Interactions.jsx, LABEL), tal cual:
# [desde el sujeto, desde el objeto]. El orden sirve para poner primero el tipo más específico.
VERBOS = {
    "eats": ["Se alimenta de", "Se alimentan de ella"],
    "pollinates": ["Poliniza a", "La polinizan"],
    "visitsFlowersOf": ["Visita las flores de", "Visitan sus flores"],
    "dispersesSeedsOf": ["Dispersa las semillas de", "Dispersan sus semillas"],
    "parasiteOf": ["Parásito de", "Sus parásitos"],
    "pathogenOf": ["Patógeno de", "Sus patógenos"],
    "vectorOf": ["Vector de", "Sus vectores"],
    "hasHost": ["Vive sobre o dentro de", "Viven sobre o dentro de ella"],
    "mycorrhizaOf": ["Forma micorrizas con", "Hongos que forman micorrizas con ella"],
    "epiphyteOf": ["Crece sobre", "Crecen sobre ella"],
    "mutualistOf": ["Mutualista de", "Sus mutualistas"],
    "symbiontOf": ["Simbionte de", "Sus simbiontes"],
}


# --------------------------------------------------------------------------- Pixilate (WSL)
def remoto():
    sys.path.insert(0, f"{LINNEO}/pipeline")
    import duckdb
    from config import DATA, ENRICHED, TAXA
    from match import load_index, match_taxon

    con = duckdb.connect()
    con.execute("SET memory_limit = '3GB'")
    con.execute("SET threads = 4")
    con.execute(f"""CREATE TEMP TABLE q AS
        SELECT id AS qkey, NULL::BIGINT AS gbif, sci AS name, nullif(reino, '') AS kingdom
        FROM read_json_auto('{REMOTO_WSL}/nombres.json')""")
    load_index(con)
    match_taxon(con, "q")
    # Segundo intento para lo que no casó: el género vigente según iNaturalist (`lin`) con el mismo
    # epíteto (Bucida buceras -> Terminalia buceras). Solo si ese nombre casa sin ambigüedad.
    con.execute("CREATE TEMP TABLE casadas1 AS SELECT * FROM matched")
    con.execute("CREATE TEMP TABLE sin1 AS SELECT * FROM unmatched")
    con.execute(f"""CREATE TEMP TABLE q2 AS
        SELECT id AS qkey, NULL::BIGINT AS gbif, alt AS name, nullif(reino, '') AS kingdom
        FROM read_json_auto('{REMOTO_WSL}/nombres.json')
        WHERE alt IS NOT NULL AND id IN (SELECT qkey FROM sin1)""")
    match_taxon(con, "q2")
    con.execute("""CREATE OR REPLACE TEMP TABLE matched AS
        SELECT * FROM casadas1 UNION ALL SELECT qkey, taxonID, 'inat_genus_' || method FROM matched""")
    con.execute("""CREATE OR REPLACE TEMP TABLE unmatched AS
        SELECT * FROM sin1 WHERE qkey NOT IN (SELECT qkey FROM matched)""")
    con.execute(f"COPY (SELECT * FROM unmatched) TO '{REMOTO_WSL}/sin_casar.csv' (HEADER)")
    # Especies del campus por taxonID, y sus géneros (padre en el árbol de LinNeo).
    con.execute(f"""CREATE TEMP TABLE campus AS
        SELECT m.qkey AS cl_id, m.taxonID, m.method, t.name, t.rank, t.parentID
        FROM matched m JOIN read_parquet('{TAXA.as_posix()}') t USING (taxonID)""")
    con.execute(f"""CREATE TEMP TABLE nodos AS
        SELECT taxonID, cl_id, 'especie' AS nivel FROM campus
        UNION ALL
        SELECT DISTINCT g.taxonID, NULL, 'genero'
        FROM campus c JOIN read_parquet('{TAXA.as_posix()}') g
          ON g.taxonID = c.parentID AND g.rank = 'genus'""")
    con.execute(f"""CREATE TEMP TABLE globi_nodes AS
        SELECT g.source_key AS key, g.taxonID
        FROM read_parquet('{(ENRICHED / 'globi_names.parquet').as_posix()}') g
        WHERE g.taxonID IN (SELECT taxonID FROM nodos)""")
    con.execute(f"""CREATE TEMP TABLE chordata AS
        WITH RECURSIVE c(taxonID) AS (
            SELECT taxonID FROM read_parquet('{TAXA.as_posix()}')
            WHERE rank = 'phylum' AND name = 'Chordata'
            UNION ALL
            SELECT t.taxonID FROM read_parquet('{TAXA.as_posix()}') t JOIN c ON t.parentID = c.taxonID
        ) SELECT taxonID FROM c""")
    # Misma consulta y filtro que 04_export.interactions, restringida a nodos del campus.
    con.execute(f"""COPY (
        SELECT s.taxonID AS s_taxon, o.taxonID AS o_taxon, p.type,
               sum(p.records) AS records, sum(p.refs) AS refs, sum(p.datasets) AS datasets
        FROM read_parquet('{(DATA / 'globi' / 'pairs.parquet').as_posix()}') p
        JOIN globi_nodes s ON s.key = p.subject
        JOIN globi_nodes o ON o.key = p.object
        WHERE s.taxonID <> o.taxonID
          AND NOT (p.type IN ('parasiteOf', 'pathogenOf')
                   AND s.taxonID IN (SELECT taxonID FROM chordata)
                   AND o.taxonID NOT IN (SELECT taxonID FROM chordata))
        GROUP BY ALL
    ) TO '{REMOTO_WSL}/pares.csv' (HEADER)""")
    con.execute(f"""COPY (SELECT n.taxonID, n.cl_id, n.nivel, t.name, t.rank
        FROM nodos n JOIN read_parquet('{TAXA.as_posix()}') t USING (taxonID))
        TO '{REMOTO_WSL}/nodos.csv' (HEADER)""")
    con.execute(f"COPY (SELECT cl_id, taxonID, method, name FROM campus) "
                f"TO '{REMOTO_WSL}/casadas.csv' (HEADER)")
    print("listo")


# --------------------------------------------------------------------------- Aerilate
def ssh(cmd):
    subprocess.run(["ssh", "pixilate", cmd], check=True)


def local(bajar=True):
    repo = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(repo / "catalogo"))
    from comun.rutas import SALIDA  # noqa: E402

    esp_path = SALIDA / "liferay_subir" / "especies" / "especies.json"
    esp = json.loads(esp_path.read_text(encoding="utf-8"))["especies"]
    out = SALIDA / "interacciones"
    out.mkdir(exist_ok=True)

    if bajar:
        def alterno(e):
            partes, lin = e["sci"].split(), e.get("lin") or []
            if len(partes) == 2 and len(lin) == 6 and lin[5] != partes[0]:
                return f"{lin[5]} {partes[1]}"
            return None
        nombres = [{"id": e["id"], "sci": e["sci"].replace("× ", ""), "alt": alterno(e),
                    "reino": (e.get("lin") or [""])[0]} for e in esp]
        (out / "nombres.json").write_text(json.dumps(nombres, ensure_ascii=False), encoding="utf-8")
        ssh(f"New-Item -ItemType Directory -Force {REMOTO_DIR} | Out-Null")
        subprocess.run(["scp", "-q", str(out / "nombres.json"), __file__,
                        f"pixilate:{REMOTO_DIR}/"], check=True)
        ssh(f"wsl -d Debian -- {LINNEO}/.venv/bin/python {REMOTO_WSL}/{Path(__file__).name} --remoto")
        for f in ("pares.csv", "nodos.csv", "casadas.csv", "sin_casar.csv"):
            subprocess.run(["scp", "-q", f"pixilate:{REMOTO_DIR}/{f}", str(out / f)], check=True)

    leer = lambda f: list(csv.DictReader(open(out / f, encoding="utf-8")))  # noqa: E731
    por_id = {e["id"]: e for e in esp}
    casadas = leer("casadas.csv")
    taxon_a_cl = {}
    for r in casadas:
        taxon_a_cl.setdefault(r["taxonID"], []).append(r["cl_id"])
    generos = {}  # taxonID de género -> especies del campus en él
    nodos = {r["taxonID"]: r for r in leer("nodos.csv")}
    for r in casadas:
        g = por_id[r["cl_id"]]["sci"].split()[0]
        for t, n in nodos.items():
            if n["nivel"] == "genero" and n["name"] == g:
                generos.setdefault(t, set()).add(r["cl_id"])

    reino = lambda ids: (por_id[ids[0]].get("lin") or [""])[0]  # noqa: E731
    juntos = {}  # (s, o) -> par con todos sus tipos
    for p in leer("pares.csv"):
        s_es, o_es = taxon_a_cl.get(p["s_taxon"]), taxon_a_cl.get(p["o_taxon"])
        s = s_es or sorted(generos.get(p["s_taxon"], []))
        o = o_es or sorted(generos.get(p["o_taxon"], []))
        if not s or not o:
            continue
        sn, on, t = nodos[p["s_taxon"]]["name"], nodos[p["o_taxon"]]["name"], p["type"]
        # Limpieza revisada a ojo (2-dic): una planta no come, poliniza, visita flores ni
        # dispersa semillas de un animal (filas al revés de GloBI: "guayabo come mosca",
        # "aceitilla visita las flores de la monarca"), y un animal "vector de" una planta es
        # quien lleva su semilla (murciélago frugívoro), no un vector de enfermedad.
        if (t in ("eats", "pollinates", "visitsFlowersOf", "dispersesSeedsOf")
                and reino(s) == "Plantae" and reino(o) == "Animalia"):
            s, o, sn, on = o, s, on, sn
        if t in ("parasiteOf", "pathogenOf") and reino(s) == "Plantae" and reino(o) == "Animalia":
            continue  # "Ipomoea parásita de aves": sin dirección segura, fuera
        if t == "vectorOf" and reino(s) == "Animalia" and reino(o) == "Plantae":
            t = "dispersesSeedsOf"
        nivel = "especie" if s_es and o_es else "genero"
        k = (tuple(s), tuple(o), nivel)
        x = juntos.setdefault(k, {"s": s, "o": o, "nivel": nivel, "sn": sn, "on": on,
                                  "t": [], "reg": 0, "refs": 0})
        if t not in x["t"]:
            x["t"].append(t)
        x["reg"] += int(p["records"])
        x["refs"] = max(x["refs"], int(p["refs"]))
    pares = list(juntos.values())
    for x in pares:  # el tipo más específico primero (parasita antes que "vive sobre")
        x["t"].sort(key=lambda t: list(VERBOS).index(t))
    pares.sort(key=lambda x: (x["nivel"] != "especie", -x["refs"], -x["reg"]))

    sin = leer("sin_casar.csv")
    (out / "sin_casar_resumen.txt").write_text(
        "\n".join(f"{r['qkey']}\t{r['name']}\t{r['reason']}" for r in sin), encoding="utf-8")
    doc = {
        "generado": date.today().isoformat(),
        "fuente": "GloBI (Global Biotic Interactions, Zenodo 10.5281/zenodo.22691479, CC0), "
                  "casado con LinNeo sobre el GBIF Backbone 2023-08-28",
        "verbos": VERBOS,
        "pares": pares,
    }
    (out / "interacciones.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1),
                                           encoding="utf-8")

    # Versión para el sitio (fragmento interacciones-especie): solo nivel especie, compacta.
    sitio = {
        "generado": doc["generado"], "fuente": doc["fuente"],
        "pares": [[s, o, p["t"], p["refs"]] for p in pares if p["nivel"] == "especie"
                  for s in p["s"] for o in p["o"] if s != o],
    }
    (SALIDA / "liferay_subir" / "especies" / "interacciones.json").write_text(
        json.dumps(sitio, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    cuenta = Counter(p["nivel"] for p in pares)
    tipos = Counter((p["nivel"], p["t"][0]) for p in pares)
    con_par = {i for p in pares if p["nivel"] == "especie" for i in p["s"] + p["o"]}
    print(f"Casadas con LinNeo: {len(casadas)} de {len(esp)} "
          f"({Counter(r['method'] for r in casadas)}); sin casar: {len(sin)}")
    print(f"Pares: {dict(cuenta)}; especies con al menos un par de especie: {len(con_par)}")
    for (n, t), c in sorted(tipos.items(), key=lambda x: -x[1]):
        print(f"  {n:8} {t:18} {c}")
    print(f"Escrito: {out / 'interacciones.json'}")


if __name__ == "__main__":
    if "--remoto" in sys.argv:
        remoto()
    else:
        local(bajar="--local" not in sys.argv)
