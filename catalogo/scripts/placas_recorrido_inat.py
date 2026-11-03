# -*- coding: utf-8 -*-
"""Placa de cada foto del recorrido 2026 por especie (iNaturalist) + distancia, y revisión de las huérfanas.

Método acordado con Remi (3-nov):
  1. iNaturalist (visión por computadora, con el GPS de la foto) sugiere especies para TODAS las fotos del día.
  2. Cada foto va a la placa del ArcGIS, dentro de RADIO_M, cuya especie mejor coincide con iNaturalist
     (especie = score completo, mismo género = la mitad; solo cuenta una sugerencia con score >= UMBRAL_SCORE).
     Empate: la más cercana.
  3. Al final, las fotos sin coincidencia (huérfanas) se proponen para la placa SIN FOTOS más cercana
     (a lo más RADIO_HUERFANA_M); esas propuestas, y las coincidencias que contradicen una especie ya
     confirmada, van a la hoja de revisión.

Uso (desde esta carpeta):
  python placas_recorrido_inat.py inat 2026-11-03   consulta iNaturalist (token fresco en config_local.json,
                                                    dura 24 h; resumible, guarda en inaturalist_intentos)
  python placas_recorrido_inat.py plan 2026-11-03   plan en seco + hoja de revisión en
                                                    salida/inventario_arboles/recorrido_2026/
  Con EJECUTAR_REAL = True, `plan` además aplica las COINCIDE (resumible, no duplica; nunca pisa un rechazo).
"""
import base64
import io
import json
import sqlite3
import sys
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd
import requests
from PIL import Image, ImageOps

EJECUTAR_REAL = False

RADIO_M = 12            # X: hasta dónde se busca la placa que coincide
UMBRAL_SCORE = 10       # score mínimo (0-100) de la sugerencia de iNaturalist para contar como coincidencia
PESO_GENERO = 0.5       # coincidencia solo de género vale la mitad
RADIO_HUERFANA_M = 20   # huérfana → placa sin fotos más cercana, si está a lo más a esto
PAUSA_S = 1.0           # 18-sep: con 0.3 s la API respondió 429
GRUPO = "recorrido_2026"
URL_SCORE = "https://api.inaturalist.org/v1/computervision/score_image"

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # catalogo/, para importar comun/
from comun.bd import resolver_ruta_legible  # noqa: E402
from comun.rutas import RUTA_BD, cargar_config  # noqa: E402
from alta_recorrido_2026 import DATOS, FUENTE, INICIALES, INVENTARIO, PENDIENTES, binomio, distancia  # noqa: E402

CARPETA = INVENTARIO / "recorrido_2026"


def fotos_del_dia(c, fecha):
    return c.execute("""
        SELECT f.id, f.ruta_actual, f.estado, f.especie_id, e.nombre_cientifico, o.ruta_relativa,
               fp.placa, fp.liga, fp.distancia_m
        FROM fotos f JOIN fotos_originales o ON o.foto_id = f.id AND o.fuente = ?
        LEFT JOIN especies e ON e.id = f.especie_id
        LEFT JOIN fotos_placa fp ON fp.foto_id = f.id
        WHERE o.ruta_relativa LIKE ? ORDER BY o.ruta_relativa""", (FUENTE, f"{fecha}/%")).fetchall()


def gps_de(fecha):
    """Nombre de archivo -> (lat, lon) desde el CSV de SW Maps de esa fecha."""
    import csv
    carpeta = Path(cargar_config(obligatorio=True)["ruta_fotos_recorrido"]) / fecha / "extraido"
    return {r["Photo File"]: (float(r["Latitude"]), float(r["Longitude"]))
            for r in csv.DictReader(open(next(carpeta.glob("*_PHOTOS.csv")), encoding="utf-8-sig"))}


# ---------------------------------------------------------------- 1. consultar iNaturalist
def consultar(c, fecha):
    token = cargar_config(obligatorio=True).get("inaturalist_token", "")
    if requests.get("https://api.inaturalist.org/v1/users/me", headers={"Authorization": f"Bearer {token}"},
                    timeout=20).status_code != 200:
        raise SystemExit("Token de iNaturalist vencido: saca uno en https://www.inaturalist.org/users/api_token "
                         "y ponlo en inaturalist_token de catalogo/config_local.json")
    gps = gps_de(fecha)
    hechas = {r[0] for r in c.execute("SELECT foto_id FROM inaturalist_intentos WHERE grupo = ?", (GRUPO,))}
    fotos = [f for f in fotos_del_dia(c, fecha) if f[0] not in hechas]
    print(f"{len(fotos)} fotos por consultar ({len(hechas)} ya hechas)")
    for i, (foto_id, ruta_actual, *_rest, rel, _p, _l, _d) in enumerate(fotos, 1):
        img = ImageOps.exif_transpose(Image.open(resolver_ruta_legible(ruta_actual))).convert("RGB")
        img.thumbnail((1024, 1024))
        buf = io.BytesIO(); img.save(buf, "JPEG", quality=85)
        lat, lon = gps[Path(rel).name]
        for intento in range(3):
            r = requests.post(URL_SCORE, headers={"Authorization": f"Bearer {token}"}, timeout=40,
                              files={"image": ("foto.jpg", buf.getvalue(), "image/jpeg")},
                              data={"lat": lat, "lng": lon, "observed_on": fecha})
            if r.status_code == 429 and intento < 2:
                time.sleep(60); continue
            r.raise_for_status(); break
        res = r.json().get("results", [])[:10]
        mejor = res[0] if res else None
        c.execute("INSERT OR REPLACE INTO inaturalist_intentos (foto_id, grupo, nombre_sugerido, score, taxon_id, raw) "
                  "VALUES (?, ?, ?, ?, ?, ?)",
                  (foto_id, GRUPO, mejor["taxon"]["name"] if mejor else None,
                   mejor.get("combined_score") if mejor else None, mejor["taxon"]["id"] if mejor else None,
                   json.dumps(res, ensure_ascii=False)))
        c.commit()  # una foto a la vez
        print(f"  {i}/{len(fotos)} {Path(rel).name}: {mejor['taxon']['name'] if mejor else '-'}")
        time.sleep(PAUSA_S)


# ---------------------------------------------------------------- 2. asignar
def nombre_vigente(c):
    """Binomio del inventario -> nombre vigente en iNaturalist (une sinónimos como Podocarpus reichei)."""
    return {b.lower(): (n or b).lower() for b, n in c.execute("SELECT binomio, nombre_inat FROM inat_nombres_resueltos")}


def coincidencia(sugerencias, especie_placa, vigente):
    """Mejor score de las sugerencias de iNat contra la especie de la placa: (score ponderado, nivel, nombre)."""
    obj = vigente.get(binomio(especie_placa), binomio(especie_placa))
    if not obj:
        return 0, "", ""
    mejor = (0, "", "")
    for s in sugerencias:
        score = s.get("combined_score") or 0
        nombre = vigente.get(s["taxon"]["name"].lower(), s["taxon"]["name"].lower())
        if score < UMBRAL_SCORE:
            continue
        if s["taxon"]["rank"] in ("species", "subspecies", "variety", "hybrid") and " ".join(nombre.split()[:2]) == obj:
            cand = (score, "especie", s["taxon"]["name"])
        elif nombre.split()[0] == obj.split()[0]:
            cand = (score * PESO_GENERO, "genero", s["taxon"]["name"])
        else:
            continue
        mejor = max(mejor, cand)
    return mejor


def asignar(fotos, intentos, gps, arboles, vigente):
    """Devuelve una fila de plan por foto. `intentos`: foto_id -> lista de sugerencias de iNaturalist."""
    plan = []
    for f in fotos:
        foto_id, _ruta, estado, _esp_id, especie_actual, rel, placa_actual, _liga, _dist = f
        la, lo = gps[Path(rel).name]
        sug = intentos.get(foto_id, [])
        cerca = sorted((distancia(la, lo, a["lat"], a["lon"]), p) for p, a in arboles.items())
        cand = []
        for d, p in cerca:
            if d > RADIO_M:
                break
            s, nivel, nombre = coincidencia(sug, arboles[p]["cien"], vigente)
            if s > 0:
                cand.append((-s, d, p, nivel, nombre))
        top = "; ".join(f"{s['taxon']['name']} {s.get('combined_score', 0):.0f}" for s in sug[:3])
        fila = {"foto_id": foto_id, "Foto": Path(rel).name, "Estado BD": estado, "Especie BD": especie_actual or "",
                "Placa antes": placa_actual or "", "iNaturalist (top 3)": top, "Lat": la, "Lon": lo,
                "Cercanas": "; ".join(f"{p} {arboles[p]['comun']} {d:.0f} m" for d, p in cerca[:3])}
        if cand:
            s, d, p, nivel, nombre = min(cand)
            fila |= {"Accion": "COINCIDE", "Placa": p, "Especie placa": arboles[p]["cien"], "Común placa": arboles[p]["comun"],
                     "Distancia (m)": round(d, 1), "Coincide por": f"{nivel}: {nombre} ({-s:.0f})"}
            if especie_actual and binomio(especie_actual) != binomio(arboles[p]["cien"]):
                fila["Accion"] = "CONFLICTO"  # contradice una especie ya confirmada: a revisión, no se toca
            elif p in PENDIENTES:
                fila["Accion"] = "PENDIENTE"
        elif estado == "usable" and placa_actual:
            # confirmada en campo (placa marcada, liga inequívoca): iNat no la contradice, se queda
            a = arboles.get(placa_actual, {})
            fila |= {"Accion": "SE QUEDA", "Placa": placa_actual, "Especie placa": a.get("cien", ""), "Común placa": a.get("comun", ""),
                     "Distancia (m)": _dist, "Coincide por": "confirmada en campo; iNaturalist no coincide con ninguna placa cercana"}
        else:
            fila |= {"Accion": "HUERFANA", "Placa": "", "Coincide por": "ninguna placa a <= %d m coincide" % RADIO_M}
        plan.append(fila)
    # 3. huérfanas → placa sin fotos más cercana (sin fotos = ninguna foto del día quedó en ella)
    con_fotos = {r["Placa"] for r in plan if r["Placa"]}
    for r in plan:
        if r["Accion"] != "HUERFANA":
            continue
        libres = sorted((distancia(r["Lat"], r["Lon"], a["lat"], a["lon"]), p) for p, a in arboles.items() if p not in con_fotos)
        if libres and libres[0][0] <= RADIO_HUERFANA_M:
            d, p = libres[0]
            r |= {"Accion": "PROPUESTA", "Placa": p, "Especie placa": arboles[p]["cien"], "Común placa": arboles[p]["comun"],
                  "Distancia (m)": round(d, 1), "Coincide por": "placa sin fotos más cercana (revisar)"}
        else:
            r["Coincide por"] += "; sin placa sin fotos cerca (¿árbol nuevo?)"
    return plan


def hoja_revision(plan, fotos_por_id, destino):
    """HTML autónomo con lo que hay que revisar; 'Copiar decisiones' da un JSON para pegar en el chat."""
    tarjetas = []
    for r in plan:
        if r["Accion"] not in ("PROPUESTA", "CONFLICTO", "HUERFANA"):
            continue
        img = ImageOps.exif_transpose(Image.open(resolver_ruta_legible(fotos_por_id[r["foto_id"]]))).convert("RGB")
        img.thumbnail((520, 520)); buf = io.BytesIO(); img.save(buf, "JPEG", quality=70)
        tarjetas.append({k: (None if pd.isna(v) else v) for k, v in r.items() if k in (
            "foto_id", "Foto", "Accion", "Placa", "Común placa", "Especie placa", "Distancia (m)", "Coincide por",
            "iNaturalist (top 3)", "Cercanas", "Especie BD")} | {"img": base64.b64encode(buf.getvalue()).decode()})
    html = PLANTILLA.replace("/*DATOS*/[]", json.dumps(tarjetas, ensure_ascii=False))
    destino.write_text(html, encoding="utf-8")
    return len(tarjetas)


def aplicar(c, plan, arboles, fecha):
    rechazadas = {r[0] for r in c.execute("SELECT foto_id FROM identificaciones_revisadas WHERE decision = 'rechazada'")}
    especies = {}
    for i, n in c.execute("SELECT id, nombre_cientifico FROM especies"):
        especies.setdefault(binomio(n), i)
    for r in plan:
        if r["Accion"] != "COINCIDE":
            continue
        a = arboles[r["Placa"]]
        c.execute("""INSERT INTO fotos_placa (foto_id, placa, zona, liga, distancia_m, fuente, fecha) VALUES (?, ?, ?, 'INAT', ?, ?, ?)
                     ON CONFLICT(foto_id) DO UPDATE SET placa = excluded.placa, zona = excluded.zona, liga = 'INAT',
                     distancia_m = excluded.distancia_m, fuente = excluded.fuente""",
                  (r["foto_id"], r["Placa"], a["zona"], r["Distancia (m)"], f"iNaturalist + GPS ({r['Coincide por']})", fecha))
        if r["Estado BD"] != "usable" and r["foto_id"] not in rechazadas:
            esp_id = especies.get(binomio(a["cien"]))
            if esp_id is None:
                c.execute("""INSERT OR IGNORE INTO especies (nombre_cientifico, nombre_comun, grupo, sugerido_por, fuente_validacion)
                             VALUES (?, ?, 'arboles', 'inventario ArcGIS 2014-2018', 'recorrido 2026 (iNaturalist + placa)')""",
                          (a["cien"], a["comun"]))
                esp_id = c.execute("SELECT id FROM especies WHERE nombre_cientifico = ?", (a["cien"],)).fetchone()[0]
                especies[binomio(a["cien"])] = esp_id
            c.execute("UPDATE fotos SET especie_id = ?, estado = 'usable' WHERE id = ?", (esp_id, r["foto_id"]))
            c.execute("""INSERT INTO identificaciones_revisadas (foto_id, especie_sugerida, decision, revisor, fecha)
                         VALUES (?, ?, 'confirmada (iNaturalist + placa, recorrido 2026)', ?, datetime('now'))""",
                      (r["foto_id"], a["cien"], f"auto (iNat + GPS a <= {RADIO_M} m, {INICIALES} en campo {fecha})"))
            c.execute("UPDATE especimen_embeddings SET genero = ? WHERE foto_id = ?", (a["cien"].split()[0], r["foto_id"]))
        c.commit()  # una foto a la vez


def plan_del_dia(c, fecha):
    fotos = fotos_del_dia(c, fecha)
    intentos = {fid: json.loads(raw or "[]") for fid, raw in c.execute(
        "SELECT foto_id, raw FROM inaturalist_intentos WHERE grupo = ?", (GRUPO,))}
    faltan = [f[0] for f in fotos if f[0] not in intentos]
    if faltan:
        raise SystemExit(f"Faltan {len(faltan)} fotos por consultar en iNaturalist: corre primero `inat {fecha}`")
    arboles = {a["placa"]: a | {"zona": z["nombre"]} for z in json.loads(DATOS.read_text(encoding="utf-8"))["jardines"]
               for a in z["arboles"] if a["lat"] is not None}
    plan = asignar(fotos, intentos, gps_de(fecha), arboles, nombre_vigente(c))
    df = pd.DataFrame(plan)
    df.sort_values(["Accion", "Placa"]).to_excel(CARPETA / f"Plan_Placas_iNat_{fecha}.xlsx", index=False)
    n = hoja_revision(plan, {f[0]: f[1] for f in fotos}, CARPETA / f"Revisar_placas_{fecha}.html")
    print(df.Accion.value_counts().to_string())
    print(f"Placas con fotos: {df[df.Accion == 'COINCIDE'].Placa.nunique()}; tarjetas a revisar: {n}")
    print(f"Plan: {CARPETA / f'Plan_Placas_iNat_{fecha}.xlsx'}\nRevisión: {CARPETA / f'Revisar_placas_{fecha}.html'}")
    if EJECUTAR_REAL:
        aplicar(c, plan, arboles, fecha)
        print("Aplicadas las COINCIDE.")
    else:
        print("En seco. Revisar el plan y cambiar EJECUTAR_REAL a True para aplicar las COINCIDE.")


PLANTILLA = """<!doctype html><html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisar placas</title><style>
:root{--papel:#f3f4ec;--papel-2:#e6e9dc;--tinta:#183224;--tinta-2:#45594c;--linea:#c3c9b6;--violeta:#7a2d8a;--rojo:#b3263f}
*{box-sizing:border-box}body{margin:0;background:var(--papel);color:var(--tinta);font:16px/1.4 system-ui,sans-serif}
header{position:sticky;top:0;background:var(--papel);border-bottom:1px solid var(--linea);padding:10px 16px;display:flex;gap:12px;align-items:center;flex-wrap:wrap}
h1{font-size:1.1rem;margin:0;flex:1}main{padding:16px;display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr))}
.t{border:1px solid var(--linea);border-radius:10px;overflow:hidden;background:var(--papel)}.t img{width:100%;display:block;max-height:420px;object-fit:contain;background:var(--papel-2)}
.c{padding:10px 12px;display:grid;gap:6px}.c b{font-size:1.05rem}.n{color:var(--tinta-2);font-size:.9rem;margin:0}.a{color:var(--rojo);font-weight:700}
.op{display:flex;flex-wrap:wrap;gap:6px}button,input{font:inherit;min-height:44px;border:1px solid var(--tinta-2);border-radius:8px;background:var(--papel);color:var(--tinta);padding:6px 10px}
button[aria-pressed=true]{background:var(--tinta);color:var(--papel)}input{width:8em}:focus-visible{outline:3px solid var(--violeta);outline-offset:2px}
#copiar{background:var(--tinta);color:var(--papel)}</style></head><body>
<header><h1>Revisar placas del recorrido</h1><span id="cuenta" class="n"></span><button id="copiar">Copiar decisiones</button></header><main id="m"></main>
<script>
const T=/*DATOS*/[];const dec={};const m=document.getElementById("m");
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function cuenta(){document.getElementById("cuenta").textContent=Object.keys(dec).length+" de "+T.length+" decididas"}
T.forEach(t=>{const d=document.createElement("article");d.className="t";
 const prop=t.Placa?`Propuesta: placa <b>${esc(t.Placa)}</b> · ${esc(t["Común placa"])} <i>${esc(t["Especie placa"])}</i> · ${esc(t["Distancia (m)"])} m`:"Sin placa propuesta";
 d.innerHTML=`<img alt="Foto ${esc(t.Foto)}" src="data:image/jpeg;base64,${t.img}"><div class="c"><span class="a">${esc(t.Accion)}</span><span>${prop}</span>
 <p class="n">${esc(t["Coincide por"])}${t["Especie BD"]?" · confirmada antes como "+esc(t["Especie BD"]):""}</p><p class="n">iNaturalist: ${esc(t["iNaturalist (top 3)"])}</p>
 <p class="n">Cercanas: ${esc(t.Cercanas)} · ${esc(t.Foto)}</p><div class="op">
 ${t.Placa?'<button data-d="aceptar">Aceptar propuesta</button>':""}<button data-d="nuevo">Árbol nuevo</button><button data-d="descartar">No es árbol / descartar</button>
 <input placeholder="Otra placa" inputmode="numeric" aria-label="Otra placa para la foto ${esc(t.Foto)}"></div></div>`;
 const bs=d.querySelectorAll("button"),inp=d.querySelector("input");
 const marcar=(v,b)=>{bs.forEach(x=>x.setAttribute("aria-pressed",x===b));dec[t.foto_id]=v;cuenta()};
 bs.forEach(b=>b.onclick=()=>{inp.value="";marcar(b.dataset.d==="aceptar"?{placa:t.Placa}:{decision:b.dataset.d},b)});
 inp.oninput=()=>{if(inp.value.trim())marcar({placa:inp.value.trim()},null);else{delete dec[t.foto_id];cuenta()}};m.append(d)});
cuenta();document.getElementById("copiar").onclick=()=>{const s=JSON.stringify(dec);navigator.clipboard.writeText(s).then(()=>alert("Copiado: pégalo en el chat"),()=>prompt("Copia esto:",s))};
</script></body></html>"""


def main():
    modo, fecha = sys.argv[1], sys.argv[2]
    c = sqlite3.connect(RUTA_BD)
    if modo == "inat":
        consultar(c, fecha)
    elif modo == "plan":
        plan_del_dia(c, fecha)
    else:
        raise SystemExit("Modo: inat | plan")


if __name__ == "__main__":
    main()
