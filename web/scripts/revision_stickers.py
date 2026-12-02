"""
Página local para revisar a ojo los stickers generados por stickers_especies.py antes de subirlos: una tarjeta por
sticker sobre gris; se marcan los malos (se llevan fondo, una mano, ramas sueltas…) y "Copiar descartes" da la lista
de ids para pegar en el chat (van a RECHAZADOS y no se suben).
Uso (desde la raíz del repo): python web/scripts/revision_stickers.py -> catalogo/salida/prototipos/revision_stickers.html
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DIR = REPO / "catalogo" / "salida" / "prototipos" / "stickers"
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"


def main():
    por = {e["id"]: e for e in json.loads(ESPECIES.read_text(encoding="utf-8"))["especies"]}
    items = sorted((por[p.stem]["grupo"], por[p.stem]["sci"], p.stem, por[p.stem]["com"]) for p in DIR.glob("*.png") if p.stem in por)
    tarjetas = "".join(f'<label class="t"><input type="checkbox" value="{i}"><img src="stickers/{i}.png" alt="" loading="lazy"><b>{c}</b><i>{s}</i><small>{g}</small></label>' for g, s, i, c in items)
    html = f"""<!doctype html><html lang="es"><meta charset="utf-8"><title>Revisión de stickers</title>
<style>body{{margin:0;padding:20px;font:15px system-ui;background:#eef1f2;color:#12283a}}h1{{margin:0 0 6px}}.g{{display:grid;grid-template-columns:repeat(auto-fill,minmax(170px,1fr));gap:12px;margin:14px 0 80px}}
.t{{display:grid;gap:2px;justify-items:center;background:#c8ced0;border-radius:10px;padding:10px;cursor:pointer;border:3px solid transparent}}.t img{{width:140px;height:140px;object-fit:contain}}
.t input{{justify-self:start}}.t:has(input:checked){{border-color:#c03e67;background:#e9c3cf;opacity:.75}}.t i,.t small{{font-size:12px;color:#4a5d69}}
footer{{position:fixed;left:0;right:0;bottom:0;background:#fbfcfc;padding:10px 20px;border-top:1px solid #d2dcdb;display:flex;gap:12px;align-items:center}}button{{font:inherit;padding:8px 14px;border-radius:8px;border:0;background:#c03e67;color:#fbfcfc;cursor:pointer}}</style>
<h1>Revisión de stickers ({len(items)})</h1><p>Marca los que NO sirven: se llevan fondo, una mano, ramas sueltas o no se entiende qué es. Luego "Copiar descartes" y pega el texto en el chat.</p>
<div class="g">{tarjetas}</div><footer><b id="n">0 marcados</b><button id="c" type="button">Copiar descartes</button><span id="ok"></span></footer>
<script>document.addEventListener("change",()=>document.getElementById("n").textContent=document.querySelectorAll("input:checked").length+" marcados");
document.getElementById("c").onclick=async()=>{{const t=JSON.stringify([...document.querySelectorAll("input:checked")].map(x=>x.value));try{{await navigator.clipboard.writeText(t);document.getElementById("ok").textContent="Copiado."}}catch(e){{prompt("Copia esto:",t)}}}};</script></html>"""
    salida = DIR.parent / "revision_stickers.html"
    salida.write_text(html, encoding="utf-8")
    print(len(items), salida)


if __name__ == "__main__":
    main()
