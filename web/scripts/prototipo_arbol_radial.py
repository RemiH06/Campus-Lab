"""
Prototipo local de la vista "Árbol" circular para el fragmento mosaico-especies: una rueda de herbario que clasifica la
colección del centro (la vida) hacia el borde (cada especie), con calcomanías de fotos propias alrededor.

Usa el especies.json local y las fotos publicadas en campuslab (miniatura de 300 px). No toca Liferay.
Uso (desde la raíz del repo): python web/scripts/prototipo_arbol_radial.py
Salida: catalogo/salida/prototipos/arbol_radial.html (se abre con doble clic; necesita internet para las fotos)
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1].parent
ESPECIES = REPO / "catalogo" / "salida" / "liferay_subir" / "especies" / "especies.json"
SALIDA = REPO / "catalogo" / "salida" / "prototipos" / "arbol_radial.html"
PARTES = ["general", "arbol_completo", "flor", "hoja", "fruto", "tronco"]


def datos():
    out = []
    for e in json.loads(ESPECIES.read_text(encoding="utf-8"))["especies"]:
        f = next((e["fotos"][p]["f"] for p in PARTES if p in e["fotos"]), "")
        out.append([e["id"], e["sci"], e["com"] if e["com"] != e["sci"] else "", e["grupo"], e.get("lin") or [], f])
    return out


PAGINA = r"""<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Prototipo: árbol circular de especies</title>
<link rel="preconnect" href="https://fonts.bunny.net"><link href="https://fonts.bunny.net/css?family=figtree:400,600,700" rel="stylesheet">
<style>
/* Concepto: una rueda de herbario. El centro es la vida; cada anillo, un rango (reino, filo, clase, orden, familia,
   género); el borde, cada especie con su foto. Alrededor, calcomanías de quienes viven en el campus. */
:root{color-scheme:light dark;--bg:light-dark(#f3f6f5,#0c171e);--sf:light-dark(#fbfcfc,#13222b);--ink:light-dark(#12283a,#e3ece9);--ink2:light-dark(#4a5d69,#9db0b5);--line:light-dark(#d2dcdb,#29404a);--acc:light-dark(#c03e67,#f2809c);--leaf:light-dark(#7a5a3e,#c9a27e);--ease:cubic-bezier(.23,1,.32,1)}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Figtree,system-ui,sans-serif;padding:24px max(4vw,16px) 40px}
h1{font-size:clamp(26px,4vw,40px);line-height:1.05;letter-spacing:-.02em;margin:0 0 6px}
.sub{color:var(--ink2);max-width:68ch;margin:0 0 16px}
.barra{display:flex;flex-wrap:wrap;gap:8px;align-items:center;margin-bottom:12px}
.barra select,.barra button{font:inherit;font-size:15px;min-height:40px;padding:6px 14px;border-radius:99px;border:1.5px solid var(--line);background:var(--sf);color:var(--ink);cursor:pointer}
.barra button:focus-visible,.barra select:focus-visible,.st:focus-visible,svg a:focus-visible,.nodo:focus-visible{outline:2px solid var(--acc);outline-offset:3px}
.barra .cuenta{color:var(--ink2);font-size:14px;margin-left:auto}
.caja{position:relative;background:var(--sf);border:1px solid var(--line);border-radius:14px;overflow:hidden;height:min(82vh,900px);touch-action:none;cursor:grab}
.caja.arrastra{cursor:grabbing}
svg.rueda{position:absolute;inset:0;width:100%;height:100%;display:block}
.anillo{fill:none;stroke:var(--line);stroke-dasharray:2 5}
.rango{font-size:11px;fill:var(--ink2);letter-spacing:.02em}
.rama{fill:none;stroke:var(--ink2);stroke-width:1.3;opacity:.5;transition:stroke 160ms var(--ease),opacity 160ms var(--ease),stroke-width 160ms var(--ease)}
.rama.on{stroke:var(--acc);opacity:1;stroke-width:2.2}
.nodo{cursor:pointer}
.nodo circle{fill:var(--acc);stroke:var(--sf);stroke-width:2}
.nodo.cerrado circle{fill:var(--sf);stroke:var(--acc);stroke-width:2;stroke-dasharray:3 2}
.nodo text,.hoja text{font-size:12.5px;fill:var(--ink);paint-order:stroke;stroke:var(--sf);stroke-width:4px;stroke-linejoin:round}
.nodo text.gen,.hoja text i{font-style:italic}
.hoja text .c{font-weight:600}
.hoja text .s{fill:var(--ink2);font-style:italic;font-size:11.5px}
.hoja .marco{fill:var(--sf);stroke:var(--line);stroke-width:1}
.hoja.on .marco{stroke:var(--acc);stroke-width:2.5}
.hoja .sin{fill:var(--acc);font-weight:700;font-size:14px;stroke:none}
.centro{fill:var(--acc)}.centro-t{fill:var(--sf);font-weight:700;font-size:14px;text-anchor:middle;dominant-baseline:middle}
/* calcomanías: recorte orgánico con borde blanco y sombra, como una estampa pegada a mano */
.st{position:absolute;width:clamp(74px,11vw,128px);aspect-ratio:1;padding:0;border:0;background:none;cursor:pointer;z-index:2;transform:rotate(var(--r,0deg))}
.st img{width:100%;height:100%;object-fit:cover;display:block;border-radius:var(--forma);border:5px solid #fbfcfc;box-shadow:0 2px 3px rgba(8,20,28,.18),0 8px 18px rgba(8,20,28,.16);background:#fbfcfc}
.st span{position:absolute;left:50%;bottom:-8px;transform:translateX(-50%) rotate(calc(-1*var(--r,0deg)));background:var(--ink);color:var(--sf);font-size:12px;font-weight:600;padding:2px 8px;border-radius:99px;white-space:nowrap;opacity:0;transition:opacity 160ms var(--ease)}
.st:hover span,.st:focus-visible span,.st.on span{opacity:1}
.st.on img{border-color:light-dark(#f7d3de,#5a2236)}
.zoom{position:absolute;right:12px;bottom:12px;z-index:3;display:flex;flex-direction:column;gap:6px}
.zoom button{width:40px;height:40px;border-radius:10px;border:1.5px solid var(--line);background:var(--sf);color:var(--ink);font:600 18px Figtree,sans-serif;cursor:pointer}
.zoom button:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.nota{font-size:14px;color:var(--ink2);margin-top:10px}
/* animación: solo si el script la activa (clase .vivo); sin JS o con movimiento reducido, todo queda en su lugar */
.vivo .rama{stroke-dasharray:var(--l) var(--l);stroke-dashoffset:var(--l);animation:crece 900ms var(--ease) forwards;animation-delay:calc(var(--d) * 140ms)}
.vivo .hoja,.vivo .nodo{opacity:0;animation:aparece 500ms var(--ease) forwards;animation-delay:calc(var(--d) * 140ms + 300ms)}
.vivo .st{animation:mece 7s ease-in-out infinite;animation-delay:var(--retraso)}
@keyframes crece{to{stroke-dashoffset:0}}
@keyframes aparece{to{opacity:1}}
@keyframes mece{0%,100%{transform:rotate(var(--r)) translateY(0)}50%{transform:rotate(calc(var(--r) + 2deg)) translateY(-5px)}}
@media (prefers-reduced-motion:reduce){.vivo .rama,.vivo .hoja,.vivo .nodo,.vivo .st{animation:none;opacity:1;stroke-dashoffset:0}}
@media (max-width:600px){.st{width:56px}.st:nth-of-type(n+5){display:none}.st img{border-width:4px}.caja{height:72vh}}
</style>
<h1>Árbol circular de especies</h1>
<p class="sub">Prototipo para la vista "Árbol" del mosaico. El centro es la vida y cada anillo es un rango (reino, filo, clase, orden, familia, género); en el borde, cada especie con su foto. Toca un punto para cerrar o abrir su grupo y una calcomanía para resaltar su rama. Arrastra para moverte, rueda o pellizca para acercar.</p>
<div class="barra">
  <label for="col" class="sr" style="position:absolute;left:-9999px">Colección</label>
  <select id="col"></select>
  <button type="button" id="familias">Solo familias</button>
  <button type="button" id="todo">Abrir todo</button>
  <span class="cuenta" id="cuenta"></span>
</div>
<div class="caja" id="caja">
  <svg class="rueda" id="svg" role="img" aria-labelledby="svgt"><title id="svgt">Árbol taxonómico circular</title><g id="mundo"></g></svg>
  <div class="zoom"><button type="button" id="mas" aria-label="Acercar" title="Acercar">+</button><button type="button" id="menos" aria-label="Alejar" title="Alejar">−</button><button type="button" id="centrar" aria-label="Ver la rueda completa" title="Ver completa">⤢</button></div>
</div>
<p class="nota">Datos: especies.json local (fotos desde campuslab.iteso.mx). Las calcomanías son las mismas fotos con recorte orgánico; con fondo quitado se verían como el animal o la planta sola.</p>
<script>
{
const D = __DATOS__;
const RANGOS = ["reino", "filo", "clase", "orden", "familia", "género"];
const FORMAS = ["48% 52% 44% 56% / 55% 45% 53% 47%", "58% 42% 50% 50% / 46% 58% 42% 54%", "44% 56% 60% 40% / 50% 44% 56% 50%", "52% 48% 40% 60% / 60% 50% 50% 40%"];
const NS = "http://www.w3.org/2000/svg";
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const foto = f => !f ? "" : (f[0] === "/" ? encodeURI(f) : "/documents/d/campuslab/" + encodeURIComponent(f)) + "?imageThumbnail=1";
const url = f => "https://campuslab.iteso.mx" + foto(f);
const svg = document.getElementById("svg"), mundo = document.getElementById("mundo"), caja = document.getElementById("caja");
const sel = document.getElementById("col");
const grupos = [...new Set(D.map(e => e[3]))].sort((a, b) => a.localeCompare(b, "es"));
sel.innerHTML = grupos.map(g => `<option ${g === "Biodiversidad general" ? "selected" : ""}>${esc(g)}</option>`).join("");
let cerrados = new Set(), vista = {x: 0, y: 0, k: 1}, R = 0, tam = 0;

// jerarquía: raíz -> rangos no vacíos -> especie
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

function pinta(animar) {
  const lista = D.filter(e => e[3] === sel.value);
  const raiz = arbol(lista);
  const prof = Math.max(...lista.map(e => (e[4] || []).filter(Boolean).length)) + 1;
  // hojas visibles en orden; cada una con su ángulo
  const hojas = [];
  const recorre = n => { if (n.hoja || cerrados.has(n.k)) { hojas.push(n); return; } n.c.forEach(recorre); };
  recorre(raiz);
  const L = hojas.length, paso = 2 * Math.PI / Math.max(L, 1);
  R = Math.max(240, L * 50 / (2 * Math.PI));             // 50 px de arco por hoja: cabe la foto de 38 px
  const anillo = R / prof;
  hojas.forEach((h, i) => h.a = -Math.PI / 2 + paso * (i + .5));
  const ubica = n => {
    n.r = n.hoja ? R : (cerrados.has(n.k) ? n.d * anillo : n.d * anillo);
    if (n.hoja || cerrados.has(n.k)) return;
    n.c.forEach(ubica);
    n.a = (n.c[0].a + n.c[n.c.length - 1].a) / 2;
  };
  ubica(raiz); raiz.r = 0;
  let html = "";
  for (let d = 1; d < prof; d++) html += `<circle class="anillo" r="${(d * anillo).toFixed(1)}"/><text class="rango" x="4" y="${(-d * anillo + 14).toFixed(1)}">${RANGOS[d - 1] || ""}</text>`;
  const ramas = [], nodos = [], hs = [];
  const dibuja = n => {
    if (n.hoja || cerrados.has(n.k)) return;
    for (const c of n.c) {
      const grande = Math.abs(c.a - n.a) > Math.PI ? 1 : 0, giro = c.a > n.a ? 1 : 0;
      const dd = n.r ? `M${P(n.r, n.a)}A${n.r.toFixed(1)},${n.r.toFixed(1)} 0 ${grande} ${giro} ${P(n.r, c.a)}L${P(c.r, c.a)}` : `M0,0L${P(c.r, c.a)}`;
      const largo = (n.r * Math.abs(c.a - n.a) + (c.r - n.r)).toFixed(0);
      ramas.push(`<path class="rama" data-k="${esc(c.k)}" style="--l:${largo};--d:${n.d}" d="${dd}"/>`);
      dibuja(c);
    }
    if (n.d) {
      const [x, y] = polar(n.r, n.a), deg = n.a * 180 / Math.PI, izq = Math.cos(n.a) < 0;
      nodos.push(`<g class="nodo" tabindex="0" role="button" aria-label="${esc(n.n)}: cerrar grupo" data-k="${esc(n.k)}" style="--d:${n.d}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="5"/><text class="${n.rango === "género" ? "gen" : ""}" transform="translate(${x.toFixed(1)},${y.toFixed(1)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? 8 : -8}" y="-6" text-anchor="${izq ? "start" : "end"}">${esc(n.n)}</text></g>`);
    }
  };
  dibuja(raiz);
  for (const h of hojas) {
    const [x, y] = polar(h.r, h.a), deg = h.a * 180 / Math.PI, izq = Math.cos(h.a) < 0;
    if (!h.hoja) { // grupo cerrado: queda en su anillo, punteado, con su cuenta
      nodos.push(`<g class="nodo cerrado" tabindex="0" role="button" aria-label="${esc(h.n)}: abrir grupo de ${h.cuenta} especies" data-k="${esc(h.k)}" style="--d:${h.d}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="7"/><text transform="translate(${x.toFixed(1)},${y.toFixed(1)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? -12 : 12}" y="4" text-anchor="${izq ? "end" : "start"}">${esc(h.n)} (${h.cuenta})</text></g>`);
      continue;
    }
    const e = h.e, nombre = e[2] || e[1], f = e[5];
    const img = f ? `<clipPath id="c-${esc(e[0])}"><circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="19"/></clipPath><image href="${esc(url(f))}" x="${(x - 19).toFixed(1)}" y="${(y - 19).toFixed(1)}" width="38" height="38" preserveAspectRatio="xMidYMid slice" clip-path="url(#c-${esc(e[0])})"/>` : `<text class="sin" x="${x.toFixed(1)}" y="${(y + 5).toFixed(1)}" text-anchor="middle">?</text>`;
    hs.push(`<a class="hoja" href="https://campuslab.iteso.mx/especie?id=${encodeURIComponent(e[0])}" data-k="${esc(h.k)}" style="--d:${h.d}"><circle class="marco" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="21"/>${img}<text transform="translate(${x.toFixed(1)},${y.toFixed(1)}) rotate(${izq ? deg + 180 : deg})" x="${izq ? -28 : 28}" y="-1" text-anchor="${izq ? "end" : "start"}"><tspan class="c">${esc(nombre)}</tspan>${e[2] ? `<tspan class="s" x="${izq ? -28 : 28}" dy="14">${esc(e[1])}</tspan>` : ""}</text><title>${esc(nombre)}${e[2] ? " (" + esc(e[1]) + ")" : ""}</title></a>`);
  }
  html += ramas.join("") + `<circle class="centro" r="${Math.min(30, anillo * .45).toFixed(1)}"/><text class="centro-t">Vida</text>` + nodos.join("") + hs.join("");
  mundo.innerHTML = html;
  tam = R + 240;
  document.getElementById("cuenta").textContent = lista.length + " especies · " + L + " puntas visibles";
  stickers(raiz, lista);
  if (animar && !matchMedia("(prefers-reduced-motion: reduce)").matches) { caja.classList.remove("vivo"); void caja.offsetWidth; caja.classList.add("vivo"); }
  centrar();
}

// calcomanías: una por clase (o por orden si hay pocas clases), de la especie con foto; van a las orillas de la caja
function stickers(raiz, lista) {
  caja.querySelectorAll(".st").forEach(s => s.remove());
  const clases = new Map();
  for (const e of lista) {
    if (!e[5]) continue;
    const lin = e[4] || [], clave = lin[2] || lin[1] || e[3];
    if (!clases.has(clave)) clases.set(clave, e);
  }
  let cand = [...clases.entries()];
  if (cand.length < 4) { const m = new Map(); for (const e of lista) if (e[5] && !m.has((e[4] || [])[3])) m.set((e[4] || [])[3], e); cand = [...m.entries()]; }
  const lugares = [[2, 3], [2, 3, 1], [2, 76], [1, 40], [2, 40, 1]];  // [orilla, alto, 1 = desde la derecha]; abajo a la derecha van los botones de zoom
  cand.slice(0, lugares.length).forEach(([clave, e], i) => {
    const b = document.createElement("button");
    b.type = "button"; b.className = "st";
    const r = ((i * 37) % 17) - 8;
    b.style.cssText = `${lugares[i][2] ? "right" : "left"}:${lugares[i][0]}%;top:${lugares[i][1]}%;--r:${r}deg;--forma:${FORMAS[i % FORMAS.length]};--retraso:${-i * 0.9}s`;
    b.setAttribute("aria-label", "Resaltar " + clave);
    b.innerHTML = `<img src="${esc(url(e[5]))}" alt="${esc(e[2] || e[1])}" loading="lazy"><span>${esc(clave)}</span>`;
    b.onclick = () => resalta(clave, b);
    caja.appendChild(b);
  });
}
function resalta(clave, b) {
  const ya = b.classList.contains("on");
  caja.querySelectorAll(".st.on").forEach(s => s.classList.remove("on"));
  mundo.querySelectorAll(".on").forEach(x => x.classList.remove("on"));
  if (ya) return;
  b.classList.add("on");
  mundo.querySelectorAll(".rama, .hoja").forEach(x => { if (x.dataset.k.includes("/" + clave + "/") || x.dataset.k.endsWith("/" + clave)) x.classList.add("on"); });
  const e = D.find(x => x[3] === sel.value && ((x[4] || []).includes(clave)));
  if (e) mundo.querySelectorAll(".hoja").forEach(h => { const id = h.dataset.k.slice(2); const sp = D.find(x => x[0] === id); if (sp && (sp[4] || []).includes(clave)) h.classList.add("on"); });
}
// camino de la raíz a la especie al pasar o enfocar
mundo.addEventListener("pointerover", ev => { const h = ev.target.closest(".hoja"); if (!h || caja.querySelector(".st.on")) return; mundo.querySelectorAll(".rama.on").forEach(x => x.classList.remove("on")); const sp = D.find(x => x[0] === h.dataset.k.slice(2)); let k = ""; for (const n of (sp[4] || [])) { if (!n) continue; k += "/" + n; const r = mundo.querySelector(`.rama[data-k="${CSS.escape(k)}"]`); if (r) r.classList.add("on"); } const r = mundo.querySelector(`.rama[data-k="${CSS.escape(h.dataset.k)}"]`); if (r) r.classList.add("on"); });
mundo.addEventListener("pointerout", ev => { if (ev.target.closest(".hoja") && !caja.querySelector(".st.on")) mundo.querySelectorAll(".rama.on").forEach(x => x.classList.remove("on")); });
const alterna = n => { const k = n.dataset.k; cerrados.has(k) ? cerrados.delete(k) : cerrados.add(k); pinta(false); };
mundo.addEventListener("click", ev => { const n = ev.target.closest(".nodo"); if (n && !movio) alterna(n); });
mundo.addEventListener("keydown", ev => { const n = ev.target.closest(".nodo"); if (n && (ev.key === "Enter" || ev.key === " ")) { ev.preventDefault(); alterna(n); } });
document.getElementById("todo").onclick = () => { cerrados.clear(); pinta(true); };
document.getElementById("familias").onclick = () => { soloFamilias(); pinta(true); };
const soloFamilias = () => { cerrados.clear(); const raiz = arbol(D.filter(e => e[3] === sel.value)); const f = n => { if (n.hoja) return; if (n.rango === "familia") { cerrados.add(n.k); return; } n.c.forEach(f); }; f(raiz); };
const abre = () => { cerrados.clear(); if (D.filter(e => e[3] === sel.value).length > 120) soloFamilias(); pinta(true); };  // colecciones grandes abren por familias para poder leerse
sel.onchange = abre;

// moverse y acercar: viewBox con arrastre, rueda, pellizco y botones
const aplica = () => { const w = caja.clientWidth, h = caja.clientHeight, s = 2 * tam / Math.min(w, h) / vista.k; svg.setAttribute("viewBox", `${(vista.x - w * s / 2).toFixed(1)} ${(vista.y - h * s / 2).toFixed(1)} ${(w * s).toFixed(1)} ${(h * s).toFixed(1)}`); };
function centrar() { vista = {x: 0, y: 0, k: 1}; aplica(); }
const zoom = (f, cx, cy) => { const w = caja.clientWidth, h = caja.clientHeight, s = 2 * tam / Math.min(w, h) / vista.k; const px = vista.x + (cx - w / 2) * s, py = vista.y + (cy - h / 2) * s; vista.k = Math.min(8, Math.max(.6, vista.k * f)); const s2 = 2 * tam / Math.min(w, h) / vista.k; vista.x = px - (cx - w / 2) * s2; vista.y = py - (cy - h / 2) * s2; aplica(); };
document.getElementById("mas").onclick = () => zoom(1.35, caja.clientWidth / 2, caja.clientHeight / 2);
document.getElementById("menos").onclick = () => zoom(1 / 1.35, caja.clientWidth / 2, caja.clientHeight / 2);
document.getElementById("centrar").onclick = centrar;
caja.addEventListener("wheel", ev => { ev.preventDefault(); const r = caja.getBoundingClientRect(); zoom(ev.deltaY < 0 ? 1.15 : 1 / 1.15, ev.clientX - r.left, ev.clientY - r.top); }, {passive: false});
const punteros = new Map(); let movio = false, dist0 = 0;
caja.addEventListener("pointerdown", ev => { if (ev.target.closest(".zoom, .st")) return; punteros.set(ev.pointerId, [ev.clientX, ev.clientY]); movio = false; if (punteros.size === 2) { const [a, b] = [...punteros.values()]; dist0 = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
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
caja.addEventListener("click", ev => { if (movio) { ev.preventDefault(); ev.stopPropagation(); } }, true);
new ResizeObserver(aplica).observe(caja);
abre();
}
</script></html>"""


def main():
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(PAGINA.replace("__DATOS__", json.dumps(datos(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")), encoding="utf-8")
    print(SALIDA)


if __name__ == "__main__":
    main()
