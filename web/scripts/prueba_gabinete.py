"""
Página local para probar web/fuentes/gabinete/cl-gabinete.js sin Liferay: la vista Árbol (rueda) de una colección y el
botón "Hacer una lámina", con el especies.json local y los stickers de salida/prototipos/stickers/.
Las fotos vienen de campuslab.iteso.mx. La descarga (PNG, PDF) solo se prueba en el sitio: desde un archivo local el
navegador no deja leer imágenes de otro dominio.
Uso (desde la raíz del repo): python web/scripts/prueba_gabinete.py   ->  catalogo/salida/prototipos/prueba_gabinete.html?g=Aves
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MODULO = REPO / "web" / "fuentes" / "gabinete" / "cl-gabinete.js"
INTER = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "interacciones.json"
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
STICKERS = REPO / "catalogo" / "salida" / "prototipos" / "stickers"
SALIDA = REPO / "catalogo" / "salida" / "prototipos" / "prueba_gabinete.html"

PAGINA = """<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Prueba gabinete</title>
<style>:root{color-scheme:light;--cl-bg:#f3f6f5;--cl-sf:#fbfcfc;--cl-ink:#12283a;--cl-ink2:#4a5d69;--cl-line:#d2dcdb;--cl-acc:#c03e67;--cl-fill:#c03e67;--cl-on-fill:#fbfcfc;--cl-leaf:#7a5a3e;--cl-ease:cubic-bezier(.23,1,.32,1);--cl-font:system-ui;--cl-font-b:system-ui;--cl-font-sb:system-ui}
body{margin:0;padding:16px;background:var(--cl-bg);font-family:system-ui}.cl-btn{min-height:40px;padding:6px 14px;border-radius:99px;border:1.5px solid var(--cl-line);background:var(--cl-sf);cursor:pointer;color:var(--cl-ink);text-decoration:none;display:inline-flex;align-items:center}.cl-field{min-height:38px;padding:6px 10px;border:1.5px solid var(--cl-line);border-radius:8px;font:inherit}</style>
<button class="cl-btn" id="lam">Hacer una lámina</button> <button class="cl-btn" id="dat">Descargar datos</button><div id="arb" style="margin-top:12px"></div>
<script type="module">
__MODULO__
const D = __DATOS__;
rutas({base: "https://campuslab.iteso.mx/documents/d/campuslab/", stickers: "stickers/"});
const g = new URLSearchParams(location.search).get("g") || "Biodiversidad general", L = D.filter(e => e.grupo === g);
rueda(document.getElementById("arb"), L, {fichaUrl: e => "#" + e.id, cerrados: L.length > 120 ? familias(arbol(L)) : new Set()});
document.getElementById("lam").onclick = () => lamina({lista: L, nombreGrupo: g});
window.CL_JSON = {"/interacciones": __INTER__}; window.clJSON = u => Promise.resolve(window.CL_JSON[u]);
document.getElementById("dat").onclick = () => datos({lista: L, todas: D, nombreGrupo: g, ficha: e => "especie?id=" + e.id, interacciones: "/interacciones"});
</script></html>"""


def main():
    modulo = MODULO.read_text(encoding="utf-8").replace("export function", "function").replace("export const", "const")
    st = {p.stem for p in STICKERS.glob("*.png")}
    especies = json.loads(ESPECIES.read_text(encoding="utf-8"))["especies"]
    for e in especies:
        if e["id"] in st:
            e["st"] = 1
    datos = json.dumps(especies, ensure_ascii=False).replace("</", "<\\/")
    SALIDA.write_text(PAGINA.replace("__MODULO__", modulo).replace("__DATOS__", datos).replace("__INTER__", INTER.read_text(encoding="utf-8").replace("</", "<\\/")), encoding="utf-8")
    print(SALIDA)


if __name__ == "__main__":
    main()
