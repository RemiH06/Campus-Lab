"""
Fotos Creative Commons de iNaturalist (proyecto Naturalista ITESO y predios) para las especies publicadas que no tienen
ninguna foto. Decisión de Remi (1-dic): se usan con crédito y se avisa a cada autor.

Dos pasos:
  python catalogo/scripts/fotos_inat_cc.py
      Arma la página de revisión (todas las candidatas por especie, una sugerida) y la lista de autores con su mensaje.
      Salida: catalogo/salida/inat_cc/Revision_fotos_iNat.html y Autores_iNat.md
      La sugerida: grado de investigación primero, luego la primera foto de la observación, luego la más grande.
  python catalogo/scripts/fotos_inat_cc.py --aplicar decisiones.json [--real]
      Con el JSON que da la página ({"<id de especie>": <id de foto de iNat> | null}): vuelve a pedir a iNaturalist la
      licencia de cada foto (si ya no es CC, no se usa), baja la original, la reduce a 1600 px y la deja en
      liferay_subir/especies/fotos/<id>-foto.jpg; en especies.json pone {"f", "a": "Autor (CC BY-NC, iNaturalist)",
      "u": liga a la observación}. Plan en seco por omisión; --real respalda especies.json y escribe.
      Luego se suben las fotos (subir.py nuevo) y especies.json (subir.py version), cuando Remi lo diga.
"""
import argparse
import collections
import html
import json
import shutil
import sqlite3
import sys
import time
import urllib.request
from datetime import date
from io import BytesIO
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "catalogo"))
from comun.rutas import RUTA_BD  # noqa: E402

ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies"
SALIDA = REPO / "catalogo" / "salida" / "inat_cc"
LADO = 1600  # el mismo de generar_datos_especies.py
LIC = {"cc-by": "CC BY", "cc-by-nc": "CC BY-NC", "cc-by-sa": "CC BY-SA", "cc-by-nc-sa": "CC BY-NC-SA", "cc0": "CC0"}
GRADO = {"research": "Investigación", "needs_id": "Necesita ID", "casual": "Casual"}


def autor(atrib, login):
    """'(c) Nombre, some rights reserved (CC BY-NC)' -> 'Nombre'."""
    a = (atrib or "").removeprefix("(c) ").split(",")[0].strip()
    return a if a and a.lower() != "no rights reserved" else login


def candidatas():
    pub = json.loads((ESPECIES / "especies.json").read_text(encoding="utf-8"))["especies"]
    sin = {e["inat"]: e for e in pub if not e["fotos"] and e["inat"]}
    con = sqlite3.connect(RUTA_BD)
    filas = con.execute(f"""
        SELECT o.taxon_id, f.foto_inat_id, f.posicion, f.licencia, f.atribucion, f.ancho, f.alto, f.url_square,
               o.obs_id, o.grado, o.usuario_login, o.observada_en, o.url, o.lugar
        FROM inat_fotos f JOIN inat_observaciones o ON o.obs_id = f.obs_id
        WHERE f.licencia IN ({",".join("?" * len(LIC))})""", list(LIC)).fetchall()
    por = collections.defaultdict(list)
    for t, fid, pos, lic, atr, an, al, url, obs, grado, login, fecha, ourl, lugar in filas:
        if t in sin:
            por[sin[t]["id"]].append({"foto": fid, "pos": pos, "lic": lic, "autor": autor(atr, login), "login": login,
                                      "px": (an or 0) * (al or 0), "lado": max(an or 0, al or 0),
                                      "img": f"https://inaturalist-open-data.s3.amazonaws.com/photos/{fid}/medium.{url.rsplit('.', 1)[-1]}", "ext": url.rsplit(".", 1)[-1], "obs": obs, "grado": grado,
                                      "fecha": fecha or "", "url": ourl, "lugar": lugar or ""})
    orden = lambda c: (c["grado"] == "research", c["pos"] == 0, c["px"])  # noqa: E731
    out = []
    for e in sorted((e for e in pub if e["id"] in por), key=lambda e: (e["grupo"], e["sci"])):
        cs = sorted(por[e["id"]], key=orden, reverse=True)
        out.append({"id": e["id"], "sci": e["sci"], "com": e["com"], "grupo": e["grupo"], "sug": cs[0]["foto"], "cands": cs})
    return out


def pagina(esp):
    datos = json.dumps(esp, ensure_ascii=False).replace("</", "<\\/")
    return """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fotos CC de iNaturalist para especies sin foto</title>
<style>
:root{color-scheme:light dark;--bg:light-dark(#fff,#111820);--ink:light-dark(#15212b,#e3eaef);--soft:light-dark(#566673,#a3b1bc);--line:light-dark(#d8e0e6,#2b3a47);--sel:light-dark(#2d7a4c,#6cc293)}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,sans-serif;padding:20px max(4vw,16px) 90px}
h1{font-size:26px;margin:0 0 6px}h2{font-size:19px;margin:0}.sub{color:var(--soft);margin:0 0 18px;max-width:75ch}
.esp{border-top:1px solid var(--line);padding:16px 0}.esp header{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;margin-bottom:10px}
.esp header span{color:var(--soft)}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(210px,1fr));gap:12px}
label.c{display:block;border:2px solid var(--line);border-radius:10px;overflow:hidden;cursor:pointer}
label.c:has(input:checked){border-color:var(--sel);box-shadow:0 0 0 2px var(--sel)}
label.c img{display:block;width:100%;height:190px;object-fit:cover;background:var(--line)}
label.c div{padding:6px 9px;font-size:13px}label.c input{margin-right:6px}.no{align-self:start;padding:10px;border:2px dashed var(--line);border-radius:10px}
.sug{background:var(--sel);color:var(--bg);border-radius:4px;padding:0 5px;font-weight:600}
footer{position:fixed;left:0;right:0;bottom:0;background:var(--bg);border-top:1px solid var(--line);padding:10px max(4vw,16px);display:flex;gap:12px;align-items:center;flex-wrap:wrap}
button{font:inherit;padding:8px 14px;border-radius:8px;border:1px solid var(--sel);background:var(--sel);color:var(--bg);cursor:pointer}
textarea{width:100%;height:120px;margin-top:10px;font:12px monospace}
</style>
<h1>Fotos CC de iNaturalist para especies sin foto</h1>
<p class="sub">Una foto por especie, o "Ninguna" si ninguna sirve (mal identificada, borrosa, no muestra la especie). La marcada como <span class="sug">sugerida</span> ya viene elegida: tiene grado de investigación y es la primera o la más grande. Clic en "ver en iNaturalist" para revisarla completa. Al terminar, "Copiar decisiones" y pega el texto en el chat. Lo elegido se guarda en este navegador.</p>
<main id="lista"></main>
<footer><b id="cuenta"></b><button id="copiar" type="button">Copiar decisiones</button><span id="ok"></span><textarea id="salida" readonly hidden></textarea></footer>
<script>
{
const E = """ + datos + """;
const G = {research:"Investigación", needs_id:"Necesita ID", casual:"Casual"};
const L = {"cc-by":"CC BY","cc-by-nc":"CC BY-NC","cc-by-sa":"CC BY-SA","cc-by-nc-sa":"CC BY-NC-SA","cc0":"CC0"};
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
let guardado = {}; try { guardado = JSON.parse(localStorage.getItem("inat_cc") || "{}"); } catch (e) {}
document.getElementById("lista").innerHTML = E.map(e => {
  const elegido = e.id in guardado ? guardado[e.id] : e.sug;
  return `<section class="esp"><header><h2><i>${esc(e.sci)}</i></h2><span>${esc(e.com)}</span><span>${esc(e.grupo)}</span><span>${e.cands.length} candidata(s)</span></header><div class="grid">` +
    e.cands.map(c => `<label class="c"><img loading="lazy" src="${esc(c.img)}" alt=""><div><input type="radio" name="${esc(e.id)}" value="${c.foto}" ${elegido === c.foto ? "checked" : ""}>${c.foto === e.sug ? '<span class="sug">sugerida</span> ' : ""}${esc(c.autor)} · ${L[c.lic]}<br>${G[c.grado] || esc(c.grado)} · ${esc(c.fecha)} · foto ${c.pos + 1}<br><a href="${esc(c.url)}" target="_blank" rel="noopener">ver en iNaturalist</a></div></label>`).join("") +
    `<label class="no"><input type="radio" name="${esc(e.id)}" value="" ${elegido === null ? "checked" : ""}>Ninguna</label></div></section>`;
}).join("");
const decisiones = () => Object.fromEntries(E.map(e => { const r = document.querySelector(`input[name="${CSS.escape(e.id)}"]:checked`); return [e.id, r && r.value ? Number(r.value) : null]; }));
const cuenta = () => { const d = decisiones(); document.getElementById("cuenta").textContent = Object.values(d).filter(Boolean).length + " de " + E.length + " especies con foto"; try { localStorage.setItem("inat_cc", JSON.stringify(d)); } catch (e) {} };
document.addEventListener("change", cuenta); cuenta();
document.getElementById("copiar").onclick = async () => {
  const t = JSON.stringify(decisiones()); const s = document.getElementById("salida"); s.value = t; s.hidden = false; s.select();
  try { await navigator.clipboard.writeText(t); document.getElementById("ok").textContent = "Copiado."; } catch (e) { document.getElementById("ok").textContent = "Copia el texto de abajo."; }
};
}
</script></html>"""


def autores_md(esp):
    por = collections.defaultdict(list)
    for e in esp:
        c = next(c for c in e["cands"] if c["foto"] == e["sug"])
        por[(c["login"], c["autor"])].append((e["sci"], c["url"]))
    lineas = ["# Autores de iNaturalist a quienes avisar", "",
              f"Según la foto sugerida de cada especie ({len(esp)} especies, {len(por)} personas). Si en la revisión se elige otra foto, "
              "se rehace con `--aplicar` (imprime la lista final). El mensaje se manda desde la cuenta de Remi en iNaturalist "
              "(perfil de la persona > Enviar mensaje).", ""]
    for (login, nombre), fs in sorted(por.items(), key=lambda t: -len(t[1])):
        lineas += [f"## {nombre} (@{login}): {len(fs)} foto(s)", ""]
        lineas += [f"- *{s}*: {u}" for s, u in fs]
        especies = ", ".join(s for s, _ in fs[:-1]) + (" y " if len(fs) > 1 else "") + fs[-1][0]
        lineas += ["", "> Hola. Soy Remi, de Campus Lab ITESO. Nos gustaría usar tu" + ("s fotos" if len(fs) > 1 else " foto")
                   + f" de {especies} en " + ("sus fichas" if len(fs) > 1 else "su ficha") + " en campuslab.iteso.mx, con tu nombre y la licencia que le pusiste "
                   "(CC BY-NC). Si prefieres que no la usemos o que el crédito diga otra cosa, contéstame aquí y lo cambiamos. "
                   "¡Gracias por observar en el ITESO!", ""]
    return "\n".join(lineas)


def pedir(url):
    req = urllib.request.Request(url, headers={"User-Agent": "campuslab-iteso-catalogo/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def aplicar(ruta_dec, real):
    from PIL import Image, ImageOps
    dec = json.loads(Path(ruta_dec).read_text(encoding="utf-8"))
    esp = {e["id"]: e for e in candidatas()}
    ruta_json = ESPECIES / "especies.json"
    datos = json.loads(ruta_json.read_text(encoding="utf-8"))
    por_id = {e["id"]: e for e in datos["especies"]}
    plan = []
    for eid, fid in dec.items():
        if not fid:
            continue
        e, c = por_id.get(eid), next((c for c in esp.get(eid, {}).get("cands", []) if c["foto"] == fid), None)
        if not e or not c or e["fotos"]:
            print(f"Se salta {eid}: {'ya tiene foto' if e and e['fotos'] else 'no es candidata'}")
            continue
        plan.append((e, c))
    # la licencia se vuelve a pedir a iNaturalist: el autor pudo cambiarla desde la descarga
    obs = sorted({c["obs"] for _, c in plan})
    vigente = {}
    for i in range(0, len(obs), 30):
        r = json.loads(pedir("https://api.inaturalist.org/v1/observations?per_page=30&id=" + ",".join(map(str, obs[i:i + 30]))))
        for o in r["results"]:
            for p in o.get("photos", []):
                vigente[p["id"]] = (p.get("license_code") or "").lower()
        time.sleep(1)
    listos = [(e, c) for e, c in plan if vigente.get(c["foto"]) in LIC]
    for e, c in plan:
        if (e, c) not in listos:
            print(f"Licencia ya no es CC, no se usa: {e['sci']} (foto {c['foto']}: {vigente.get(c['foto'])})")
    print(f"\n{len(listos)} fotos por agregar:")
    for e, c in listos:
        print(f"  {e['id']}-foto.jpg  {c['autor']} ({LIC[vigente[c['foto']]]})  {c['url']}")
    print("\nAutores:", dict(collections.Counter(c["autor"] for _, c in listos)))
    if not real:
        print("\nPlan en seco: no se escribió nada. Con --real se baja, se respalda y se escribe.")
        return
    respaldo = ESPECIES / f"especies_antes_inat_{date.today():%Y%m%d}.json"
    if not respaldo.exists():
        shutil.copy2(ruta_json, respaldo)
    (ESPECIES / "fotos").mkdir(exist_ok=True)
    for e, c in listos:
        nombre = f"{e['id']}-foto"
        with Image.open(BytesIO(pedir(f"https://inaturalist-open-data.s3.amazonaws.com/photos/{c['foto']}/original.{c['ext']}"))) as im:
            im = ImageOps.exif_transpose(im).convert("RGB")  # convert() descarta el EXIF, también la ubicación
            im.thumbnail((LADO, LADO), Image.LANCZOS)
            im.save(ESPECIES / "fotos" / f"{nombre}.jpg", "JPEG", quality=82, optimize=True, progressive=True)
        e["fotos"]["general"] = {"f": nombre, "a": f"{c['autor']} ({LIC[vigente[c['foto']]]}, iNaturalist)", "u": c["url"]}
        time.sleep(1)
    datos["generado"] = date.today().isoformat()
    ruta_json.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (SALIDA / f"aplicadas_{date.today():%Y%m%d}.json").write_text(
        json.dumps([{"especie": e["id"], "foto": c["foto"], "autor": c["autor"], "obs": c["url"]} for e, c in listos],
                   ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"Escrito. Respaldo: {respaldo.name}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--aplicar", metavar="decisiones.json")
    ap.add_argument("--real", action="store_true")
    a = ap.parse_args()
    SALIDA.mkdir(parents=True, exist_ok=True)
    if a.aplicar:
        return aplicar(a.aplicar, a.real)
    esp = candidatas()
    (SALIDA / "Revision_fotos_iNat.html").write_text(pagina(esp), encoding="utf-8")
    (SALIDA / "Autores_iNat.md").write_text(autores_md(esp), encoding="utf-8")
    n = sum(len(e["cands"]) for e in esp)
    print(f"{len(esp)} especies, {n} fotos candidatas, "
          f"{len({c['login'] for e in esp for c in e['cands'] if c['foto'] == e['sug']})} autores en las sugeridas.")
    print(f"Revisión: {SALIDA / 'Revision_fotos_iNat.html'}\nAutores:  {SALIDA / 'Autores_iNat.md'}")


if __name__ == "__main__":
    main()
