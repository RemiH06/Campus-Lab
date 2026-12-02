"""
Prototipo local de la vista "Árbol" circular para el fragmento mosaico-especies.

Concepto: el gabinete del campus. La colección es un mazo de láminas naturalistas: la rueda es el sello al centro del
gabinete (del centro, la vida, hacia el borde, cada especie) y cada especie es una carta que se voltea. Referencias de
iroFactory como vara de medida, no como copia: tarot (trazo deco, cartas que flotan y se voltean), elixir (un pulso que
corre por la rama, como savia) y shui (las calcomanías se apartan del cursor, como animales que huyen).

Usa el especies.json local, las fotos publicadas en campuslab (miniatura de 300 px) y las calcomanías de
web/scripts/stickers_especies.py (si no hay para una colección, recorta la foto en forma orgánica). No toca Liferay.
Uso (desde la raíz del repo): python web/scripts/prototipo_arbol_radial.py
Salida: catalogo/salida/prototipos/arbol_radial.html (doble clic; necesita internet para las fotos)
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
SALIDA = REPO / "catalogo" / "salida" / "prototipos" / "arbol_radial.html"
STICKERS = SALIDA.parent / "stickers" / "stickers.json"
PARTES = ["general", "arbol_completo", "flor", "hoja", "fruto", "tronco"]


def datos():
    out = []
    for e in json.loads(ESPECIES.read_text(encoding="utf-8"))["especies"]:
        f = next((e["fotos"][p]["f"] for p in PARTES if p in e["fotos"]), "")
        out.append([e["id"], e["sci"], e["com"] if e["com"] != e["sci"] else "", e["grupo"], e.get("lin") or [], f,
                    e.get("fam") or "", e.get("n") or 0, e.get("ori") or ""])
    return out


PAGINA = r"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prototipo: gabinete del campus</title>
<link rel="preconnect" href="https://fonts.bunny.net"><link href="https://fonts.bunny.net/css?family=figtree:400,600,700,800" rel="stylesheet">
<style>
/* Gabinete del campus: la rueda es el sello del gabinete y cada especie, una carta. Trazo deco en el bronce de la
   floración (--deco), acento rosa de Campus Lab para lo que se toca. */
:root{color-scheme:light dark;--bg:light-dark(#f3f6f5,#0c171e);--sf:light-dark(#fbfcfc,#13222b);--sf2:light-dark(#f6f1e8,#172832);--ink:light-dark(#12283a,#e3ece9);--ink2:light-dark(#4a5d69,#9db0b5);--line:light-dark(#d2dcdb,#29404a);--acc:light-dark(#c03e67,#f2809c);--deco:light-dark(#8a6a45,#c9a27e);--ease:cubic-bezier(.23,1,.32,1)}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Figtree,system-ui,sans-serif;padding:24px max(4vw,16px) 40px}
h1{font-size:clamp(28px,4vw,42px);line-height:1.05;letter-spacing:-.02em;margin:0 0 6px}
.sub{color:var(--ink2);max-width:70ch;margin:0 0 16px}
.barra{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}
.barra select,.barra button,.carta button,.carta a.ir{font:inherit;font-size:15px;min-height:40px;padding:6px 14px;border-radius:99px;border:1.5px solid var(--line);background:var(--sf);color:var(--ink);cursor:pointer;text-decoration:none;display:inline-flex;align-items:center}
.barra .cuenta{color:var(--ink2);font-size:14px;margin-left:auto}
:is(.barra select,.barra button,.st,.nodo,.hoja,.zoom button,.carta button,.carta a):focus-visible{outline:2px solid var(--acc);outline-offset:3px}
.caja{position:relative;background:var(--sf);border:1px solid var(--line);border-radius:14px;overflow:hidden;height:min(84vh,920px);touch-action:none;cursor:grab}
.caja.arrastra{cursor:grabbing}
svg.rueda{position:absolute;inset:0;width:100%;height:100%;display:block}
/* trazo deco */
.anillo{fill:none;stroke:var(--deco);stroke-width:1;opacity:.55}
.anillo{stroke-width:1.6;opacity:.8}
.anillo.p{stroke-dasharray:1 5;stroke-linecap:round;stroke-width:2;opacity:.75}
.gajo{stroke:var(--deco);stroke-width:1;opacity:.45;stroke-dasharray:2 4}
.nucleo-aro{fill:var(--sf);stroke:var(--deco);stroke-width:1.6}
.nucleo-p{fill:none;stroke:var(--deco);stroke-width:2;stroke-dasharray:1 4.5;stroke-linecap:round}
.nucleo-rayo{stroke:var(--deco);stroke-width:1.2;opacity:.75}
.nucleo-rombo{fill:var(--deco)}
.nucleo-t{fill:var(--deco);font-weight:700;font-size:13px;letter-spacing:.06em;text-anchor:middle;dominant-baseline:central}
.marco{fill:none;stroke:var(--deco);stroke-width:1.5;opacity:.7}
.rango{font-size:11.5px;fill:var(--deco);font-weight:600;letter-spacing:.04em;paint-order:stroke;stroke:var(--sf);stroke-width:4px}
/* ramas, grupos y especies */
.rama{fill:none;stroke:var(--ink2);stroke-width:1.3;opacity:.45;transition:stroke 160ms var(--ease),opacity 160ms var(--ease),stroke-width 160ms var(--ease)}
.rama.on{stroke:var(--acc);opacity:1;stroke-width:2.2}
.rama.savia{stroke:var(--acc);opacity:1;stroke-width:2.6}
.nodo{cursor:pointer}
.nodo circle{fill:var(--deco);stroke:var(--sf);stroke-width:2}
.nodo.cerrado circle{fill:var(--sf);stroke:var(--acc);stroke-width:2;stroke-dasharray:3 2}
.nodo text,.hoja text{font-size:12.5px;fill:var(--ink);paint-order:stroke;stroke:var(--sf);stroke-width:4px;stroke-linejoin:round}
.nodo text.gen{font-style:italic}
.hoja{cursor:pointer}
.hoja text .c{font-weight:600}
.hoja text .s{fill:var(--ink2);font-style:italic;font-size:11.5px}
.hoja .aro{fill:var(--sf);stroke:var(--deco);stroke-width:1}
.hoja.on .aro,.hoja.sel .aro{stroke:var(--acc);stroke-width:2.5}
.hoja .sin{fill:var(--acc);font-weight:700;font-size:14px;stroke:none}
/* calcomanías: recortes sin fondo con borde blanco (vienen así del script); flotan y se apartan del cursor */
.st{position:absolute;width:clamp(84px,11vw,140px);aspect-ratio:1;padding:0;border:0;background:none;cursor:pointer;z-index:2;transform:translate(var(--hx,0px),var(--hy,0px)) rotate(var(--r,0deg));transition:transform 700ms var(--ease)}
.st img{width:100%;height:100%;object-fit:contain;display:block;filter:drop-shadow(0 2px 2px rgba(8,20,28,.2)) drop-shadow(0 8px 12px rgba(8,20,28,.14))}
.st.foto img{object-fit:cover;border-radius:var(--forma);border:5px solid #fbfcfc;filter:none;box-shadow:0 2px 3px rgba(8,20,28,.18),0 8px 18px rgba(8,20,28,.16)}
.st span{position:absolute;left:50%;bottom:-6px;transform:translateX(-50%) rotate(calc(-1*var(--r,0deg)));background:var(--ink);color:var(--sf);font-size:12px;font-weight:600;padding:2px 8px;border-radius:99px;white-space:nowrap;opacity:0;transition:opacity 160ms var(--ease)}
.st:hover span,.st:focus-visible span,.st.on span{opacity:1}
.zoom{position:absolute;right:12px;bottom:12px;z-index:3;display:flex;flex-direction:column;gap:6px}
.zoom button{width:40px;height:40px;border-radius:10px;border:1.5px solid var(--line);background:var(--sf);color:var(--ink);font:600 18px Figtree,sans-serif;cursor:pointer}
/* la carta: lámina con doble marco deco y esquinas escalonadas; se voltea para ver el linaje */
.carta{position:absolute;top:16px;right:64px;width:min(280px,calc(100% - 32px));aspect-ratio:5/8;z-index:4;perspective:1200px}
.carta[hidden]{display:none}
.carta-in{position:relative;width:100%;height:100%;transform-style:preserve-3d;transition:transform 650ms var(--ease)}
.carta.vuelta .carta-in{transform:rotateY(180deg)}
.cara{position:absolute;inset:0;backface-visibility:hidden;background:var(--sf2);border:1.5px solid var(--deco);border-radius:10px;box-shadow:inset 0 0 0 5px var(--sf2),inset 0 0 0 6.5px var(--deco),0 18px 40px rgba(8,20,28,.22);padding:18px 18px 14px;display:flex;flex-direction:column;gap:8px;overflow:hidden}
.cara::before,.cara::after{content:"";position:absolute;width:14px;height:14px;border:1.5px solid var(--deco);background:var(--sf2)}
.cara::before{top:10px;left:10px;border-width:0 1.5px 1.5px 0}
.cara::after{bottom:10px;right:10px;border-width:1.5px 0 0 1.5px}
.dorso{transform:rotateY(180deg)}
.num{text-align:center;color:var(--deco);font-weight:700;font-size:14px;letter-spacing:.08em}
.cara img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:50% 50% 8px 8px;border:1.5px solid var(--deco);background:var(--bg)}
.cara h2{font-size:22px;line-height:1.1;letter-spacing:-.01em;margin:4px 0 0;text-align:center}
.cara .sci{font-style:italic;color:var(--ink2);text-align:center;margin:0}
.cara .pie{margin-top:auto;display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--ink2);border-top:1px solid var(--deco);padding-top:8px}
.linaje{list-style:none;margin:0;padding:0;font-size:14px}
.linaje li{display:grid;grid-template-columns:62px minmax(0,1fr);gap:8px;padding:5px 0;border-bottom:1px dotted var(--deco)}
.linaje li span{color:var(--deco);font-weight:600}
.linaje li:nth-child(n+6) b{font-style:italic}
.cara .dato{font-size:14px;margin:0}
.carta .acciones{position:absolute;left:0;right:0;bottom:-52px;display:flex;justify-content:center;gap:8px}
.carta .acciones button,.carta a.ir{min-height:40px;background:var(--sf)}
.carta a.ir{border-color:var(--acc);color:var(--acc);font-weight:600}
.nota{font-size:14px;color:var(--ink2);margin-top:10px}
/* movimiento: solo con la clase .vivo (la pone el script); sin JS o con movimiento reducido, todo en reposo */
.vivo .rama{stroke-dasharray:var(--l) var(--l);stroke-dashoffset:var(--l);animation:crece 900ms var(--ease) forwards;animation-delay:calc(var(--d) * 140ms)}
.vivo .hoja,.vivo .nodo{opacity:0;animation:aparece 500ms var(--ease) forwards;animation-delay:calc(var(--d) * 140ms + 300ms)}
.mueve .st img{animation:flota 9s ease-in-out infinite;animation-delay:var(--retraso)}
.mueve .rama.savia{stroke-dasharray:7 11;animation:fluye 900ms linear infinite}
.mueve .carta.entra .carta-in{animation:llega 650ms var(--ease)}
@keyframes crece{to{stroke-dashoffset:0}}
@keyframes aparece{to{opacity:1}}
@keyframes flota{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-7px) rotate(2.5deg)}}
@keyframes fluye{to{stroke-dashoffset:-18}}
@keyframes llega{from{transform:rotateY(-90deg) translateY(12px)}}
@media (prefers-reduced-motion:reduce){.vivo .rama,.vivo .hoja,.vivo .nodo{animation:none;opacity:1;stroke-dashoffset:0}}
@media (max-width:600px){.st{width:64px}.st:nth-of-type(n+5){display:none}.caja{height:76vh}
  .carta{top:auto;bottom:62px;right:16px;left:16px;width:auto;aspect-ratio:auto;height:min(440px,70%)}
  .carta .acciones{bottom:-50px}
  .caja:has(.carta:not([hidden])) .zoom{display:none}}
</style>
<h1>Gabinete del campus</h1>
<p class="sub">Prototipo para la vista "Árbol" del mosaico. La rueda clasifica la colección del centro, la vida, hacia el borde, cada especie. Toca una especie para sacar su carta (y voltéala para ver su linaje), un punto para cerrar o abrir su grupo y una calcomanía para resaltar su rama. Arrastra para moverte; rueda o pellizca para acercar.</p>
<div class="barra">
  <label for="col" style="position:absolute;left:-9999px">Colección</label>
  <select id="col"></select>
  <button type="button" id="familias">Solo familias</button>
  <button type="button" id="todo">Abrir todo</button>
  <span class="cuenta" id="cuenta"></span>
</div>
<div class="caja" id="caja">
  <svg class="rueda" id="svg" role="img" aria-labelledby="svgt"><title id="svgt">Árbol taxonómico circular</title><g id="mundo"></g></svg>
  <div class="carta" id="carta" hidden role="dialog" aria-label="Carta de la especie">
    <div class="carta-in">
      <div class="cara frente"><div class="num" id="c-num"></div><img id="c-img" alt=""><h2 id="c-com"></h2><p class="sci" id="c-sci"></p><div class="pie"><span id="c-fam"></span><span id="c-n"></span></div></div>
      <div class="cara dorso"><div class="num">Linaje</div><ul class="linaje" id="c-lin"></ul><p class="dato" id="c-ori"></p></div>
    </div>
    <div class="acciones"><button type="button" id="c-voltear">Voltear</button><a class="ir" id="c-ir" href="#">Ver ficha</a><button type="button" id="c-cerrar" aria-label="Cerrar carta">Cerrar</button></div>
  </div>
  <div class="zoom"><button type="button" id="mas" aria-label="Acercar" title="Acercar">+</button><button type="button" id="menos" aria-label="Alejar" title="Alejar">−</button><button type="button" id="centrar" aria-label="Ver la rueda completa" title="Ver completa">⤢</button></div>
</div>
<p class="nota">Datos: especies.json local; fotos desde campuslab.iteso.mx; calcomanías recortadas de nuestras fotos con rembg.</p>
<script>
{
const D = __DATOS__, STK = __STICKERS__;
const RANGOS = ["reino", "filo", "clase", "orden", "familia", "género"];
const FORMAS = ["48% 52% 44% 56% / 55% 45% 53% 47%", "58% 42% 50% 50% / 46% 58% 42% 54%", "44% 56% 60% 40% / 50% 44% 56% 50%"];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const url = (f, chica = true) => !f ? "" : "https://campuslab.iteso.mx" + (f[0] === "/" ? encodeURI(f) : "/documents/d/campuslab/" + encodeURIComponent(f)) + (chica ? "?imageThumbnail=1" : "?imagePreview=1");
const romano = n => { let s = ""; for (const [v, r] of [[1000,"M"],[900,"CM"],[500,"D"],[400,"CD"],[100,"C"],[90,"XC"],[50,"L"],[40,"XL"],[10,"X"],[9,"IX"],[5,"V"],[4,"IV"],[1,"I"]]) while (n >= v) { s += r; n -= v; } return s; };
const reducido = matchMedia("(prefers-reduced-motion: reduce)");
const svg = document.getElementById("svg"), mundo = document.getElementById("mundo"), caja = document.getElementById("caja"), sel = document.getElementById("col");
const porId = new Map(D.map(e => [e[0], e]));
const grupos = [...new Set(D.map(e => e[3]))].sort((a, b) => a.localeCompare(b, "es"));
sel.innerHTML = grupos.map(g => `<option ${g === "Biodiversidad general" ? "selected" : ""}>${esc(g)}</option>`).join("");
let cerrados = new Set(), vista = {x: 0, y: 0, k: 1}, R = 0, tam = 0, orden = [];

function arbol(lista) {
  const raiz = {k: "", n: "Vida", d: 0, h: new Map()};
  for (const e of lista) {
    let p = raiz;
    (e[4] || []).forEach((n, i) => {
      if (!n) return;
      const k = p.k + "/" + n;
      if (!p.h.has(k)) p.h.set(k, {k, n, d: p.d + 1, rango: RANGOS[i], h: new Map()});
      p = p.h.get(k);
    });
    p.h.set("e:" + e[0], {k: "e:" + e[0], e, d: p.d + 1, hoja: true});
  }
  const ordena = n => { n.c = [...(n.h || new Map()).values()].sort((a, b) => (a.hoja - b.hoja) || String(a.n || a.e[1]).localeCompare(b.n || b.e[1], "es")); n.c.forEach(ordena); n.cuenta = n.hoja ? 1 : n.c.reduce((s, x) => s + x.cuenta, 0); };
  ordena(raiz);
  return raiz;
}
const polar = (r, a) => [r * Math.cos(a), r * Math.sin(a)];
const P = (r, a) => polar(r, a).map(v => v.toFixed(1)).join(",");
const F = v => v.toFixed(1);
const corta = (t, px) => { const max = Math.max(3, Math.floor(px / 6.6)); return t.length > max ? t.slice(0, max - 1) + "…" : t; };  // ~6.6 px por letra a 12.5 px

function pinta(animar) {
  cierraCarta();
  const lista = D.filter(e => e[3] === sel.value);
  const raiz = arbol(lista);
  const prof = Math.max(...lista.map(e => (e[4] || []).filter(Boolean).length)) + 1;
  const hojas = [];
  const recorre = n => { if (n.hoja || cerrados.has(n.k)) { hojas.push(n); return; } n.c.forEach(recorre); };
  recorre(raiz);
  orden = hojas.filter(h => h.hoja).map(h => h.e[0]);
  const L = hojas.length, paso = 2 * Math.PI / Math.max(L, 1);
  R = Math.max(240, L * 50 / (2 * Math.PI));
  const anillo = R / prof;
  hojas.forEach((h, i) => h.a = -Math.PI / 2 + paso * (i + .5));
  const ubica = n => { n.r = n.hoja ? R : n.d * anillo; if (n.hoja || cerrados.has(n.k)) { n.a0 = n.a1 = n.a; return; } n.c.forEach(ubica); n.a = (n.c[0].a + n.c[n.c.length - 1].a) / 2; n.a0 = n.c[0].a0; n.a1 = n.c[n.c.length - 1].a1; };
  ubica(raiz); raiz.r = 0;
  const marco = R + 215;
  // trazo deco: cada grupo tiene su propio arco en su anillo (línea y punteado), cortado donde empieza el vecino;
  // líneas radiales separan las clases como gajos; el rango va escrito sobre el arco de arriba
  let html = "";
  const hueco = Math.min(paso * .22, .035), arcos = [], gajos = [];
  const arco = (r, a0, a1, cls) => { if (a1 - a0 < .004) return ""; const g = a1 - a0 > Math.PI ? 1 : 0; return `<path class="${cls}" d="M${P(r, a0)}A${F(r)},${F(r)} 0 ${g} 1 ${P(r, a1)}"/>`; };
  const nivelGajo = Math.min(3, prof - 1);
  const segmentos = n => {
    if (n.hoja) return;
    if (n.d) {
      const a0 = n.a0 - paso / 2 + hueco, a1 = n.a1 + paso / 2 - hueco, r = n.d * anillo;
      arcos.push(arco(r + 6, a0, a1, "anillo") + arco(r + 11, a0, a1, "anillo p"));
      if (n.d === nivelGajo) gajos.push(`<line class="gajo" x1="${F(Math.cos(n.a0 - paso / 2) * r)}" y1="${F(Math.sin(n.a0 - paso / 2) * r)}" x2="${F(Math.cos(n.a0 - paso / 2) * (marco - 14))}" y2="${F(Math.sin(n.a0 - paso / 2) * (marco - 14))}"/>`);
    }
    if (!cerrados.has(n.k)) n.c.forEach(segmentos);
  };
  segmentos(raiz);
  html += gajos.join("") + arcos.join("");
  for (let d = 1; d < prof; d++) {
    const r = d * anillo + 16;
    html += `<path id="arco${d}" fill="none" d="M${P(r, -Math.PI * .75)}A${F(r)},${F(r)} 0 0 1 ${P(r, -Math.PI * .25)}"/><text class="rango"><textPath href="#arco${d}" startOffset="50%" text-anchor="middle">${RANGOS[d - 1] || ""}</textPath></text>`;
  }
  html += `<circle class="marco" r="${F(marco)}"/><circle class="anillo p" r="${F(marco - 7)}"/><circle class="marco" r="${F(marco - 14)}"/>`;
  const ramas = [], nodos = [], hs = [];
  const dibuja = n => {
    if (n.hoja || cerrados.has(n.k)) return;
    for (const c of n.c) {
      const grande = Math.abs(c.a - n.a) > Math.PI ? 1 : 0, giro = c.a > n.a ? 1 : 0;
      const dd = n.r ? `M${P(n.r, n.a)}A${F(n.r)},${F(n.r)} 0 ${grande} ${giro} ${P(n.r, c.a)}L${P(c.r, c.a)}` : `M0,0L${P(c.r, c.a)}`;
      ramas.push(`<path class="rama" data-k="${esc(c.k)}" style="--l:${(n.r * Math.abs(c.a - n.a) + (c.r - n.r)).toFixed(0)};--d:${n.d}" d="${dd}"/>`);
      dibuja(c);
    }
    if (n.d) {
      const [x, y] = polar(n.r, n.a), deg = n.a * 180 / Math.PI, izq = Math.cos(n.a) < 0;
      nodos.push(`<g class="nodo" tabindex="0" role="button" aria-label="${esc(n.n)}: cerrar grupo" data-k="${esc(n.k)}" style="--d:${n.d}"><circle cx="${F(x)}" cy="${F(y)}" r="5"/><text class="${n.rango === "género" ? "gen" : ""}" transform="translate(${F(x)},${F(y)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? 8 : -8}" y="-6" text-anchor="${izq ? "start" : "end"}">${esc(corta(n.n, anillo - 18))}</text><title>${esc(n.rango + ": " + n.n)}</title></g>`);
    }
  };
  dibuja(raiz);
  for (const h of hojas) {
    const [x, y] = polar(h.r, h.a), deg = h.a * 180 / Math.PI, izq = Math.cos(h.a) < 0;
    if (!h.hoja) {
      nodos.push(`<g class="nodo cerrado" tabindex="0" role="button" aria-label="${esc(h.n)}: abrir grupo de ${h.cuenta} especies" data-k="${esc(h.k)}" style="--d:${h.d}"><circle cx="${F(x)}" cy="${F(y)}" r="7"/><text transform="translate(${F(x)},${F(y)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? -12 : 12}" y="4" text-anchor="${izq ? "end" : "start"}">${esc(h.n)} (${h.cuenta})</text></g>`);
      continue;
    }
    const e = h.e, nombre = e[2] || e[1], f = e[5], cid = "c-" + e[0];
    const img = f ? `<clipPath id="${esc(cid)}"><circle cx="${F(x)}" cy="${F(y)}" r="19"/></clipPath><image href="${esc(url(f))}" x="${F(x - 19)}" y="${F(y - 19)}" width="38" height="38" preserveAspectRatio="xMidYMid slice" clip-path="url(#${esc(cid)})"/>` : `<text class="sin" x="${F(x)}" y="${F(y + 5)}" text-anchor="middle">?</text>`;
    hs.push(`<g class="hoja" tabindex="0" role="button" aria-label="${esc(nombre)}: ver su carta" data-k="${esc(h.k)}" style="--d:${h.d}"><circle class="aro" cx="${F(x)}" cy="${F(y)}" r="21"/>${img}<text transform="translate(${F(x)},${F(y)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? -28 : 28}" y="-1" text-anchor="${izq ? "end" : "start"}"><tspan class="c">${esc(nombre)}</tspan>${e[2] ? `<tspan class="s" x="${izq ? -28 : 28}" dy="14">${esc(e[1])}</tspan>` : ""}</text></g>`);
  }
  // el núcleo: medallón deco (doble aro, punteado, rayos cortos y cuatro rombos cardinales), en el mismo bronce
  const rayos = Array.from({length: 24}, (_, i) => { const a = i * Math.PI / 12; return `<line class="nucleo-rayo" x1="${F(Math.cos(a) * 31)}" y1="${F(Math.sin(a) * 31)}" x2="${F(Math.cos(a) * (i % 2 ? 36 : 40))}" y2="${F(Math.sin(a) * (i % 2 ? 36 : 40))}"/>`; }).join("");
  const rombos = [0, 1, 2, 3].map(i => { const a = i * Math.PI / 2, [x, y] = polar(46, a); return `<rect class="nucleo-rombo" x="${F(x - 3)}" y="${F(y - 3)}" width="6" height="6" transform="rotate(45 ${F(x)} ${F(y)})"/>`; }).join("");
  html += ramas.join("") + `<circle class="nucleo-aro" r="28"/>${rayos}${rombos}<circle class="nucleo-p" r="23"/><circle class="nucleo-aro" r="19" style="fill:none"/><text class="nucleo-t">Vida</text>` + nodos.join("") + hs.join("");
  mundo.innerHTML = html;
  tam = marco + 20;
  document.getElementById("cuenta").textContent = lista.length + " especies · " + L + " puntas visibles";
  stickers(lista);
  if (animar && !reducido.matches) { caja.classList.remove("vivo"); void caja.offsetWidth; caja.classList.add("vivo"); }
  centrar();
}

// calcomanías: las del script (sin fondo) o, si no hay, la foto con recorte orgánico
function stickers(lista) {
  caja.querySelectorAll(".st").forEach(s => s.remove());
  let cand = (STK[sel.value] || []).map(([clave, id, nombre]) => ({clave, src: "stickers/" + encodeURIComponent(id) + ".png", nombre, recorte: true}));
  if (!cand.length) {
    const m = new Map();
    for (const e of lista) { const c = (e[4] || [])[2] || e[3]; if (e[5] && !m.has(c)) m.set(c, {clave: c, src: url(e[5]), nombre: e[2] || e[1], recorte: false}); }
    cand = [...m.values()];
  }
  const lugares = [[2, 3], [2, 3, 1], [2, 74], [1, 38], [2, 38, 1], [2, 58, 1]];
  cand.slice(0, lugares.length).forEach((c, i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "st" + (c.recorte ? "" : " foto");
    b.style.cssText = `${lugares[i][2] ? "right" : "left"}:${lugares[i][0]}%;top:${lugares[i][1]}%;--r:${((i * 37) % 17) - 8}deg;--forma:${FORMAS[i % FORMAS.length]};--retraso:${-i * 1.3}s`;
    b.setAttribute("aria-label", "Resaltar " + c.clave + " (" + c.nombre + ")");
    b.innerHTML = `<img src="${esc(c.src)}" alt="${esc(c.nombre)}" loading="lazy"><span>${esc(c.clave)}</span>`;
    b.onclick = () => resalta(c.clave, b);
    caja.appendChild(b);
  });
}
function limpia() { mundo.querySelectorAll(".on").forEach(x => x.classList.remove("on")); }
function resalta(clave, b) {
  const ya = b.classList.contains("on");
  caja.querySelectorAll(".st.on").forEach(s => s.classList.remove("on")); limpia();
  if (ya) return;
  b.classList.add("on");
  mundo.querySelectorAll(".rama").forEach(x => { if (("/" + x.dataset.k + "/").includes("/" + clave + "/")) x.classList.add("on"); });
  mundo.querySelectorAll(".hoja").forEach(h => { const sp = porId.get(h.dataset.k.slice(2)); if (sp && (sp[4] || []).includes(clave)) { h.classList.add("on"); const r = mundo.querySelector(`.rama[data-k="${CSS.escape(h.dataset.k)}"]`); if (r) r.classList.add("on"); } });
}
// el camino de la raíz a una especie
const camino = id => { const sp = porId.get(id), ks = []; let k = ""; for (const n of (sp[4] || [])) { if (!n) continue; k += "/" + n; ks.push(k); } ks.push("e:" + id); return ks.map(k => mundo.querySelector(`.rama[data-k="${CSS.escape(k)}"]`)).filter(Boolean); };
mundo.addEventListener("pointerover", ev => { const h = ev.target.closest(".hoja"); if (!h || caja.querySelector(".st.on")) return; mundo.querySelectorAll(".rama.on").forEach(x => x.classList.remove("on")); camino(h.dataset.k.slice(2)).forEach(r => r.classList.add("on")); });
mundo.addEventListener("pointerout", ev => { if (ev.target.closest(".hoja") && !caja.querySelector(".st.on")) mundo.querySelectorAll(".rama.on").forEach(x => x.classList.remove("on")); });

// la carta
const carta = document.getElementById("carta");
function abreCarta(id) {
  const e = porId.get(id); if (!e) return;
  mundo.querySelectorAll(".savia,.sel").forEach(x => x.classList.remove("savia", "sel"));
  camino(id).forEach(r => r.classList.add("savia"));
  const h = mundo.querySelector(`.hoja[data-k="e:${CSS.escape(id)}"]`); if (h) h.classList.add("sel");
  document.getElementById("c-num").textContent = romano(orden.indexOf(id) + 1);
  const img = document.getElementById("c-img"); img.src = e[5] ? url(e[5], false) : ""; img.alt = e[5] ? "Foto de " + (e[2] || e[1]) : ""; img.hidden = !e[5];
  document.getElementById("c-com").textContent = e[2] || e[1];
  document.getElementById("c-sci").textContent = e[2] ? e[1] : "";
  document.getElementById("c-fam").textContent = e[6] || (e[4] || [])[4] || "";
  document.getElementById("c-n").textContent = e[7] ? e[7] + (e[7] === 1 ? " ejemplar" : " ejemplares") : "";
  document.getElementById("c-lin").innerHTML = (e[4] || []).map((n, i) => n ? `<li><span>${RANGOS[i]}</span><b>${esc(n)}</b></li>` : "").join("") + `<li><span>especie</span><b>${esc(e[1])}</b></li>`;
  document.getElementById("c-ori").textContent = e[8] ? "Origen: " + e[8] : "";
  document.getElementById("c-ir").href = "https://campuslab.iteso.mx/especie?id=" + encodeURIComponent(id);
  carta.classList.remove("vuelta", "entra"); carta.hidden = false; void carta.offsetWidth; carta.classList.add("entra");
  document.getElementById("c-voltear").focus({preventScroll: true});
}
function cierraCarta() { carta.hidden = true; mundo.querySelectorAll(".savia,.sel").forEach(x => x.classList.remove("savia", "sel")); }
document.getElementById("c-voltear").onclick = () => carta.classList.toggle("vuelta");
carta.querySelector(".carta-in").onclick = () => carta.classList.toggle("vuelta");
document.getElementById("c-cerrar").onclick = cierraCarta;
document.addEventListener("keydown", ev => { if (ev.key === "Escape" && !carta.hidden) cierraCarta(); });

const alterna = n => { const k = n.dataset.k; cerrados.has(k) ? cerrados.delete(k) : cerrados.add(k); pinta(false); };
mundo.addEventListener("click", ev => { if (movio) return; const n = ev.target.closest(".nodo"); if (n) return alterna(n); const h = ev.target.closest(".hoja"); if (h) abreCarta(h.dataset.k.slice(2)); });
mundo.addEventListener("keydown", ev => { if (ev.key !== "Enter" && ev.key !== " ") return; const n = ev.target.closest(".nodo"), h = ev.target.closest(".hoja"); if (!n && !h) return; ev.preventDefault(); n ? alterna(n) : abreCarta(h.dataset.k.slice(2)); });
const soloFamilias = () => { cerrados.clear(); const f = n => { if (n.hoja) return; if (n.rango === "familia") { cerrados.add(n.k); return; } n.c.forEach(f); }; f(arbol(D.filter(e => e[3] === sel.value))); };
const abre = () => { cerrados.clear(); if (D.filter(e => e[3] === sel.value).length > 120) soloFamilias(); pinta(true); };
document.getElementById("todo").onclick = () => { cerrados.clear(); pinta(true); };
document.getElementById("familias").onclick = () => { soloFamilias(); pinta(true); };
sel.onchange = abre;

// las calcomanías se apartan del cursor (en celular no: no hay cursor)
caja.addEventListener("pointermove", ev => {
  if (ev.pointerType !== "mouse" || reducido.matches) return;
  for (const s of caja.querySelectorAll(".st")) {
    const b = s.getBoundingClientRect(), cx = b.left + b.width / 2, cy = b.top + b.height / 2, dx = cx - ev.clientX, dy = cy - ev.clientY, d = Math.hypot(dx, dy);
    const f = d < 170 ? (170 - d) / 170 * 26 : 0;
    s.style.setProperty("--hx", (d ? dx / d * f : 0).toFixed(1) + "px"); s.style.setProperty("--hy", (d ? dy / d * f : 0).toFixed(1) + "px");
  }
});
caja.addEventListener("pointerleave", () => caja.querySelectorAll(".st").forEach(s => { s.style.setProperty("--hx", "0px"); s.style.setProperty("--hy", "0px"); }));

// moverse y acercar
const aplica = () => { const w = caja.clientWidth, h = caja.clientHeight, s = 2 * tam / Math.min(w, h) / vista.k; svg.setAttribute("viewBox", `${F(vista.x - w * s / 2)} ${F(vista.y - h * s / 2)} ${F(w * s)} ${F(h * s)}`); };
function centrar() { vista = {x: 0, y: 0, k: 1}; aplica(); }
const zoom = (f, cx, cy) => { const w = caja.clientWidth, h = caja.clientHeight, s = 2 * tam / Math.min(w, h) / vista.k; const px = vista.x + (cx - w / 2) * s, py = vista.y + (cy - h / 2) * s; vista.k = Math.min(8, Math.max(.6, vista.k * f)); const s2 = 2 * tam / Math.min(w, h) / vista.k; vista.x = px - (cx - w / 2) * s2; vista.y = py - (cy - h / 2) * s2; aplica(); };
document.getElementById("mas").onclick = () => zoom(1.35, caja.clientWidth / 2, caja.clientHeight / 2);
document.getElementById("menos").onclick = () => zoom(1 / 1.35, caja.clientWidth / 2, caja.clientHeight / 2);
document.getElementById("centrar").onclick = centrar;
caja.addEventListener("wheel", ev => { if (ev.target.closest(".carta")) return; ev.preventDefault(); const r = caja.getBoundingClientRect(); zoom(ev.deltaY < 0 ? 1.15 : 1 / 1.15, ev.clientX - r.left, ev.clientY - r.top); }, {passive: false});
const punteros = new Map(); let movio = false, dist0 = 0;
caja.addEventListener("pointerdown", ev => { if (ev.target.closest(".zoom, .st, .carta")) return; punteros.set(ev.pointerId, [ev.clientX, ev.clientY]); movio = false; if (punteros.size === 2) { const [a, b] = [...punteros.values()]; dist0 = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
caja.addEventListener("pointermove", ev => {
  if (!punteros.has(ev.pointerId)) return;
  const [x0, y0] = punteros.get(ev.pointerId); punteros.set(ev.pointerId, [ev.clientX, ev.clientY]);
  if (punteros.size === 2) { const [a, b] = [...punteros.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]); const r = caja.getBoundingClientRect(); if (dist0) zoom(d / dist0, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top); dist0 = d; movio = true; return; }
  const dx = ev.clientX - x0, dy = ev.clientY - y0;
  if (!movio && Math.hypot(dx, dy) < 4) return;
  if (!movio) caja.setPointerCapture(ev.pointerId);
  movio = true; caja.classList.add("arrastra");
  const s = 2 * tam / Math.min(caja.clientWidth, caja.clientHeight) / vista.k; vista.x -= dx * s; vista.y -= dy * s; aplica();
});
const suelta = ev => { punteros.delete(ev.pointerId); caja.classList.remove("arrastra"); if (punteros.size < 2) dist0 = 0; setTimeout(() => movio = false, 0); };
caja.addEventListener("pointerup", suelta); caja.addEventListener("pointercancel", suelta);
new ResizeObserver(aplica).observe(caja);
if (!reducido.matches) caja.classList.add("mueve");
reducido.addEventListener("change", () => caja.classList.toggle("mueve", !reducido.matches));
abre();
}
</script></html>"""


def main():
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    stk = json.loads(STICKERS.read_text(encoding="utf-8")) if STICKERS.exists() else {}
    j = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")  # noqa: E731
    SALIDA.write_text(PAGINA.replace("__DATOS__", j(datos())).replace("__STICKERS__", j(stk)), encoding="utf-8")
    print(SALIDA)


if __name__ == "__main__":
    main()
