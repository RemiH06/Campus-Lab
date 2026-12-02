"""
Página local para decidir los grupos REVISAR de la fusión de filas repetidas (hoja Revisar de
salida/f3/Plan_Fusion_Catalogo.xlsx; punto 1 del traspaso de SharePoint).

En cada grupo las filas apuntan a archivos idénticos byte por byte: la foto es la misma, lo que cambia es lo que dice
cada fila (especie, autor, grupo de espécimen, crédito del concurso, parte, animal en planta). La página muestra la foto
una vez, una columna por fila con lo que dice (lo distinto resaltado) y, si hay grupos de espécimen, unas miniaturas
de cada grupo para ver si son el mismo ejemplar. Opciones por grupo:
  - "Gana la fila N": se fusiona y en lo que no coincide manda esa fila (la otra solo llena huecos).
  - "Mismo espécimen": además de fusionar, los grupos de espécimen se unen en uno (nadie sale de su grupo).
  - "No fusionar": se quedan las filas como están.
Los datos se leen de la BD de hoy (no del Excel, que es anterior a la Fototeca del 1-dic). Miniaturas del espejo
local, sin red. Las decisiones se guardan en el navegador y salen con "Descargar decisiones" (decisiones_fusion.json).
Aplicar: python revision_fusion.py --aplicar decisiones_fusion.json [--real]  (usa aplicar_grupo de
fusionar_repetidas_catalogo.py; necesita la red del ITESO solo para mover los archivos a la cuarentena, que se hace
aparte con ese mismo script).

Uso: python catalogo/scripts/revision_fusion.py   -> salida/f3/revision_fusion/index.html
"""
import argparse
import collections
import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pandas as pd
from PIL import Image, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comun.rutas import RUTA_BD, SALIDA  # noqa: E402

PLAN = SALIDA / "f3" / "Plan_Fusion_Catalogo.xlsx"
DESTINO = SALIDA / "f3" / "revision_fusion"
CONFIG = Path(__file__).resolve().parents[1] / "config_local.json"


def grupos_del_plan():
    ws = openpyxl.load_workbook(PLAN, read_only=True)["Revisar"]
    g = collections.defaultdict(lambda: {"ids": set(), "queda": None, "motivo": ""})
    for fila in list(ws.iter_rows(values_only=True))[1:]:
        h, _, motivo, se_va, queda = fila[:5]
        g[h]["ids"] |= {se_va, queda}
        g[h]["queda"], g[h]["motivo"] = queda, motivo
    return g


def miniatura(espejo, ruta, destino):
    if destino.exists():
        return True
    origen = espejo / Path(ruta).name
    if not origen.exists():
        return False
    try:
        with Image.open(origen) as im:
            im.draft("RGB", (640, 640))
            im = ImageOps.exif_transpose(im).convert("RGB")
            im.thumbnail((640, 640))
            im.save(destino, "JPEG", quality=78)
        return True
    except Exception:
        return False


def datos(con, ids):
    q = ",".join("?" * len(ids))
    fotos = {r[0]: r for r in con.execute(f"""
        SELECT f.id, f.estado, e.nombre_cientifico, a.nombre, f.ruta_actual, f.ruta_original
        FROM fotos f LEFT JOIN especies e ON e.id = f.especie_id LEFT JOIN autores a ON a.id = f.autor_id
        WHERE f.id IN ({q})""", ids)}
    extra = {}
    for t, sql in {
        "grupo": f"SELECT foto_id, grupo_id FROM especimen_grupos_confirmados WHERE foto_id IN ({q})",
        "concurso": f"SELECT foto_id, edicion || ' · ' || COALESCE(autor, 'sin autor') || ' · ' || COALESCE(titulo, 'sin título') FROM fotos_concurso WHERE foto_id IN ({q})",
        "parte": f"SELECT foto_id, parte FROM partes_arbol_etiquetas WHERE foto_id IN ({q})",
        "animal_en_planta": f"SELECT foto_id, decision FROM revision_animal_en_planta WHERE foto_id IN ({q})",
        "placa": f"SELECT foto_id, placa FROM fotos_placa WHERE foto_id IN ({q})",
    }.items():
        d = collections.defaultdict(list)
        for fid, v in con.execute(sql, ids):
            d[fid].append(str(v))
        extra[t] = d
    return fotos, extra


def construir(omitir=()):
    """omitir: grupos ya decididos (por ejemplo, los automáticos de decisiones_fusion_auto.json): no se muestran."""
    con = sqlite3.connect(RUTA_BD)
    espejo = Path(json.loads(CONFIG.read_text(encoding="utf-8"))["ruta_espejo_local_fotos"])
    (DESTINO / "img").mkdir(parents=True, exist_ok=True)
    plan = {h: g for h, g in grupos_del_plan().items() if h not in omitir}
    todos = sorted({i for g in plan.values() for i in g["ids"]})
    fotos, extra = datos(con, todos)
    # miembros de cada grupo de espécimen que aparece, para comparar ejemplares
    grupos_esp = sorted({int(v) for d in extra["grupo"].values() for v in d})
    miembros = collections.defaultdict(list)
    if grupos_esp:
        for gid, fid, ruta in con.execute(f"""SELECT g.grupo_id, g.foto_id, f.ruta_actual FROM especimen_grupos_confirmados g
                JOIN fotos f ON f.id = g.foto_id WHERE g.grupo_id IN ({",".join(map(str, grupos_esp))}) ORDER BY g.foto_id""").fetchall():
            miembros[gid].append((fid, ruta))
    salida, sin_foto = [], 0
    for h, g in plan.items():
        ids = sorted(i for i in g["ids"] if i in fotos)
        if len(ids) < 2:
            continue  # ya fusionado o borrado después del plan
        img = next((f"img/{i}.jpg" for i in ids if miniatura(espejo, fotos[i][4], DESTINO / "img" / f"{i}.jpg")), "")
        sin_foto += not img
        filas = []
        for i in ids:
            _, estado, especie, autor, ruta, rori = fotos[i]
            filas.append({"id": i, "estado": estado, "especie": especie or "", "autor": autor or "",
                          **{k: ", ".join(extra[k].get(i, [])) for k in extra}, "origen": rori or ""})
        ctx = {}
        for gid in sorted({int(v) for f in filas for v in f["grupo"].split(", ") if v}):
            otros = [(fid, r) for fid, r in miembros[gid] if fid not in ids]
            vistas = [f"img/{fid}.jpg" for fid, r in otros if miniatura(espejo, r, DESTINO / "img" / f"{fid}.jpg")][:5]
            ctx[gid] = {"n": len(miembros[gid]), "img": vistas}
        salida.append({"h": h, "motivo": g["motivo"], "sugerida": g["queda"], "img": img, "filas": filas, "grupos": ctx})
    salida.sort(key=lambda g: (g["motivo"].split(" ")[0], g["h"]))
    (DESTINO / "index.html").write_text(pagina(salida), encoding="utf-8")
    print(f"{len(salida)} grupos; {sin_foto} sin miniatura en el espejo. Abrir: {DESTINO / 'index.html'}")


def pagina(G):
    d = json.dumps(G, ensure_ascii=False).replace("</", "<\\/")
    return """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Revisión de la fusión</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#111820);--ink:light-dark(#15212b,#e3eaef);--soft:light-dark(#566673,#a3b1bc);--line:light-dark(#d8e0e6,#2b3a47);--hl:light-dark(#fff1c7,#4a3a0a);--ok:light-dark(#2d7a4c,#6cc293);--panel:light-dark(#f4f7f9,#16222d)}
*{box-sizing:border-box;min-width:0}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif;padding:20px max(4vw,16px) 100px}
h1{font-size:26px;margin:0 0 6px}.sub{color:var(--soft);max-width:80ch;margin:0 0 10px}
.filtros{display:flex;gap:8px;flex-wrap:wrap;margin:10px 0 4px}.filtros button{font:inherit;border:1px solid var(--line);background:var(--bg);color:var(--ink);border-radius:99px;padding:4px 12px;cursor:pointer}.filtros button[aria-pressed=true]{background:var(--ink);color:var(--bg)}
.g{display:grid;grid-template-columns:260px minmax(0,1fr);gap:16px;border-top:1px solid var(--line);padding:18px 0}
.g.hecho{opacity:.6}.g img.main{width:100%;border-radius:8px;background:var(--panel)}
.mot{font-size:13px;color:var(--soft);margin:6px 0}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;border-bottom:1px solid var(--line);padding:5px 8px;vertical-align:top;overflow-wrap:anywhere}th{color:var(--soft);font-weight:500;width:130px}td.dif{background:var(--hl)}
.scroll{overflow-x:auto}.ops{display:flex;flex-wrap:wrap;gap:8px;margin-top:10px}.ops label{border:1px solid var(--line);border-radius:8px;padding:6px 10px;cursor:pointer}.ops label:has(input:checked){border-color:var(--ok);box-shadow:0 0 0 2px var(--ok)}
.esp{display:flex;gap:14px;flex-wrap:wrap;margin-top:10px}.esp div{background:var(--panel);border-radius:8px;padding:8px}.esp b{font-size:13px}.esp img{width:84px;height:84px;object-fit:cover;border-radius:5px;margin:4px 4px 0 0}
footer{position:fixed;left:0;right:0;bottom:0;background:var(--bg);border-top:1px solid var(--line);padding:10px max(4vw,16px);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
footer button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid var(--ok);background:var(--ok);color:var(--bg);cursor:pointer}
@media(max-width:700px){.g{grid-template-columns:minmax(0,1fr)}}
</style>
<h1>Revisión de la fusión: grupos dudosos</h1>
<p class="sub">Cada grupo es <b>la misma foto</b> guardada en dos o más filas que no dicen lo mismo. Lo distinto va en amarillo. Elige qué fila gana (en lo que no coincide manda esa; la otra solo llena huecos), si los grupos de espécimen son el mismo ejemplar, o no fusionar. La sugerida es la que el plan iba a conservar. Lo elegido se guarda en este navegador; al terminar, "Descargar decisiones".</p>
<div class="filtros" id="filtros"></div>
<main id="lista"></main>
<footer><b id="cuenta"></b><button id="bajar" type="button">Descargar decisiones</button></footer>
<script>
{
const G = """ + d + """;
const CAMPOS = [["estado","Estado"],["especie","Especie"],["autor","Autor"],["grupo","Grupo de espécimen"],["concurso","Concurso"],["parte","Parte del árbol"],["animal_en_planta","Animal en planta"],["placa","Placa"],["origen","Ruta original"]];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let D = {}; try { D = JSON.parse(localStorage.getItem("rev_fusion") || "{}"); } catch (e) {}
const tipo = g => g.motivo.split(" ")[0].replace(/_/g, " ");
let filtro = "todos";
const pinta = () => {
  document.getElementById("lista").innerHTML = G.filter(g => filtro === "todos" || (filtro === "pendientes" ? !D[g.h] : tipo(g) === filtro)).map(g => {
    const col = g.filas.map((f, i) => `<th>Fila ${i + 1} (foto ${f.id})</th>`).join("");
    const filas = CAMPOS.filter(([k]) => g.filas.some(f => f[k])).map(([k, n]) => {
      const dif = new Set(g.filas.map(f => f[k])).size > 1 && k !== "origen";
      return `<tr><th>${n}</th>${g.filas.map(f => `<td class="${dif ? "dif" : ""}">${esc(f[k]) || "—"}</td>`).join("")}</tr>`;
    }).join("");
    const gr = Object.entries(g.grupos);
    const ops = g.filas.map((f, i) => [String(f.id), `Gana la fila ${i + 1}${f.id === g.sugerida ? " (sugerida)" : ""}`])
      .concat(gr.length > 1 ? [["mismo:" + g.sugerida, "Mismo espécimen: unir grupos " + gr.map(x => x[0]).join(" y ")]] : [])
      .concat([["no", "No fusionar"]]);
    return `<section class="g ${D[g.h] ? "hecho" : ""}"><div>${g.img ? `<img class="main" src="${g.img}" alt="">` : "<p>Sin miniatura en el espejo</p>"}<p class="mot">${esc(g.motivo)}</p></div><div>
      <div class="scroll"><table><tr><th></th>${col}</tr>${filas}</table></div>
      ${gr.length ? `<div class="esp">${gr.map(([id, x]) => `<div><b>Grupo ${id}: ${x.n} fotos</b><br>${x.img.map(s => `<img src="${s}" alt="" loading="lazy">`).join("") || "sin más fotos"}</div>`).join("")}</div>` : ""}
      <div class="ops">${ops.map(([v, t]) => `<label><input type="radio" name="${g.h}" value="${esc(v)}" ${D[g.h] === v ? "checked" : ""}> ${esc(t)}</label>`).join("")}</div></div></section>`;
  }).join("") || "<p>No hay grupos con este filtro.</p>";
  document.getElementById("cuenta").textContent = Object.keys(D).length + " de " + G.length + " grupos decididos";
};
const tipos = ["todos", "pendientes", ...new Set(G.map(tipo))];
const fil = document.getElementById("filtros");
const pintaFiltros = () => { fil.innerHTML = tipos.map(t => `<button type="button" data-f="${esc(t)}" aria-pressed="${t === filtro}">${esc(t)} (${t === "todos" ? G.length : t === "pendientes" ? G.filter(g => !D[g.h]).length : G.filter(g => tipo(g) === t).length})</button>`).join(""); };
fil.onclick = e => { const b = e.target.closest("[data-f]"); if (!b) return; filtro = b.dataset.f; pintaFiltros(); pinta(); };
document.addEventListener("change", e => { if (e.target.type !== "radio") return; D[e.target.name] = e.target.value; try { localStorage.setItem("rev_fusion", JSON.stringify(D)); } catch (er) {} e.target.closest(".g").classList.add("hecho"); document.getElementById("cuenta").textContent = Object.keys(D).length + " de " + G.length + " grupos decididos"; pintaFiltros(); });
document.getElementById("bajar").onclick = () => { const a = document.createElement("a"); a.href = URL.createObjectURL(new Blob([JSON.stringify(D, null, 1)], {type: "application/json"})); a.download = "decisiones_fusion.json"; a.click(); };
pintaFiltros(); pinta();
}
</script></html>"""


def aplicar(ruta, real):
    """Aplica las decisiones: 'no' no toca; '<id>' fusiona con esa fila como la que queda; 'mismo:<id>' además une los
    grupos de espécimen en el del que queda. Reutiliza planear/aplicar_grupo de fusionar_repetidas_catalogo."""
    import fusionar_repetidas_catalogo as F
    dec = json.loads(Path(ruta).read_text(encoding="utf-8"))
    plan = grupos_del_plan()
    con = sqlite3.connect(RUTA_BD, timeout=60, isolation_level=None)
    fotos = {r[0]: dict(zip([x[0] for x in con.execute("SELECT * FROM fotos LIMIT 0").description], r))
             for r in con.execute("SELECT * FROM fotos")}
    hacer = []
    for h, v in dec.items():
        if v == "no" or h not in plan:
            continue
        mismo = v.startswith("mismo:")
        queda = int(v.split(":")[-1])
        ids = [i for i in plan[h]["ids"] if i in fotos]
        if queda not in ids or len(ids) < 2:
            print(f"Se salta {h}: ya no está igual que en el plan")
            continue
        especie = next((fotos[i]["especie_id"] for i in [queda, *ids] if fotos[i]["especie_id"]), None)
        usable = any(fotos[i]["estado"] == "usable" and fotos[i]["especie_id"] == especie for i in ids)
        g = pd.DataFrame([{"foto_que_se_va": i, "foto_que_queda": queda, "especie_final": especie,
                           "estado_final": "usable" if usable else fotos[queda]["estado"]} for i in ids if i != queda])
        grupos = sorted({r[0] for r in con.execute(f"SELECT grupo_id FROM especimen_grupos_confirmados WHERE foto_id IN ({','.join(map(str, ids))})")})
        hacer.append((h, g, mismo, grupos, queda))
    print(f"Grupos por fusionar: {len(hacer)} (de ellos, con grupos de espécimen unidos: {sum(1 for x in hacer if x[2] and len(x[3]) > 1)}); "
          f"no fusionar: {sum(1 for v in dec.values() if v == 'no')}")
    if not real:
        print("Plan en seco: no se escribió nada. Con --real se respalda la BD y se aplica.")
        return
    respaldo = RUTA_BD.with_name(f"campuslab_volumen_respaldo_{datetime.now():%Y%m%d}_antes_fusion_revisada.db")
    if not respaldo.exists():
        con.execute(f"VACUUM INTO '{respaldo}'")
    for h, g, mismo, grupos, queda in hacer:
        if mismo and len(grupos) > 1:  # todos al grupo de la fila que queda; nadie sale de un grupo
            destino = next((r[0] for r in con.execute("SELECT grupo_id FROM especimen_grupos_confirmados WHERE foto_id = ?", (queda,))), grupos[0])
            con.execute(f"UPDATE especimen_grupos_confirmados SET grupo_id = ? WHERE grupo_id IN ({','.join(map(str, grupos))})", (destino,))
        F.aplicar_grupo(con, g, fotos)
    print(f"Aplicado. Respaldo: {respaldo.name}. Los archivos repetidos se mueven a la cuarentena con fusionar_repetidas_catalogo.py (red del ITESO).")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aplicar", metavar="decisiones_fusion.json")
    ap.add_argument("--real", action="store_true")
    ap.add_argument("--omitir", metavar="decisiones.json", help="no mostrar los grupos ya decididos en ese archivo")
    a = ap.parse_args()
    aplicar(a.aplicar, a.real) if a.aplicar else construir(json.loads(Path(a.omitir).read_text(encoding="utf-8")) if a.omitir else ())
