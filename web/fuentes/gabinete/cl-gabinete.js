/* ═══ Gabinete del campus · cl-gabinete.js (Documentos y Medios) ═══
   Un solo módulo que el fragmento mosaico-especies carga SOLO cuando hace falta (vista Árbol o botón "Hacer una
   lámina"): el resto de la página no pesa más.
   · rueda(host, lista, op): la vista Árbol como rueda de herbario (del centro, la vida, al borde, cada especie), con
     su carta que se voltea, el pulso de savia y las calcomanías que se apartan del cursor.
   · lamina(op): el generador de láminas (rueda, mosaico, cifras y ficha), con escalas de formalidad e información,
     imágenes (ninguna, fotos o stickers), tamaños y salida en PNG, SVG y PDF, todo armado en el navegador.
   Vara de medida: los temas tarot, elixir y shui de iroFactory y las láminas de Mapo; las piezas son nuevas.
   Fuente: web/fuentes/gabinete/ del repo de Campus Lab. */

const RANGOS = ["reino", "filo", "clase", "orden", "familia", "género"];
const PARTES = ["general", "arbol_completo", "flor", "hoja", "fruto", "tronco"];
let BASE = "/documents/d/campuslab/", BASE_ST = BASE;
/* rutas de fotos y stickers (en el sitio, las de Documentos y Medios; en la prueba local, otras) */
export function rutas(r) { if (r.base) BASE = r.base; BASE_ST = r.stickers || BASE; }
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const F = v => (+v).toFixed(1);
const polar = (r, a) => [r * Math.cos(a), r * Math.sin(a)];
const P = (r, a) => polar(r, a).map(F).join(",");
const corta = (t, px, letra = 6.6) => { const max = Math.max(3, Math.floor(px / letra)); return t.length > max ? t.slice(0, max - 1) + "…" : t; };
const romano = n => { let s = ""; for (const [v, r] of [[1000, "M"], [900, "CM"], [500, "D"], [400, "CD"], [100, "C"], [90, "XC"], [50, "L"], [40, "XL"], [10, "X"], [9, "IX"], [5, "V"], [4, "IV"], [1, "I"]]) while (n >= v) { s += r; n -= v; } return s; };
const reducido = () => matchMedia("(prefers-reduced-motion: reduce)").matches;
const parte = e => PARTES.find(p => e.fotos && e.fotos[p]);
export const foto = (e, tam = "chica") => { const p = parte(e); if (!p) return ""; const f = e.fotos[p].f; return (f[0] === "/" ? encodeURI(f) : BASE + encodeURIComponent(f)) + (tam === "chica" ? "?imageThumbnail=1" : tam === "grande" ? "?imagePreview=1" : ""); };
export const sticker = e => !e.st ? "" : BASE_ST === BASE ? BASE + encodeURIComponent(e.id + "-st") : BASE_ST + encodeURIComponent(e.id) + ".png";
const nombre = e => (e.com && e.com !== e.sci ? e.com : e.sci);

/* ── estilos: una sola vez por página ── */
function estilos() {
  if (document.getElementById("cl-gab-css")) return;
  const s = document.createElement("style");
  s.id = "cl-gab-css";
  s.textContent = CSS;
  document.head.appendChild(s);
}

/* ═══ Jerarquía y acomodo radial (compartido por la vista y la lámina) ═══ */
export function arbol(lista) {
  const raiz = {k: "", n: "Vida", d: 0, h: new Map()};
  for (const e of lista) {
    let p = raiz;
    (e.lin || []).forEach((n, i) => {
      if (!n) return;
      const k = p.k + "/" + n;
      if (!p.h.has(k)) p.h.set(k, {k, n, d: p.d + 1, rango: RANGOS[i], h: new Map()});
      p = p.h.get(k);
    });
    p.h.set("e:" + e.id, {k: "e:" + e.id, e, d: p.d + 1, hoja: true});
  }
  const ordena = n => { n.c = [...(n.h || new Map()).values()].sort((a, b) => (a.hoja - b.hoja) || String(a.n || a.e.sci).localeCompare(b.n || b.e.sci, "es")); n.c.forEach(ordena); n.cuenta = n.hoja ? 1 : n.c.reduce((s, x) => s + x.cuenta, 0); };
  ordena(raiz);
  return raiz;
}
export const familias = raiz => { const out = new Set(); const f = n => { if (n.hoja) return; if (n.rango === "familia") { out.add(n.k); return; } n.c.forEach(f); }; f(raiz); return out; };

/* acomoda la rueda: cada hoja visible (especie o grupo cerrado) un ángulo; cada grupo a la mitad de sus hijos */
function acomoda(raiz, cerrados, paso0 = 50) {
  const hojas = [];
  const recorre = n => { if (n.hoja || cerrados.has(n.k)) { hojas.push(n); return; } n.c.forEach(recorre); };
  recorre(raiz);
  const prof = Math.max(1, ...hojas.map(h => h.d)) ;
  const L = hojas.length, paso = 2 * Math.PI / Math.max(L, 1);
  const R = Math.max(240, L * paso0 / (2 * Math.PI)), anillo = R / Math.max(prof, 2);
  hojas.forEach((h, i) => h.a = -Math.PI / 2 + paso * (i + .5));
  const ubica = n => { n.r = n.hoja ? R : n.d * anillo; if (n.hoja || cerrados.has(n.k)) { n.a0 = n.a1 = n.a; return; } n.c.forEach(ubica); n.a = (n.c[0].a + n.c[n.c.length - 1].a) / 2; n.a0 = n.c[0].a0; n.a1 = n.c[n.c.length - 1].a1; };
  ubica(raiz); raiz.r = 0;
  return {raiz, hojas, L, paso, R, anillo, prof};
}

/* el dibujo de la rueda como SVG (sin <svg>): lo usan la vista interactiva y la lámina.
   op: {imagen: "fotos"|"stickers"|"ninguna", nombres: 0..2, deco: 0..2, cerrados, fotoUrl, idClip} */
function svgRueda(lay, op) {
  const {raiz, hojas, paso, R, anillo, prof} = lay, cerrados = op.cerrados;
  const marco = R + (op.nombres ? 215 : 60);
  let html = "";
  const hueco = Math.min(paso * .22, .035), arcos = [], gajos = [];
  const arco = (r, a0, a1, cls) => { if (a1 - a0 < .004) return ""; return `<path class="${cls}" d="M${P(r, a0)}A${F(r)},${F(r)} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${P(r, a1)}"/>`; };
  const nivelGajo = Math.min(3, prof - 1);
  const segmentos = n => {
    if (n.hoja) return;
    if (n.d) {
      const a0 = n.a0 - paso / 2 + hueco, a1 = n.a1 + paso / 2 - hueco, r = n.d * anillo;
      arcos.push(arco(r + 6, a0, a1, "g-an") + (op.deco ? arco(r + 11, a0, a1, "g-an g-p") : ""));
      if (op.deco && n.d === nivelGajo) { const a = n.a0 - paso / 2; gajos.push(`<line class="g-gajo" x1="${F(Math.cos(a) * r)}" y1="${F(Math.sin(a) * r)}" x2="${F(Math.cos(a) * (marco - 14))}" y2="${F(Math.sin(a) * (marco - 14))}"/>`); }
    }
    if (!cerrados.has(n.k)) n.c.forEach(segmentos);
  };
  segmentos(raiz);
  html += gajos.join("") + arcos.join("");
  if (op.nombres > 1) for (let d = 1; d < prof; d++) {
    const r = d * anillo + 16, id = (op.idClip || "g") + "-arco" + d;
    html += `<path id="${id}" fill="none" d="M${P(r, -Math.PI * .75)}A${F(r)},${F(r)} 0 0 1 ${P(r, -Math.PI * .25)}"/><text class="g-rango"><textPath href="#${id}" startOffset="50%" text-anchor="middle">${RANGOS[d - 1] || ""}</textPath></text>`;
  }
  if (op.deco) html += `<circle class="g-marco" r="${F(marco)}"/>` + (op.deco > 1 ? `<circle class="g-an g-p" r="${F(marco - 7)}"/><circle class="g-marco" r="${F(marco - 14)}"/>` : "");
  const ramas = [], nodos = [], hs = [];
  const dibuja = n => {
    if (n.hoja || cerrados.has(n.k)) return;
    for (const c of n.c) {
      const dd = n.r ? `M${P(n.r, n.a)}A${F(n.r)},${F(n.r)} 0 ${Math.abs(c.a - n.a) > Math.PI ? 1 : 0} ${c.a > n.a ? 1 : 0} ${P(n.r, c.a)}L${P(c.r, c.a)}` : `M0,0L${P(c.r, c.a)}`;
      ramas.push(`<path class="g-rama" data-k="${esc(c.k)}" style="--l:${(n.r * Math.abs(c.a - n.a) + (c.r - n.r)).toFixed(0)};--d:${n.d}" d="${dd}"/>`);
      dibuja(c);
    }
    if (n.d && op.nombres) {
      const [x, y] = polar(n.r, n.a), deg = n.a * 180 / Math.PI, izq = Math.cos(n.a) < 0;
      nodos.push(`<g class="g-nodo" ${op.interactiva ? `tabindex="0" role="button" aria-label="${esc(n.n)}: cerrar grupo"` : ""} data-k="${esc(n.k)}" style="--d:${n.d}"><circle cx="${F(x)}" cy="${F(y)}" r="5"/><text class="${n.rango === "género" ? "g-gen" : ""}" transform="translate(${F(x)},${F(y)}) rotate(${F(izq ? deg + 180 : deg)})" x="${izq ? 8 : -8}" y="-6" text-anchor="${izq ? "start" : "end"}">${esc(corta(n.n, anillo - 18))}</text>${op.interactiva ? `<title>${esc(n.rango + ": " + n.n)}</title>` : ""}</g>`);
    } else if (n.d) { const [x, y] = polar(n.r, n.a); nodos.push(`<g class="g-nodo"><circle cx="${F(x)}" cy="${F(y)}" r="3.5"/></g>`); }
  };
  dibuja(raiz);
  for (const h of hojas) {
    const [x, y] = polar(h.r, h.a), deg = h.a * 180 / Math.PI, izq = Math.cos(h.a) < 0;
    const rot = `transform="translate(${F(x)},${F(y)}) rotate(${F(izq ? deg + 180 : deg)})"`;
    if (!h.hoja) {
      nodos.push(`<g class="g-nodo g-cerrado" ${op.interactiva ? `tabindex="0" role="button" aria-label="${esc(h.n)}: abrir grupo de ${h.cuenta} especies"` : ""} data-k="${esc(h.k)}" style="--d:${h.d}"><circle cx="${F(x)}" cy="${F(y)}" r="7"/><text ${rot} x="${izq ? -12 : 12}" y="4" text-anchor="${izq ? "end" : "start"}">${esc(h.n)} (${h.cuenta})</text></g>`);
      continue;
    }
    const e = h.e, cid = (op.idClip || "g") + "-c-" + e.id;
    let img = "";
    const st = op.imagen === "stickers" && op.stickerUrl(e), fu = op.imagen !== "ninguna" && op.fotoUrl(e);
    if (st) img = `<image href="${esc(st)}" x="${F(x - 22)}" y="${F(y - 22)}" width="44" height="44" preserveAspectRatio="xMidYMid meet"/>`;
    else if (fu) img = `<circle class="g-aro" cx="${F(x)}" cy="${F(y)}" r="21"/><clipPath id="${esc(cid)}"><circle cx="${F(x)}" cy="${F(y)}" r="19"/></clipPath><image href="${esc(fu)}" x="${F(x - 19)}" y="${F(y - 19)}" width="38" height="38" preserveAspectRatio="xMidYMid slice" clip-path="url(#${esc(cid)})"/>`;
    else img = `<circle class="g-aro" cx="${F(x)}" cy="${F(y)}" r="${op.imagen === "ninguna" ? 6 : 21}"/>` + (op.imagen === "ninguna" ? "" : `<text class="g-sin" x="${F(x)}" y="${F(y + 5)}" text-anchor="middle">?</text>`);
    const dx = op.imagen === "ninguna" ? 12 : 28;
    const txt = op.nombres ? `<text ${rot} x="${izq ? -dx : dx}" y="${op.nombres > 1 && e.com && e.com !== e.sci ? -1 : 4}" text-anchor="${izq ? "end" : "start"}"><tspan class="g-c">${esc(nombre(e))}</tspan>${op.nombres > 1 && e.com && e.com !== e.sci ? `<tspan class="g-s" x="${izq ? -dx : dx}" dy="14">${esc(e.sci)}</tspan>` : ""}</text>` : "";
    hs.push(`<g class="g-hoja" ${op.interactiva ? `tabindex="0" role="button" aria-label="${esc(nombre(e))}: ver su carta"` : ""} data-k="${esc(h.k)}" style="--d:${h.d}">${img}${txt}</g>`);
  }
  // núcleo: medallón deco (doble aro, punteado, rayos cortos y rombos cardinales)
  let nucleo = `<circle class="g-nu-aro" r="28"/>`;
  if (op.deco) {
    nucleo += Array.from({length: 24}, (_, i) => { const a = i * Math.PI / 12; return `<line class="g-nu-rayo" x1="${F(Math.cos(a) * 31)}" y1="${F(Math.sin(a) * 31)}" x2="${F(Math.cos(a) * (i % 2 ? 36 : 40))}" y2="${F(Math.sin(a) * (i % 2 ? 36 : 40))}"/>`; }).join("");
    nucleo += [0, 1, 2, 3].map(i => { const [x, y] = polar(46, i * Math.PI / 2); return `<rect class="g-nu-rombo" x="${F(x - 3)}" y="${F(y - 3)}" width="6" height="6" transform="rotate(45 ${F(x)} ${F(y)})"/>`; }).join("");
    nucleo += `<circle class="g-nu-p" r="23"/><circle class="g-nu-aro" r="19" style="fill:none"/>`;
  }
  nucleo += `<text class="g-nu-t">Vida</text>`;
  return {svg: html + ramas.join("") + nucleo + nodos.join("") + hs.join(""), marco};
}

/* ═══ La vista Árbol: rueda interactiva ═══
   lista: especies ya filtradas; op: {fichaUrl(e), cerrados: Set (opcional), grupo} */
export function rueda(host, lista, op) {
  estilos();
  host.innerHTML = `<div class="g-caja"><svg class="g-svg" role="img" aria-label="Árbol taxonómico circular"><g></g></svg>
    <div class="g-carta" hidden role="dialog" aria-label="Carta de la especie"><div class="g-carta-in">
      <div class="g-cara"><div class="g-num"></div><img alt=""><h3></h3><p class="g-sci"></p><div class="g-pie"><span class="g-fam"></span><span class="g-n"></span></div></div>
      <div class="g-cara g-dorso"><div class="g-num">Linaje</div><ul class="g-linaje"></ul><p class="g-dato"></p></div></div>
      <div class="g-acc"><button type="button" class="cl-btn" data-g="voltear">Voltear</button><a class="cl-btn" data-g="ir" href="#">Ver ficha</a><button type="button" class="cl-btn" data-g="cerrar">Cerrar</button></div></div>
    <div class="g-zoom"><button type="button" data-g="mas" aria-label="Acercar" title="Acercar">+</button><button type="button" data-g="menos" aria-label="Alejar" title="Alejar">−</button><button type="button" data-g="centrar" aria-label="Ver la rueda completa" title="Ver completa">⤢</button></div></div>`;
  const caja = host.querySelector(".g-caja"), svg = host.querySelector(".g-svg"), mundo = svg.firstChild, carta = host.querySelector(".g-carta");
  const porId = new Map(lista.map(e => [e.id, e]));
  let vista = {x: 0, y: 0, k: 1}, tam = 400, orden = [], movio = false;
  const cerrados = op.cerrados || new Set();
  const pinta = animar => {
    cierra();
    const lay = acomoda(arbol(lista), cerrados);
    orden = lay.hojas.filter(h => h.hoja).map(h => h.e.id);
    const {svg: s, marco} = svgRueda(lay, {imagen: "fotos", nombres: 2, deco: 2, cerrados, fotoUrl: e => foto(e), stickerUrl: sticker, interactiva: true, idClip: "v"});
    mundo.innerHTML = s;
    tam = marco + 20;
    calcomanias();
    if (animar && !reducido()) { caja.classList.remove("g-vivo"); void caja.offsetWidth; caja.classList.add("g-vivo"); }
    centrar();
  };
  // calcomanías: una por clase (u orden), de las que tienen sticker; si no hay stickers, no se ponen
  const calcomanias = () => {
    caja.querySelectorAll(".g-st").forEach(s => s.remove());
    const m = new Map(), nivel = new Set(lista.map(e => (e.lin || [])[2])).size >= 4 ? 2 : 3;
    for (const e of lista) { const c = (e.lin || [])[nivel] || e.grupo; if (e.st && !m.has(c)) m.set(c, e); }
    const lugares = [[2, 3], [2, 3, 1], [2, 74], [1, 38], [2, 38, 1], [2, 58, 1]];
    [...m.entries()].slice(0, lugares.length).forEach(([clave, e], i) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "g-st";
      b.style.cssText = `${lugares[i][2] ? "right" : "left"}:${lugares[i][0]}%;top:${lugares[i][1]}%;--r:${((i * 37) % 17) - 8}deg;--retraso:${-i * 1.3}s`;
      b.setAttribute("aria-label", "Resaltar " + clave + " (" + nombre(e) + ")");
      b.innerHTML = `<img src="${esc(sticker(e))}" alt="" loading="lazy"><span>${esc(clave)}</span>`;
      b.onclick = () => resalta(clave, b);
      caja.appendChild(b);
    });
  };
  const resalta = (clave, b) => {
    const ya = b.classList.contains("g-on");
    caja.querySelectorAll(".g-st.g-on").forEach(s => s.classList.remove("g-on")); mundo.querySelectorAll(".g-on").forEach(x => x.classList.remove("g-on"));
    if (ya) return;
    b.classList.add("g-on");
    mundo.querySelectorAll(".g-rama").forEach(x => { if (("/" + x.dataset.k + "/").includes("/" + clave + "/")) x.classList.add("g-on"); });
    mundo.querySelectorAll(".g-hoja").forEach(h => { const sp = porId.get(h.dataset.k.slice(2)); if (sp && (sp.lin || []).includes(clave)) { h.classList.add("g-on"); const r = mundo.querySelector(`.g-rama[data-k="${CSS.escape(h.dataset.k)}"]`); if (r) r.classList.add("g-on"); } });
  };
  const camino = id => { const sp = porId.get(id), ks = []; let k = ""; for (const n of (sp.lin || [])) { if (!n) continue; k += "/" + n; ks.push(k); } ks.push("e:" + id); return ks.map(k => mundo.querySelector(`.g-rama[data-k="${CSS.escape(k)}"]`)).filter(Boolean); };
  const abre = id => {
    const e = porId.get(id); if (!e) return;
    mundo.querySelectorAll(".g-savia,.g-sel").forEach(x => x.classList.remove("g-savia", "g-sel"));
    camino(id).forEach(r => r.classList.add("g-savia"));
    const h = mundo.querySelector(`.g-hoja[data-k="e:${CSS.escape(id)}"]`); if (h) h.classList.add("g-sel");
    const q = s => carta.querySelector(s);
    q(".g-num").textContent = romano(orden.indexOf(id) + 1);
    const img = q("img"), u = foto(e, "grande"); img.hidden = !u; if (u) { img.src = u; img.alt = "Foto de " + nombre(e); }
    q("h3").textContent = nombre(e); q(".g-sci").textContent = e.com && e.com !== e.sci ? e.sci : "";
    q(".g-fam").textContent = e.fam || ""; q(".g-n").textContent = e.n ? e.n + (e.n === 1 ? " ejemplar" : " ejemplares") : "";
    q(".g-linaje").innerHTML = (e.lin || []).map((n, i) => n ? `<li><span>${RANGOS[i]}</span><b>${esc(n)}</b></li>` : "").join("") + `<li><span>especie</span><b>${esc(e.sci)}</b></li>`;
    q(".g-dato").textContent = e.ori ? "Origen: " + e.ori : "";
    q('[data-g="ir"]').href = op.fichaUrl(e);
    carta.classList.remove("g-vuelta", "g-entra"); carta.hidden = false; void carta.offsetWidth; carta.classList.add("g-entra");
    q('[data-g="voltear"]').focus({preventScroll: true});
  };
  function cierra() { carta.hidden = true; mundo.querySelectorAll(".g-savia,.g-sel").forEach(x => x.classList.remove("g-savia", "g-sel")); }
  const alterna = n => { const k = n.dataset.k; cerrados.has(k) ? cerrados.delete(k) : cerrados.add(k); pinta(false); };
  mundo.addEventListener("pointerover", ev => { const h = ev.target.closest(".g-hoja"); if (!h || caja.querySelector(".g-st.g-on")) return; mundo.querySelectorAll(".g-rama.g-on").forEach(x => x.classList.remove("g-on")); camino(h.dataset.k.slice(2)).forEach(r => r.classList.add("g-on")); });
  mundo.addEventListener("pointerout", ev => { if (ev.target.closest(".g-hoja") && !caja.querySelector(".g-st.g-on")) mundo.querySelectorAll(".g-rama.g-on").forEach(x => x.classList.remove("g-on")); });
  mundo.addEventListener("click", ev => { if (movio) return; const n = ev.target.closest(".g-nodo[data-k]"); if (n) return alterna(n); const h = ev.target.closest(".g-hoja"); if (h) abre(h.dataset.k.slice(2)); });
  mundo.addEventListener("keydown", ev => { if (ev.key !== "Enter" && ev.key !== " ") return; const n = ev.target.closest(".g-nodo[data-k]"), h = ev.target.closest(".g-hoja"); if (!n && !h) return; ev.preventDefault(); n ? alterna(n) : abre(h.dataset.k.slice(2)); });
  caja.addEventListener("click", ev => { const b = ev.target.closest("[data-g]"); if (!b) return; const g = b.dataset.g;
    if (g === "voltear") carta.classList.toggle("g-vuelta"); else if (g === "cerrar") cierra();
    else if (g === "mas") zoom(1.35); else if (g === "menos") zoom(1 / 1.35); else if (g === "centrar") centrar(); });
  carta.querySelector(".g-carta-in").onclick = () => carta.classList.toggle("g-vuelta");
  caja.addEventListener("keydown", ev => { if (ev.key === "Escape" && !carta.hidden) cierra(); });
  // calcomanías que se apartan del cursor
  caja.addEventListener("pointermove", ev => {
    if (ev.pointerType !== "mouse" || reducido()) return;
    for (const s of caja.querySelectorAll(".g-st")) { const b = s.getBoundingClientRect(), dx = b.left + b.width / 2 - ev.clientX, dy = b.top + b.height / 2 - ev.clientY, d = Math.hypot(dx, dy), f = d < 170 ? (170 - d) / 170 * 26 : 0; s.style.setProperty("--hx", F(d ? dx / d * f : 0) + "px"); s.style.setProperty("--hy", F(d ? dy / d * f : 0) + "px"); }
  });
  caja.addEventListener("pointerleave", () => caja.querySelectorAll(".g-st").forEach(s => { s.style.setProperty("--hx", "0px"); s.style.setProperty("--hy", "0px"); }));
  // moverse y acercar
  const aplica = () => { const w = caja.clientWidth || 600, h = caja.clientHeight || 600, s = 2 * tam / Math.min(w, h) / vista.k; svg.setAttribute("viewBox", `${F(vista.x - w * s / 2)} ${F(vista.y - h * s / 2)} ${F(w * s)} ${F(h * s)}`); };
  function centrar() { vista = {x: 0, y: 0, k: 1}; aplica(); }
  function zoom(f, cx = caja.clientWidth / 2, cy = caja.clientHeight / 2) { const w = caja.clientWidth, h = caja.clientHeight, s = 2 * tam / Math.min(w, h) / vista.k, px = vista.x + (cx - w / 2) * s, py = vista.y + (cy - h / 2) * s; vista.k = Math.min(8, Math.max(.6, vista.k * f)); const s2 = 2 * tam / Math.min(w, h) / vista.k; vista.x = px - (cx - w / 2) * s2; vista.y = py - (cy - h / 2) * s2; aplica(); }
  caja.addEventListener("wheel", ev => { if (ev.target.closest(".g-carta") || !(ev.ctrlKey || ev.metaKey)) return; /* sin Ctrl la rueda del ratón mueve la página */ ev.preventDefault(); const r = caja.getBoundingClientRect(); zoom(ev.deltaY < 0 ? 1.15 : 1 / 1.15, ev.clientX - r.left, ev.clientY - r.top); }, {passive: false});
  const punteros = new Map(); let dist0 = 0;
  caja.addEventListener("pointerdown", ev => { if (ev.target.closest(".g-zoom, .g-st, .g-carta")) return; punteros.set(ev.pointerId, [ev.clientX, ev.clientY]); movio = false; if (punteros.size === 2) { const [a, b] = [...punteros.values()]; dist0 = Math.hypot(a[0] - b[0], a[1] - b[1]); } });
  caja.addEventListener("pointermove", ev => {
    if (!punteros.has(ev.pointerId)) return;
    const [x0, y0] = punteros.get(ev.pointerId); punteros.set(ev.pointerId, [ev.clientX, ev.clientY]);
    if (punteros.size === 2) { const [a, b] = [...punteros.values()], d = Math.hypot(a[0] - b[0], a[1] - b[1]), r = caja.getBoundingClientRect(); if (dist0) zoom(d / dist0, (a[0] + b[0]) / 2 - r.left, (a[1] + b[1]) / 2 - r.top); dist0 = d; movio = true; return; }
    const dx = ev.clientX - x0, dy = ev.clientY - y0;
    if (!movio && Math.hypot(dx, dy) < 4) return;
    if (!movio) caja.setPointerCapture(ev.pointerId);
    movio = true; caja.classList.add("g-arrastra");
    const s = 2 * tam / Math.min(caja.clientWidth, caja.clientHeight) / vista.k; vista.x -= dx * s; vista.y -= dy * s; aplica();
  });
  const suelta = ev => { punteros.delete(ev.pointerId); caja.classList.remove("g-arrastra"); if (punteros.size < 2) dist0 = 0; setTimeout(() => movio = false, 0); };
  caja.addEventListener("pointerup", suelta); caja.addEventListener("pointercancel", suelta);
  const ro = new ResizeObserver(aplica); ro.observe(caja);
  if (!reducido()) caja.classList.add("g-mueve");
  pinta(true);
  return {pinta, destruir: () => ro.disconnect()};
}

/* ═══ Generador de láminas ═══ */
const TAMANOS = {
  carta: {nombre: "Carta vertical", w: 612, h: 792, dpi: 300, papel: true},
  "carta-h": {nombre: "Carta horizontal", w: 792, h: 612, dpi: 300, papel: true},
  tabloide: {nombre: "Tabloide", w: 792, h: 1224, dpi: 300, papel: true},
  redes: {nombre: "Redes (1080 × 1350)", w: 1080, h: 1350, px: true},
  pantalla: {nombre: "Pantalla (1920 × 1080)", w: 1920, h: 1080, px: true},
};
const TIPOS = {rueda: "Rueda", mosaico: "Mosaico", cifras: "Cifras", ficha: "Ficha de una especie"};
const FORMALIDAD = ["Técnica", "Divulgación", "Gabinete"];
const INFO = ["Poca", "Media", "Mucha"];
const IMAGENES = {ninguna: "Ninguna", fotos: "Fotos", stickers: "Stickers"};
const MAX_MOSAICO = [24, 48, 80], MAX_RUEDA_IMG = 160;

/* tintas de la lámina según la formalidad (la lámina no hereda el modo oscuro: es papel) */
const tinta = f => ({
  papel: f === 0 ? "#fbfcfc" : "#f7f2e9", tinta: "#12283a", tinta2: "#4a5d69",
  deco: f === 0 ? "#8b9aa4" : "#8a6a45", acento: "#c03e67", linea: f === 0 ? "#d2dcdb" : "#d9ccb8",
});

function laminaSVG(datos, o, res = "chica") {
  const T = TAMANOS[o.tamano], c = tinta(o.formalidad), u = T.w / 612; // u: escala de texto respecto a carta
  const W = T.w, H = T.h, m = Math.round(36 * u), fs = n => F(n * u);
  const fotoU = e => foto(e, "chica"), stU = e => sticker(e); // 300 px bastan para lo que ocupa una foto en rueda, mosaico o cifras a 300 ppp; solo la ficha pide la grande
  const lista = datos.lista;
  const titulo = o.titulo || ({rueda: "Árbol de la vida", mosaico: "Quiénes viven aquí", cifras: "En cifras", ficha: o.especie ? nombre(o.especie) : "Ficha"}[o.tipo] + (o.tipo !== "ficha" ? ": " + datos.nombreGrupo : ""));
  const sub = o.subtitulo || (o.tipo === "ficha" ? (o.especie && o.especie.com !== o.especie.sci ? o.especie.sci : "") : `${lista.length} especies del campus ITESO`);
  const deco = o.formalidad;
  let defs = "", cuerpo = "";
  // encabezado
  const yTit = m + 30 * u;
  const tamTit = Math.min((o.formalidad === 2 ? 30 : 26) * u, (W - 2 * m) / (titulo.length * .56)); // el título cabe en una línea
  let enc = `<text x="${m}" y="${F(yTit)}" class="l-tit" style="font-size:${F(tamTit)}px">${esc(titulo)}</text>`;
  enc += sub ? `<text x="${m}" y="${F(yTit + 22 * u)}" class="l-sub" style="font-size:${fs(12.5)}px${o.tipo === "ficha" ? ";font-style:italic" : ""}">${esc(sub)}</text>` : "";
  enc += `<line x1="${m}" x2="${W - m}" y1="${F(yTit + 34 * u)}" y2="${F(yTit + 34 * u)}" stroke="${c.deco}" stroke-width="${F(u)}"/>`;
  if (deco === 2) enc += `<line x1="${m}" x2="${W - m}" y1="${F(yTit + 38 * u)}" y2="${F(yTit + 38 * u)}" stroke="${c.deco}" stroke-width="${F(1.6 * u)}" stroke-dasharray="${F(1 * u)} ${F(4 * u)}" stroke-linecap="round"/>`;
  // pie: fuentes y créditos
  const autores = new Set();
  const usaFoto = e => { const p = parte(e); if (p && e.fotos[p].a) autores.add(e.fotos[p].a); };
  const caja = {x: m, y: yTit + 50 * u, w: W - 2 * m, h: H - (yTit + 50 * u) - m - 42 * u};
  if (o.tipo === "rueda") cuerpo = ruedaLamina(); else if (o.tipo === "mosaico") cuerpo = mosaicoLamina(); else if (o.tipo === "cifras") cuerpo = cifrasLamina(); else cuerpo = fichaLamina();
  const fecha = new Date().toLocaleDateString("es-MX", {day: "numeric", month: "long", year: "numeric"});
  const fuentes = ["Clasificación: iNaturalist", o.imagen !== "ninguna" && autores.size ? (o.info === 2 ? "Fotos: " + [...autores].slice(0, 14).join(", ") + (autores.size > 14 ? " y más" : "") : "Fotos: Campus Lab ITESO y colaboradores") : ""].filter(Boolean).join(" · ");
  let pie = `<line x1="${m}" x2="${W - m}" y1="${F(H - m - 30 * u)}" y2="${F(H - m - 30 * u)}" stroke="${c.linea}" stroke-width="${F(u)}"/>`;
  pie += `<text x="${m}" y="${F(H - m - 14 * u)}" class="l-pie" style="font-size:${fs(9.5)}px"><tspan font-weight="700">Campus Lab ITESO</tspan> · campuslab.iteso.mx · ${esc(fecha)}</text>`;
  pie += `<text x="${m}" y="${F(H - m)}" class="l-pie" style="font-size:${fs(8.5)}px">${esc(corta(fuentes, W - 2 * m, 4.4 * u))}</text>`;
  let marco = "";
  if (deco === 2) {
    const a = 14 * u, b = 19 * u;
    marco = `<rect x="${F(a)}" y="${F(a)}" width="${F(W - 2 * a)}" height="${F(H - 2 * a)}" fill="none" stroke="${c.deco}" stroke-width="${F(1.4 * u)}"/><rect x="${F(b)}" y="${F(b)}" width="${F(W - 2 * b)}" height="${F(H - 2 * b)}" fill="none" stroke="${c.deco}" stroke-width="${F(.8 * u)}"/>` +
      [[a, a, 1, 1], [W - a, a, -1, 1], [a, H - a, 1, -1], [W - a, H - a, -1, -1]].map(([x, y, sx, sy]) => `<path d="M${F(x)},${F(y + sy * 22 * u)}h${F(sx * 8 * u)}v${F(-sy * 8 * u)}h${F(sx * 8 * u)}v${F(-sy * 8 * u)}h${F(sx * 6 * u)}" fill="none" stroke="${c.deco}" stroke-width="${F(1.4 * u)}"/>`).join("");
  }
  const css = `<style>.l-tit{font-family:Figtree,sans-serif;font-weight:${o.formalidad === 2 ? 800 : 700};fill:${c.tinta};letter-spacing:-.02em}.l-sub,.l-pie,.l-t{font-family:Figtree,sans-serif;fill:${c.tinta2}}.l-pie{fill:${c.tinta2}}.l-n{font-family:Figtree,sans-serif;font-weight:700;fill:${c.tinta}}
    .g-an{fill:none;stroke:${c.deco};stroke-width:1.6;opacity:.85}.g-p{stroke-dasharray:1 5;stroke-linecap:round;stroke-width:2}.g-gajo{stroke:${c.deco};stroke-width:1;opacity:.45;stroke-dasharray:2 4}.g-marco{fill:none;stroke:${c.deco};stroke-width:1.5}
    .g-rango{font:600 11.5px Figtree,sans-serif;fill:${c.deco};letter-spacing:.04em}.g-rama{fill:none;stroke:${c.tinta2};stroke-width:1.3;opacity:.5}
    .g-nodo circle{fill:${c.deco};stroke:${c.papel};stroke-width:2}.g-cerrado circle{fill:${c.papel};stroke:${c.acento};stroke-dasharray:3 2}
    .g-nodo text,.g-hoja text{font:12.5px Figtree,sans-serif;fill:${c.tinta};paint-order:stroke;stroke:${c.papel};stroke-width:4px;stroke-linejoin:round}.g-gen{font-style:italic}
    .g-c{font-weight:600}.g-s{fill:${c.tinta2};font-style:italic;font-size:11.5px}.g-aro{fill:${c.papel};stroke:${c.deco};stroke-width:1}.g-sin{fill:${c.acento};font-weight:700;stroke:none}
    .g-nu-aro{fill:${c.papel};stroke:${c.deco};stroke-width:1.6}.g-nu-p{fill:none;stroke:${c.deco};stroke-width:2;stroke-dasharray:1 4.5;stroke-linecap:round}.g-nu-rayo{stroke:${c.deco};stroke-width:1.2}.g-nu-rombo{fill:${c.deco}}
    .g-nu-t{font:700 13px Figtree,sans-serif;fill:${o.formalidad ? c.deco : c.tinta};letter-spacing:.06em;text-anchor:middle;dominant-baseline:central}</style>`;
  return {svg: `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}"><title>${esc(titulo)}</title>${css}<defs>${defs}</defs><rect width="${W}" height="${H}" fill="${c.papel}"/>${marco}${enc}${cuerpo}${pie}</svg>`, titulo, T};

  function ruedaLamina() {
    let cerr = new Set();
    const raiz = arbol(lista);
    if (o.info === 0 || lista.length > MAX_RUEDA_IMG) cerr = familias(raiz);
    const lay = acomoda(raiz, cerr, o.imagen === "ninguna" ? 26 : 50);
    const img = lay.L > MAX_RUEDA_IMG ? "ninguna" : o.imagen;
    if (img !== "ninguna") lista.forEach(usaFoto);
    const {svg, marco} = svgRueda(lay, {imagen: img, nombres: o.info === 0 ? 1 : o.info, deco: deco ? 2 : 0, cerrados: cerr, fotoUrl: fotoU, stickerUrl: stU, idClip: "l"});
    const s = Math.min(caja.w, caja.h) / (2 * (marco + 6));
    let extra = "";
    if (o.imagen === "stickers" && deco) extra = adornos(lista, caja, s);
    return `<g transform="translate(${F(caja.x + caja.w / 2)},${F(caja.y + caja.h / 2)}) scale(${s.toFixed(4)})">${svg}</g>${extra}`;
  }
  function adornos(L, cj) { // calcomanías en las esquinas, en gabinete
    const m2 = new Map(); for (const e of L) { const k = (e.lin || [])[2] || e.grupo; if (e.st && !m2.has(k)) m2.set(k, e); }
    const t = 86 * u, pos = [[cj.x, cj.y], [cj.x + cj.w - t, cj.y], [cj.x, cj.y + cj.h - t], [cj.x + cj.w - t, cj.y + cj.h - t]];
    return [...m2.values()].slice(0, 4).map((e, i) => `<image href="${esc(stU(e))}" x="${F(pos[i][0])}" y="${F(pos[i][1])}" width="${F(t)}" height="${F(t)}" preserveAspectRatio="xMidYMid meet" transform="rotate(${((i * 37) % 17) - 8} ${F(pos[i][0] + t / 2)} ${F(pos[i][1] + t / 2)})"/>`).join("");
  }
  function mosaicoLamina() {
    const L = lista.filter(e => o.imagen === "ninguna" || (o.imagen === "stickers" ? e.st || parte(e) : parte(e))).sort((a, b) => (b.n || 0) - (a.n || 0) || nombre(a).localeCompare(nombre(b), "es")).slice(0, MAX_MOSAICO[o.info]);
    if (!L.length) return `<text x="${F(caja.x)}" y="${F(caja.y + 20 * u)}" class="l-t" style="font-size:${fs(14)}px">No hay especies con imagen en este grupo.</text>`;
    const pie = o.info === 0 ? 0 : (o.info === 1 ? 18 : 32) * u, n = L.length;
    let best = null; // columnas que mejor llenan la caja con celdas cuadradas
    for (let cols = 2; cols <= 12; cols++) { const filas = Math.ceil(n / cols), lado = Math.min((caja.w - (cols - 1) * 8 * u) / cols, (caja.h - (filas - 1) * 8 * u) / filas - pie); if (lado > 0 && (!best || lado > best.lado)) best = {cols, filas, lado}; }
    const {cols, lado} = best, gap = 8 * u, wTot = cols * lado + (cols - 1) * gap, x0 = caja.x + (caja.w - wTot) / 2;
    return L.map((e, i) => {
      const x = x0 + (i % cols) * (lado + gap), y = caja.y + Math.floor(i / cols) * (lado + pie + gap), id = "lm" + i;
      let img;
      const st = o.imagen === "stickers" && e.st;
      if (o.imagen === "ninguna") img = `<rect x="${F(x)}" y="${F(y)}" width="${F(lado)}" height="${F(lado)}" rx="${F(6 * u)}" fill="none" stroke="${c.linea}"/><text x="${F(x + lado / 2)}" y="${F(y + lado / 2)}" text-anchor="middle" dominant-baseline="central" class="l-t" style="font-size:${fs(lado / u > 90 ? 13 : 10)}px;font-style:italic">${esc(corta(e.sci, lado - 10 * u, 5.6 * u))}</text>`;
      else if (st) img = `<image href="${esc(stU(e))}" x="${F(x)}" y="${F(y)}" width="${F(lado)}" height="${F(lado)}" preserveAspectRatio="xMidYMid meet"/>`;
      else { usaFoto(e); defs += `<clipPath id="${id}"><rect x="${F(x)}" y="${F(y)}" width="${F(lado)}" height="${F(lado)}" rx="${F((deco === 2 ? lado / 2 : 6 * u))}" ${deco === 2 ? `ry="${F(6 * u)}"` : ""}/></clipPath>`; img = `<image href="${esc(fotoU(e))}" x="${F(x)}" y="${F(y)}" width="${F(lado)}" height="${F(lado)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#${id})"/>` + (deco ? `<rect x="${F(x)}" y="${F(y)}" width="${F(lado)}" height="${F(lado)}" rx="${F(deco === 2 ? lado / 2 : 6 * u)}" ry="${F(6 * u)}" fill="none" stroke="${c.deco}" stroke-width="${F(u)}"/>` : ""); }
      if (st) usaFoto(e);
      const t1 = o.info && o.imagen !== "ninguna" ? `<text x="${F(x + lado / 2)}" y="${F(y + lado + 13 * u)}" text-anchor="middle" class="l-n" style="font-size:${fs(9.5)}px">${esc(corta(nombre(e), lado, 5 * u))}</text>` : "";
      const t2 = o.info === 2 ? `<text x="${F(x + lado / 2)}" y="${F(y + lado + 25 * u)}" text-anchor="middle" class="l-t" style="font-size:${fs(8.5)}px;font-style:italic">${esc(corta(e.sci, lado, 4.6 * u))}</text>` : "";
      return img + t1 + t2;
    }).join("");
  }
  function cifrasLamina() {
    const conFoto = lista.filter(parte).length, ej = lista.reduce((s, e) => s + (e.n || 0), 0);
    const fams = new Map(); lista.forEach(e => { const f = e.fam || (e.lin || [])[4] || "Sin familia"; fams.set(f, (fams.get(f) || 0) + 1); });
    const clases = new Map(); lista.forEach(e => { const k = (e.lin || [])[2] || "Sin clase"; clases.set(k, (clases.get(k) || 0) + 1); });
    const tiles = [["especies", lista.length], ["con foto", conFoto], ["familias", fams.size]].concat(ej ? [["ejemplares en el inventario", ej]] : []);
    const tw = (caja.w - (tiles.length - 1) * 12 * u) / tiles.length, th = 74 * u;
    let s = tiles.map(([t, v], i) => { const x = caja.x + i * (tw + 12 * u); return `<rect x="${F(x)}" y="${F(caja.y)}" width="${F(tw)}" height="${F(th)}" rx="${F(8 * u)}" fill="none" stroke="${c.deco}" stroke-width="${F(u)}"/><text x="${F(x + 12 * u)}" y="${F(caja.y + 40 * u)}" class="l-n" style="font-size:${fs(30)}px">${v.toLocaleString("es-MX")}</text><text x="${F(x + 12 * u)}" y="${F(caja.y + 60 * u)}" class="l-t" style="font-size:${fs(10)}px">${esc(t)}</text>`; }).join("");
    let y = caja.y + th + 28 * u;
    const barras = (titulo, mapa, cuantas) => {
      const filas = [...mapa.entries()].sort((a, b) => b[1] - a[1]).slice(0, cuantas), max = Math.max(1, ...filas.map(f => f[1])), alto = 18 * u, eti = 150 * u, wb = caja.w - eti - 40 * u;
      let out = `<text x="${F(caja.x)}" y="${F(y)}" class="l-n" style="font-size:${fs(13)}px">${esc(titulo)}</text>`; y += 12 * u;
      filas.forEach(([k, v]) => { out += `<text x="${F(caja.x)}" y="${F(y + alto * .7)}" class="l-t" style="font-size:${fs(10)}px">${esc(corta(k, eti - 6 * u, 5 * u))}</text><rect x="${F(caja.x + eti)}" y="${F(y + 3 * u)}" width="${F(Math.max(2 * u, wb * v / max))}" height="${F(alto - 7 * u)}" rx="${F(2 * u)}" fill="${o.formalidad ? c.deco : c.tinta2}"/><text x="${F(caja.x + eti + wb * v / max + 6 * u)}" y="${F(y + alto * .7)}" class="l-n" style="font-size:${fs(10)}px">${v}</text>`; y += alto; });
      y += 18 * u; return out;
    };
    const cab = Math.floor((caja.y + caja.h - y - 60 * u) / (18 * u));
    s += barras("Familias con más especies", fams, Math.min([6, 10, 16][o.info], Math.max(3, o.info === 2 ? Math.floor(cab * .6) : cab)));
    if (o.info >= 1 && clases.size > 1 && y < caja.y + caja.h - 90 * u) s += barras("Por clase", clases, Math.min(8, Math.floor((caja.y + caja.h - y - 20 * u) / (18 * u)) - 1));
    if (o.imagen !== "ninguna" && y < caja.y + caja.h - 70 * u) { // una tira de imágenes de las especies con más ejemplares o foto
      const tira = lista.filter(e => (o.imagen === "stickers" && e.st) || parte(e)).slice(0, 8), t = Math.min(64 * u, (caja.w - 7 * 8 * u) / 8);
      s += tira.map((e, i) => { const x = caja.x + i * (t + 8 * u), yy = caja.y + caja.h - t; if (o.imagen === "stickers" && e.st) return `<image href="${esc(stU(e))}" x="${F(x)}" y="${F(yy)}" width="${F(t)}" height="${F(t)}" preserveAspectRatio="xMidYMid meet"/>`; usaFoto(e); defs += `<clipPath id="lc${i}"><circle cx="${F(x + t / 2)}" cy="${F(yy + t / 2)}" r="${F(t / 2)}"/></clipPath>`; return `<image href="${esc(fotoU(e))}" x="${F(x)}" y="${F(yy)}" width="${F(t)}" height="${F(t)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#lc${i})"/>`; }).join("");
    }
    return s;
  }
  function fichaLamina() {
    const e = o.especie;
    if (!e) return `<text x="${F(caja.x)}" y="${F(caja.y + 20 * u)}" class="l-t" style="font-size:${fs(14)}px">Elige una especie.</text>`;
    const ancho = caja.w > caja.h ? caja.w * .48 : caja.w, alto = caja.w > caja.h ? caja.h : caja.h * .55;
    const lado = Math.min(ancho, alto);
    let s = "";
    const st = o.imagen === "stickers" && e.st, fu = parte(e) && o.imagen !== "ninguna";
    const xi = caja.w > caja.h ? caja.x : caja.x + (caja.w - lado) / 2; // vertical: la imagen al centro
    if (st) s += `<image href="${esc(stU(e))}" x="${F(xi)}" y="${F(caja.y)}" width="${F(lado)}" height="${F(lado)}" preserveAspectRatio="xMidYMid meet"/>`;
    else if (fu) { usaFoto(e); defs += `<clipPath id="lf"><rect x="${F(xi)}" y="${F(caja.y)}" width="${F(lado)}" height="${F(lado)}" rx="${F(deco === 2 ? lado / 2 : 8 * u)}" ry="${F(deco === 2 ? lado / 2 : 8 * u)}"/></clipPath>`; s += `<image href="${esc(foto(e, "grande"))}" x="${F(xi)}" y="${F(caja.y)}" width="${F(lado)}" height="${F(lado)}" preserveAspectRatio="xMidYMid slice" clip-path="url(#lf)"/>`; }
    if (st || fu) usaFoto(e);
    const horizontal = caja.w > caja.h;
    let x = horizontal ? caja.x + lado + 28 * u : caja.x, y = horizontal ? caja.y + 10 * u : caja.y + ((st || fu) ? lado + 30 * u : 0);
    const ancho2 = horizontal ? caja.w - lado - 28 * u : caja.w;
    const linea = (k, v, it) => { if (!v) return ""; const r = `<text x="${F(x)}" y="${F(y)}" class="l-t" style="font-size:${fs(11)}px">${esc(k)}</text><text x="${F(x + 92 * u)}" y="${F(y)}" class="l-n" style="font-size:${fs(13)}px${it ? ";font-style:italic" : ""}">${esc(corta(String(v), ancho2 - 94 * u, 6.6 * u))}</text>`; y += 21 * u; return r; };
    s += linea("Familia", e.fam || (e.lin || [])[4]) + linea("Colección", e.grupo);
    if (e.n) s += linea("En el campus", e.n + (e.n === 1 ? " ejemplar" : " ejemplares"));
    if (o.info >= 1 && e.ori) s += linea("Origen", e.ori);
    if (o.info >= 1 && e.jar && Object.keys(e.jar).length) s += linea("Dónde", Object.entries(e.jar).sort((a, b) => b[1] - a[1]).slice(0, 3).map(([j, n]) => j + " (" + n + ")").join(", "));
    if (o.info >= 1) { y += 8 * u; s += `<text x="${F(x)}" y="${F(y)}" class="l-n" style="font-size:${fs(12)}px">Linaje</text>`; y += 16 * u; (e.lin || []).forEach((n, i) => { if (n) s += linea(RANGOS[i][0].toUpperCase() + RANGOS[i].slice(1), n, i === 5); }); }
    if (o.info === 2 && e.ras) {
      y += 8 * u;
      for (const [k, v] of Object.entries(e.ras).slice(0, 6)) {
        if (y > caja.y + caja.h - 30 * u) break;
        s += `<text x="${F(x)}" y="${F(y)}" class="l-n" style="font-size:${fs(10.5)}px">${esc(k[0].toUpperCase() + k.slice(1))}</text>`; y += 13 * u;
        const palabras = String(v).split(/\s+/), porLinea = Math.floor(ancho2 / (4.9 * u)); let l = "", n = 0;
        for (const p of palabras) { if ((l + " " + p).length > porLinea) { s += `<text x="${F(x)}" y="${F(y)}" class="l-t" style="font-size:${fs(9.5)}px">${esc(l.trim())}</text>`; y += 12 * u; l = ""; if (++n >= 3) break; } l += " " + p; }
        if (n < 3 && l.trim()) { s += `<text x="${F(x)}" y="${F(y)}" class="l-t" style="font-size:${fs(9.5)}px">${esc(l.trim())}</text>`; y += 12 * u; }
        y += 6 * u;
      }
    }
    return s;
  }
}

/* ── salida (de las láminas de Mapo): SVG con fuentes e imágenes dentro, lienzo, PNG y PDF ── */
const base64 = buffer => { let s = ""; const b = new Uint8Array(buffer); for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000)); return btoa(s); };
const cache = new Map();
const aDato = (url, tipo) => { if (!cache.has(url)) cache.set(url, fetch(url, {credentials: "same-origin"}).then(r => { if (!r.ok) throw new Error(url); return r.blob(); }).then(async b => `data:${tipo || b.type || "image/jpeg"};base64,${base64(await b.arrayBuffer())}`).catch(() => "")); return cache.get(url); };
async function fuentes() {
  const reglas = [];
  for (const p of [400, 600, 700, 800]) { const d = await aDato(BASE + "figtree-latin-" + p, "font/woff2"); if (d) reglas.push(`@font-face{font-family:Figtree;font-weight:${p};src:url(${d}) format("woff2")}`); }
  return `<style>${reglas.join("")}</style>`;
}
async function incrustar(svg, avance) {
  const urls = [...new Set([...svg.matchAll(/href="([^"#][^"]*)"/g)].map(m => m[1].replace(/&amp;/g, "&")))];
  let hechas = 0;
  const cola = urls.slice(), datos = new Map();
  await Promise.all(Array.from({length: 6}, async () => { while (cola.length) { const u = cola.shift(); datos.set(u, await aDato(u)); avance(++hechas, urls.length); } }));
  return svg.replace(/href="([^"#][^"]*)"/g, (m, u) => `href="${datos.get(u.replace(/&amp;/g, "&")) || ""}"`).replace("</title>", "</title>" + await fuentes());
}
async function lienzoDe(svgTexto, T) {
  const url = URL.createObjectURL(new Blob([svgTexto], {type: "image/svg+xml"}));
  try {
    const img = new Image(); img.decoding = "async"; img.src = url; await img.decode();
    let f = T.px ? 1 : T.dpi / 72; const max = 16e6; if (T.w * f * T.h * f > max) f = Math.sqrt(max / (T.w * T.h));
    const w = Math.round(T.w * f), h = Math.round(T.h * f);
    const lz = Object.assign(document.createElement("canvas"), {width: w, height: h}), ctx = lz.getContext("2d", {willReadFrequently: true});
    const alto = Math.max(1, Math.round(h * .12)); let previa = null; // repintar hasta que el título deja de cambiar (tipografías)
    for (let i = 0; i < 25; i++) { ctx.clearRect(0, 0, w, h); ctx.drawImage(img, 0, 0, w, h); const d = ctx.getImageData(0, 0, w, alto).data; let firma = 0; for (let j = 0; j < d.length; j += 64) firma = (firma * 31 + d[j]) | 0; if (i >= 2 && firma === previa) break; previa = firma; await new Promise(r => setTimeout(r, 150)); }
    return lz;
  } finally { URL.revokeObjectURL(url); }
}
const aBlob = (lz, tipo, q) => new Promise((ok, mal) => lz.toBlob(b => b ? ok(b) : mal(new Error("El navegador no pudo armar la imagen.")), tipo, q));
async function pdfDe(lz, T, titulo) {
  const jpeg = new Uint8Array(await (await aBlob(lz, "image/jpeg", .92)).arrayBuffer());
  const w = F(T.px ? T.w * .75 : T.w), h = F(T.px ? T.h * .75 : T.h);
  const cadena = t => "(" + String(t || "").replace(/[\\()]/g, m => "\\" + m).replace(/[^\x20-\x7e]/g, ch => { const c = ch.charCodeAt(0); return c < 256 ? "\\" + c.toString(8).padStart(3, "0") : "?"; }) + ")";
  const contenido = `q ${w} 0 0 ${h} 0 0 cm /Im0 Do Q`, partes = [], off = []; let largo = 0;
  const poner = p => { const b = typeof p === "string" ? new TextEncoder().encode(p) : p; partes.push(b); largo += b.length; };
  const obj = (i, f) => { off[i] = largo; poner(`${i} 0 obj\n`); f(); poner("\nendobj\n"); };
  poner("%PDF-1.4\n%\xe2\xe3\xcf\xd3\n");
  obj(1, () => poner("<< /Type /Catalog /Pages 2 0 R >>"));
  obj(2, () => poner("<< /Type /Pages /Kids [3 0 R] /Count 1 >>"));
  obj(3, () => poner(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 ${w} ${h}] /Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>`));
  obj(4, () => { poner(`<< /Type /XObject /Subtype /Image /Width ${lz.width} /Height ${lz.height} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length ${jpeg.length} >>\nstream\n`); poner(jpeg); poner("\nendstream"); });
  obj(5, () => poner(`<< /Length ${contenido.length} >>\nstream\n${contenido}\nendstream`));
  obj(6, () => poner(`<< /Title ${cadena(titulo)} /Creator (Campus Lab ITESO) /Producer (Campus Lab ITESO) >>`));
  const xref = largo;
  poner(`xref\n0 7\n0000000000 65535 f \n${off.slice(1).map(o => String(o).padStart(10, "0") + " 00000 n \n").join("")}`);
  poner(`trailer\n<< /Size 7 /Root 1 0 R /Info 6 0 R >>\nstartxref\n${xref}\n%%EOF\n`);
  return new Blob(partes, {type: "application/pdf"});
}
const bajar = (blob, nombreArchivo) => { const a = Object.assign(document.createElement("a"), {href: URL.createObjectURL(blob), download: nombreArchivo}); document.body.append(a); a.click(); setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0); };
const slug = s => String(s || "lamina").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60) || "lamina";

/* el diálogo del generador. op: {especies: todas, grupo, lista: las de la vista, nombreGrupo} */
export function lamina(op) {
  estilos();
  let dlg = document.getElementById("cl-gab-lamina");
  if (dlg) dlg.remove();
  dlg = document.createElement("dialog");
  dlg.id = "cl-gab-lamina"; dlg.className = "g-dlg"; dlg.setAttribute("aria-label", "Hacer una lámina");
  const base = op.lista;
  // grupos para elegir (clase, orden, familia) a partir del linaje
  const grupos = new Map(); base.forEach(e => (e.lin || []).forEach((n, i) => { if (n && i >= 2 && i <= 4) { const k = i + "|" + n; grupos.set(k, (grupos.get(k) || 0) + 1); } }));
  const opGrupos = [...grupos.entries()].filter(([, v]) => v >= 3 && v < base.length).sort((a, b) => a[0].localeCompare(b[0], "es"));
  const conSt = base.some(e => e.st);
  let o = {tipo: "rueda", formalidad: 1, info: 1, imagen: conSt ? "stickers" : "fotos", tamano: "carta", sub: "", titulo: "", subtitulo: "", especie: null};
  try { Object.assign(o, JSON.parse(localStorage.getItem("cl-lamina") || "{}"), {especie: null, titulo: "", subtitulo: "", sub: ""}); } catch (x) { /* sin almacenamiento */ }
  const radios = (nombre, opciones, val) => `<div class="g-seg" role="radiogroup" aria-label="${esc(nombre)}">${opciones.map(([v, t]) => `<label><input type="radio" name="g-${esc(nombre)}" value="${esc(v)}" ${String(v) === String(val) ? "checked" : ""}><span>${esc(t)}</span></label>`).join("")}</div>`;
  dlg.innerHTML = `<form method="dialog" class="g-dlg-in">
    <header><h2>Hacer una lámina</h2><button type="button" class="g-x" data-cerrar aria-label="Cerrar">×</button></header>
    <div class="g-dlg-cuerpo">
      <div class="g-ops">
        <fieldset><legend>Qué lámina</legend>${radios("tipo", Object.entries(TIPOS), o.tipo)}</fieldset>
        <fieldset class="g-solo-ficha"><legend>Especie</legend><input type="search" class="cl-field" list="g-especies" placeholder="Escribe un nombre" aria-label="Especie de la ficha"><datalist id="g-especies">${base.map(e => `<option value="${esc(nombre(e))}${e.com && e.com !== e.sci ? " · " + esc(e.sci) : ""}">`).join("")}</datalist></fieldset>
        <fieldset class="g-no-ficha"><legend>De qué especies</legend><select class="cl-field" aria-label="Grupo"><option value="">Toda la colección (${base.length})</option>${opGrupos.map(([k, v]) => { const [i, n] = k.split("|"); return `<option value="${esc(k)}">${esc(RANGOS[i][0].toUpperCase() + RANGOS[i].slice(1))}: ${esc(n)} (${v})</option>`; }).join("")}</select></fieldset>
        <fieldset><legend>Formalidad</legend>${radios("formalidad", FORMALIDAD.map((t, i) => [i, t]), o.formalidad)}</fieldset>
        <fieldset><legend>Cuánta información</legend>${radios("info", INFO.map((t, i) => [i, t]), o.info)}</fieldset>
        <fieldset><legend>Imágenes</legend>${radios("imagen", Object.entries(IMAGENES).filter(([k]) => k !== "stickers" || conSt), o.imagen)}</fieldset>
        <fieldset><legend>Tamaño</legend><select class="cl-field" name="tamano" aria-label="Tamaño">${Object.entries(TAMANOS).map(([k, t]) => `<option value="${k}" ${k === o.tamano ? "selected" : ""}>${esc(t.nombre)}</option>`).join("")}</select></fieldset>
        <fieldset><legend>Textos</legend><input class="cl-field" name="titulo" maxlength="90" placeholder="Título (opcional)" aria-label="Título"><input class="cl-field" name="subtitulo" maxlength="140" placeholder="Bajada (opcional)" aria-label="Bajada"></fieldset>
      </div>
      <div class="g-vista"><div class="g-hoja-l" aria-live="polite"></div><p class="g-aviso"></p></div>
    </div>
    <footer><span class="g-estado" role="status"></span><button type="button" class="cl-btn" data-bajar="png">PNG</button><button type="button" class="cl-btn" data-bajar="svg">SVG</button><button type="button" class="cl-btn cl-btn-p" data-bajar="pdf">PDF</button></footer></form>`;
  document.body.appendChild(dlg);
  const q = s => dlg.querySelector(s), hoja = q(".g-hoja-l"), estado = q(".g-estado"), aviso = q(".g-aviso");
  const lista = () => { const g = q(".g-no-ficha select").value; if (!g) return base; const [i, n] = g.split("|"); return base.filter(e => (e.lin || [])[+i] === n); };
  const nombreGrupo = () => { const g = q(".g-no-ficha select").value; return g ? g.split("|")[1] : op.nombreGrupo; };
  const buscaEspecie = v => { v = v.split(" · ")[0].trim().toLowerCase(); return base.find(e => nombre(e).toLowerCase() === v || e.sci.toLowerCase() === v) || null; };
  let t = 0, actual = null;
  const pinta = () => {
    clearTimeout(t);
    t = setTimeout(() => {
      dlg.classList.toggle("g-es-ficha", o.tipo === "ficha");
      const L = lista();
      aviso.textContent = o.tipo === "rueda" && L.length > MAX_RUEDA_IMG ? `Son ${L.length} especies: la rueda se dibuja por familias y sin imágenes para que se pueda leer. Elige un grupo para ver cada especie.` : o.tipo === "mosaico" && L.length > MAX_MOSAICO[o.info] ? `Entran ${MAX_MOSAICO[o.info]} de ${L.length} especies (las de más ejemplares). Con menos información caben menos; elige un grupo para otras.` : "";
      actual = laminaSVG({lista: L, nombreGrupo: nombreGrupo()}, o, "chica");
      hoja.innerHTML = actual.svg;
      hoja.style.aspectRatio = actual.T.w + " / " + actual.T.h; hoja.style.setProperty("--ar", (actual.T.w / actual.T.h).toFixed(4));
      try { localStorage.setItem("cl-lamina", JSON.stringify({tipo: o.tipo, formalidad: o.formalidad, info: o.info, imagen: o.imagen, tamano: o.tamano})); } catch (x) { /* nada */ }
    }, 120);
  };
  dlg.addEventListener("change", ev => {
    const el = ev.target;
    if (el.type === "radio") o[el.name.slice(2)] = /^\d$/.test(el.value) ? +el.value : el.value;
    else if (el.name === "tamano") o.tamano = el.value;
    else if (el.matches(".g-solo-ficha input")) o.especie = buscaEspecie(el.value);
    pinta();
  });
  dlg.addEventListener("input", ev => { const el = ev.target; if (el.name === "titulo" || el.name === "subtitulo") { o[el.name] = el.value; pinta(); } else if (el.matches(".g-solo-ficha input")) { const e = buscaEspecie(el.value); if (e) { o.especie = e; pinta(); } } });
  q("[data-cerrar]").onclick = () => dlg.close();
  dlg.addEventListener("click", ev => { if (ev.target === dlg) dlg.close(); });
  dlg.addEventListener("close", () => dlg.remove());
  dlg.querySelectorAll("[data-bajar]").forEach(b => b.onclick = async () => {
    const tipo = b.dataset.bajar;
    if (o.tipo === "ficha" && !o.especie) { estado.textContent = "Elige una especie para la ficha."; return; }
    dlg.querySelectorAll("[data-bajar]").forEach(x => x.disabled = true);
    try {
      estado.textContent = "Preparando imágenes…";
      const L = laminaSVG({lista: lista(), nombreGrupo: nombreGrupo()}, o, "grande");
      const svg = await incrustar(L.svg, (n, de) => estado.textContent = `Preparando imágenes: ${n} de ${de}`);
      const nombreA = slug(L.titulo) + "-" + o.tamano;
      if (tipo === "svg") bajar(new Blob([`<?xml version="1.0" encoding="UTF-8"?>\n` + svg], {type: "image/svg+xml"}), nombreA + ".svg");
      else {
        estado.textContent = "Dibujando la lámina…";
        const lz = await lienzoDe(svg, L.T);
        if (tipo === "png") bajar(await aBlob(lz, "image/png"), nombreA + ".png");
        else bajar(await pdfDe(lz, L.T, L.titulo), nombreA + ".pdf");
      }
      estado.textContent = "Lista. Si la compartes, conserva los créditos del pie.";
    } catch (err) {
      estado.textContent = "No se pudo armar: " + err.message;
    } finally { dlg.querySelectorAll("[data-bajar]").forEach(x => x.disabled = false); }
  });
  // la vista previa usa Figtree si llega; si no, la tipografía del sitio
  Promise.all([400, 700, 800].map(p => new FontFace("Figtree", `url(${BASE}figtree-latin-${p})`, {weight: String(p)}).load().then(f => document.fonts.add(f)).catch(() => 0))).then(pinta);
  dlg.showModal();
  pinta();
  return dlg;
}

/* ═══ Constructor de datos: CSV o JSON por especie (o por relación entre especies), armado en el navegador ═══
   Solo datos por especie: nada por ejemplar (placas ni coordenadas, son datos privados del inventario).
   Las fotos van como liga y crédito, nunca la foto. LICENCIA: propuesta, por confirmar con Maya antes de publicar. */
const LICENCIA = {nombre: "CC BY 4.0", url: "https://creativecommons.org/licenses/by/4.0/deed.es"};
const REL = {eats: "se alimenta de", pollinates: "poliniza a", visitsFlowersOf: "visita las flores de", dispersesSeedsOf: "dispersa las semillas de",
  parasiteOf: "parasita a", pathogenOf: "enferma a", vectorOf: "transmite", hasHost: "vive sobre", epiphyteOf: "crece sobre",
  mycorrhizaOf: "forma micorrizas con", mutualistOf: "se asocia con", symbiontOf: "se asocia con"};
/* un carroñero (zopilotes, Cathartidae) se alimenta de un animal, no lo depreda */
const relacion = (t, s, o) => t === "eats" && (s.lin || [])[0] === "Animalia" && (o.lin || [])[0] === "Animalia" && (s.lin || [])[4] !== "Cathartidae" ? "depreda a" : REL[t] || t;
const absoluta = u => u ? new URL(u, location.href).href : "";
/* columnas por bloque: [clave, encabezado, valor(e, ctx)] */
const BLOQUES = [
  ["nombres", "Nombres", true, [["nombre_cientifico", e => e.sci], ["nombre_comun", e => e.com && e.com !== e.sci ? e.com : ""]]],
  ["clasif", "Clasificación", true, RANGOS.map((r, i) => [r === "género" ? "genero" : r, e => i === 4 ? (e.lin || [])[4] || e.fam || "" : (e.lin || [])[i] || ""])],
  ["campus", "En el campus", true, [["coleccion", e => e.grupo || ""], ["ejemplares", e => e.n || ""],
    ["jardines", e => Object.keys(e.jar || {}).map(j => j + ": " + e.jar[j]).join("; ")]]],
  ["ficha", "Datos de la ficha", false, [["origen", e => e.ori || ""], ["rasgos", e => Object.keys(e.ras || {}).map(k => k + ": " + e.ras[k]).join(" | ")]]],
  ["fotos", "Fotos (liga y crédito)", false, [["foto", e => absoluta(foto(e, ""))], ["foto_credito", e => { const p = parte(e); return p ? e.fotos[p].a || "" : ""; }]]],
  ["ligas", "Ligas", true, [["ficha", (e, c) => c.ficha(e)], ["inaturalist", e => "https://www.inaturalist.org/taxa/" + (e.inat || "search?q=" + encodeURIComponent(e.sci))]]],
  ["rels", "Relaciones con otras especies", false, [["relaciones", (e, c) => (c.rel.get(e.id) || []).join("; ")]]],
];
const celdaCSV = v => { v = String(v ?? ""); return /[",\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };

/* op: {lista: las de la vista, todas: todas las especies, nombreGrupo, interacciones: URL, ficha: e => URL} */
export function datos(op) {
  estilos();
  let dlg = document.getElementById("cl-gab-datos");
  if (dlg) dlg.remove();
  dlg = document.createElement("dialog");
  dlg.id = "cl-gab-datos"; dlg.className = "g-dlg"; dlg.setAttribute("aria-label", "Descargar datos");
  const base = op.lista, todas = op.todas || base, porId = new Map(todas.map(e => [e.id, e]));
  const grupos = new Map(); base.forEach(e => (e.lin || []).forEach((n, i) => { if (n && i >= 2 && i <= 4) { const k = i + "|" + n; grupos.set(k, (grupos.get(k) || 0) + 1); } }));
  const opGrupos = [...grupos.entries()].filter(([, v]) => v >= 2 && v < base.length).sort((a, b) => a[0].localeCompare(b[0], "es"));
  const origenes = [...new Set(base.map(e => (e.ori || "").trim()).filter(Boolean))].sort((a, b) => a.localeCompare(b, "es"));
  const o = {modo: "especies", formato: "csv", bloques: new Set(BLOQUES.filter(b => b[2]).map(b => b[0]))};
  const radios = (nombre, opciones, val) => `<div class="g-seg" role="radiogroup" aria-label="${esc(nombre)}">${opciones.map(([v, t]) => `<label><input type="radio" name="g-${esc(nombre)}" value="${esc(v)}" ${v === val ? "checked" : ""}><span>${esc(t)}</span></label>`).join("")}</div>`;
  const cita = `Campus Lab ITESO (${new Date().getFullYear()}). Especies del campus del ITESO [conjunto de datos]. ${location.origin}${location.pathname}. Licencia ${LICENCIA.nombre}.`;
  dlg.innerHTML = `<form method="dialog" class="g-dlg-in">
    <header><h2>Descargar datos</h2><button type="button" class="g-x" data-cerrar aria-label="Cerrar">×</button></header>
    <div class="g-dlg-cuerpo">
      <div class="g-ops">
        <fieldset><legend>Una fila por</legend>${radios("modo", [["especies", "Especie"], ["relaciones", "Relación entre especies"]], o.modo)}</fieldset>
        <fieldset><legend>De qué especies</legend>
          <select class="cl-field" name="grupo" aria-label="Grupo"><option value="">Toda la colección (${base.length})</option>${opGrupos.map(([k, v]) => { const [i, n] = k.split("|"); return `<option value="${esc(k)}">${esc(RANGOS[i][0].toUpperCase() + RANGOS[i].slice(1))}: ${esc(n)} (${v})</option>`; }).join("")}</select>
          ${origenes.length > 1 ? `<select class="cl-field" name="origen" aria-label="Origen"><option value="">Cualquier origen</option>${origenes.map(x => `<option>${esc(x)}</option>`).join("")}</select>` : ""}
          <input type="search" class="cl-field" name="busca" placeholder="Buscar por nombre (opcional)" aria-label="Buscar por nombre">
          <label class="g-chk"><input type="checkbox" name="confoto"> Solo con foto</label>
        </fieldset>
        <fieldset class="g-solo-especies"><legend>Qué columnas</legend>${BLOQUES.map(([k, t, , cols]) => `<label class="g-chk"><input type="checkbox" name="bloque" value="${k}" ${o.bloques.has(k) ? "checked" : ""} ${k === "nombres" ? "disabled" : ""}> ${esc(t)} <small>(${cols.length})</small></label>`).join("")}</fieldset>
        <fieldset><legend>Formato</legend>${radios("formato", [["csv", "CSV (Excel)"], ["json", "JSON"]], o.formato)}</fieldset>
        <fieldset><legend>Cómo citar</legend><p class="g-cita">${esc(cita)}</p><button type="button" class="cl-btn" data-copiar>Copiar la cita</button></fieldset>
      </div>
      <div class="g-vista g-vista-datos"><p class="g-aviso" aria-live="polite"></p><div class="g-tabla" tabindex="0" role="region" aria-label="Vista previa de los datos"></div></div>
    </div>
    <footer><span class="g-estado" role="status"></span><button type="button" class="cl-btn cl-btn-p" data-bajar>Descargar</button></footer></form>`;
  document.body.appendChild(dlg);
  const q = s => dlg.querySelector(s), estado = q(".g-estado"), aviso = q(".g-aviso"), tabla = q(".g-tabla");
  let pares = null, cargando = null;
  const relaciones = () => pares ? Promise.resolve(pares) : cargando || (cargando = (window.clJSON ? window.clJSON(op.interacciones) : fetch(op.interacciones, {credentials: "same-origin"}).then(r => { if (!r.ok) throw new Error("no se pudieron leer las relaciones"); return r.json(); }))
    .then(d => (pares = d.pares || []), err => { cargando = null; throw err; }));
  const lista = () => {
    const g = q("[name=grupo]").value, ori = (q("[name=origen]") || {}).value || "", b = q("[name=busca]").value.trim().toLowerCase(), cf = q("[name=confoto]").checked;
    return base.filter(e => (!g || (e.lin || [])[+g.split("|")[0]] === g.split("|")[1]) && (!ori || (e.ori || "").trim() === ori) && (!cf || parte(e))
      && (!b || e.sci.toLowerCase().includes(b) || (e.com || "").toLowerCase().includes(b)));
  };
  const tablaDe = async () => {
    const L = lista();
    if (o.modo === "relaciones") {
      const P = await relaciones(), ids = new Set(L.map(e => e.id));
      const filas = P.filter(p => ids.has(p[0]) || ids.has(p[1])).map(p => { const s = porId.get(p[0]), t = porId.get(p[1]); return s && t ? [s.sci, s.com && s.com !== s.sci ? s.com : "", relacion(p[2][0], s, t), t.sci, t.com && t.com !== t.sci ? t.com : "", p[2].join(" "), p[3]] : null; }).filter(Boolean);
      return {cab: ["especie", "nombre_comun", "relacion", "otra_especie", "otra_nombre_comun", "tipos_globi", "referencias"], filas, n: L.length};
    }
    const ctx = {ficha: e => absoluta(op.ficha(e)), rel: new Map()};
    if (o.bloques.has("rels")) {
      (await relaciones()).forEach(p => { const s = porId.get(p[0]), t = porId.get(p[1]); if (!s || !t) return;
        [[s, relacion(p[2][0], s, t) + " " + t.sci], [t, "(" + relacion(p[2][0], s, t) + ") " + s.sci]].forEach(([x, txt]) => { if (!ctx.rel.has(x.id)) ctx.rel.set(x.id, []); ctx.rel.get(x.id).push(txt); }); });
    }
    const cols = BLOQUES.filter(b => o.bloques.has(b[0])).flatMap(b => b[3]);
    return {cab: cols.map(c => c[0]), filas: L.map(e => cols.map(c => c[1](e, ctx))), n: L.length};
  };
  let t = 0, actual = null;
  const pinta = () => {
    clearTimeout(t);
    t = setTimeout(async () => {
      dlg.classList.toggle("g-es-rel", o.modo === "relaciones");
      try {
        actual = await tablaDe();
        const {cab, filas} = actual, muestra = filas.slice(0, 12);
        aviso.textContent = `${filas.length} ${filas.length === 1 ? "fila" : "filas"} y ${cab.length} columnas${o.modo === "relaciones" ? `, de ${actual.n} especies` : ""}. Aquí se ven las primeras ${muestra.length}.` +
          (o.modo === "relaciones" ? " Son relaciones registradas en cualquier parte del mundo (GloBI) entre especies que viven en el campus; no todas se han visto aquí." : "");
        tabla.innerHTML = `<table><thead><tr>${cab.map(c => `<th scope="col">${esc(c)}</th>`).join("")}</tr></thead><tbody>${muestra.map(f => `<tr>${f.map(v => `<td>${esc(corta(String(v ?? ""), 420))}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
      } catch (err) { aviso.textContent = "No se pudieron armar los datos: " + err.message; tabla.innerHTML = ""; }
    }, 120);
  };
  dlg.addEventListener("change", ev => {
    const el = ev.target;
    if (el.type === "radio") o[el.name.slice(2)] = el.value;
    else if (el.name === "bloque") el.checked ? o.bloques.add(el.value) : o.bloques.delete(el.value);
    pinta();
  });
  dlg.addEventListener("input", ev => { if (ev.target.name === "busca") pinta(); });
  q("[data-cerrar]").onclick = () => dlg.close();
  dlg.addEventListener("click", ev => { if (ev.target === dlg) dlg.close(); });
  dlg.addEventListener("close", () => dlg.remove());
  q("[data-copiar]").onclick = () => navigator.clipboard.writeText(cita).then(() => estado.textContent = "Cita copiada.", () => estado.textContent = "No se pudo copiar; selecciónala a mano.");
  q("[data-bajar]").onclick = async () => {
    try {
      const {cab, filas} = actual || await tablaDe(), nombreA = slug("campus-lab-" + (op.nombreGrupo || "especies") + (o.modo === "relaciones" ? "-relaciones" : ""));
      if (o.formato === "json") {
        const doc = {titulo: "Especies del campus del ITESO", fuente: "Campus Lab ITESO", cita, licencia: LICENCIA, generado: new Date().toISOString().slice(0, 10),
          nota: o.modo === "relaciones" ? "Relaciones de GloBI (CC0) entre especies que viven en el campus, reunidas con LinNeo." : "Datos por especie. Las fotos se citan con su autor y no se incluyen.",
          filas: filas.map(f => Object.fromEntries(cab.map((c, i) => [c, f[i]])))};
        bajar(new Blob([JSON.stringify(doc, null, 1)], {type: "application/json"}), nombreA + ".json");
      } else {
        /* con BOM para que Excel lea los acentos */
        bajar(new Blob(["﻿" + [cab, ...filas].map(f => f.map(celdaCSV).join(",")).join("\r\n")], {type: "text/csv;charset=utf-8"}), nombreA + ".csv");
      }
      estado.textContent = `Listo: ${filas.length} filas. Si los usas, cita a Campus Lab ITESO (${LICENCIA.nombre}).`;
    } catch (err) { estado.textContent = "No se pudo descargar: " + err.message; }
  };
  dlg.showModal();
  pinta();
  return dlg;
}

const CSS = `
/* el tema ITESO-4 trae "svg:hover path { fill: azul }": pintaría las ramas y los anillos al pasar el mouse */
.g-caja .g-svg path,.g-hoja-l svg path{fill:none}
.g-caja{position:relative;background:var(--cl-sf);border:1px solid var(--cl-line);border-radius:14px;overflow:hidden;height:min(84vh,900px);touch-action:none;cursor:grab;--deco:var(--cl-leaf)}
.g-caja.g-arrastra{cursor:grabbing}
.g-svg{position:absolute;inset:0;width:100%;height:100%;display:block}
.g-an{fill:none;stroke:var(--deco);stroke-width:1.6;opacity:.8}.g-p{stroke-dasharray:1 5;stroke-linecap:round;stroke-width:2;opacity:.75}
.g-gajo{stroke:var(--deco);stroke-width:1;opacity:.45;stroke-dasharray:2 4}.g-marco{fill:none;stroke:var(--deco);stroke-width:1.5;opacity:.7}
.g-rango{font-size:11.5px;fill:var(--deco);font-weight:600;letter-spacing:.04em;paint-order:stroke;stroke:var(--cl-sf);stroke-width:4px}
.g-rama{fill:none;stroke:var(--cl-ink2);stroke-width:1.3;opacity:.45;transition:stroke 160ms var(--cl-ease),opacity 160ms var(--cl-ease)}
.g-rama.g-on,.g-rama.g-savia{stroke:var(--cl-acc);opacity:1;stroke-width:2.4}
.g-nodo[data-k]{cursor:pointer}.g-nodo circle{fill:var(--deco);stroke:var(--cl-sf);stroke-width:2}
.g-cerrado circle{fill:var(--cl-sf);stroke:var(--cl-acc);stroke-dasharray:3 2}
.g-nodo text,.g-hoja text{font-size:12.5px;fill:var(--cl-ink);paint-order:stroke;stroke:var(--cl-sf);stroke-width:4px;stroke-linejoin:round}
.g-gen{font-style:italic}.g-hoja{cursor:pointer}.g-c{font-weight:600}.g-s{fill:var(--cl-ink2);font-style:italic;font-size:11.5px}
.g-aro{fill:var(--cl-sf);stroke:var(--deco);stroke-width:1}.g-hoja.g-on .g-aro,.g-hoja.g-sel .g-aro{stroke:var(--cl-acc);stroke-width:2.5}
.g-sin{fill:var(--cl-acc);font-weight:700;font-size:14px;stroke:none}
.g-nu-aro{fill:var(--cl-sf);stroke:var(--deco);stroke-width:1.6}.g-nu-p{fill:none;stroke:var(--deco);stroke-width:2;stroke-dasharray:1 4.5;stroke-linecap:round}
.g-nu-rayo{stroke:var(--deco);stroke-width:1.2;opacity:.75}.g-nu-rombo{fill:var(--deco)}
.g-nu-t{fill:var(--deco);font-weight:700;font-size:13px;letter-spacing:.06em;text-anchor:middle;dominant-baseline:central}
.g-nodo:focus-visible,.g-hoja:focus-visible,.g-st:focus-visible,.g-zoom button:focus-visible{outline:2px solid var(--cl-acc);outline-offset:3px}
.g-st{position:absolute;width:clamp(76px,10vw,132px);aspect-ratio:1;padding:0;border:0;background:none;cursor:pointer;z-index:2;transform:translate(var(--hx,0px),var(--hy,0px)) rotate(var(--r,0deg));transition:transform 700ms var(--cl-ease)}
.g-st img{width:100%;height:100%;object-fit:contain;display:block;filter:drop-shadow(0 2px 2px rgba(8,20,28,.2)) drop-shadow(0 8px 12px rgba(8,20,28,.14))}
.g-st span{position:absolute;left:50%;bottom:-6px;transform:translateX(-50%) rotate(calc(-1*var(--r,0deg)));background:var(--cl-ink);color:var(--cl-sf);font-size:12px;font-weight:600;padding:2px 8px;border-radius:99px;white-space:nowrap;opacity:0;transition:opacity 160ms var(--cl-ease)}
.g-st:hover span,.g-st:focus-visible span,.g-st.g-on span{opacity:1}
.g-zoom{position:absolute;right:12px;bottom:12px;z-index:3;display:flex;flex-direction:column;gap:6px}
.g-zoom button{width:40px;height:40px;border-radius:10px;border:1.5px solid var(--cl-line);background:var(--cl-sf);color:var(--cl-ink);font:600 18px var(--cl-font, sans-serif);cursor:pointer}
.g-carta{position:absolute;top:16px;right:64px;width:min(280px,calc(100% - 32px));aspect-ratio:5/8;z-index:4;perspective:1200px}
.g-carta[hidden]{display:none}
.g-carta-in{position:relative;width:100%;height:100%;transform-style:preserve-3d;transition:transform 650ms var(--cl-ease)}
.g-carta.g-vuelta .g-carta-in{transform:rotateY(180deg)}
.g-cara{position:absolute;inset:0;backface-visibility:hidden;background:color-mix(in srgb,var(--deco) 8%,var(--cl-sf));border:1.5px solid var(--deco);border-radius:10px;box-shadow:inset 0 0 0 5px color-mix(in srgb,var(--deco) 8%,var(--cl-sf)),inset 0 0 0 6.5px var(--deco),0 18px 40px rgba(8,20,28,.22);padding:18px 18px 14px;display:flex;flex-direction:column;gap:8px;overflow:hidden;color:var(--cl-ink)}
.g-dorso{transform:rotateY(180deg)}
.g-num{text-align:center;color:var(--deco);font-weight:700;font-size:14px;letter-spacing:.08em}
.g-cara img{width:100%;aspect-ratio:1;object-fit:cover;border-radius:50% 50% 8px 8px;border:1.5px solid var(--deco);background:var(--cl-bg)}
.g-cara h3{font-size:22px;line-height:1.1;margin:4px 0 0;text-align:center;font-family:var(--cl-font-b)}
.g-cara .g-sci{font-style:italic;color:var(--cl-ink2);text-align:center;margin:0}
.g-pie{margin-top:auto;display:flex;justify-content:space-between;gap:8px;font-size:13px;color:var(--cl-ink2);border-top:1px solid var(--deco);padding-top:8px}
.g-linaje{list-style:none;margin:0;padding:0;font-size:14px}.g-linaje li{display:grid;grid-template-columns:62px minmax(0,1fr);gap:8px;padding:5px 0;border-bottom:1px dotted var(--deco)}
.g-linaje li span{color:var(--deco);font-weight:600}.g-linaje li:nth-child(n+6) b{font-style:italic}.g-dato{font-size:14px;margin:0}
.g-acc{position:absolute;left:0;right:0;bottom:-52px;display:flex;justify-content:center;gap:8px}
.g-mueve .g-st img{animation:g-flota 9s ease-in-out infinite;animation-delay:var(--retraso)}
.g-mueve .g-rama.g-savia{stroke-dasharray:7 11;animation:g-fluye 900ms linear infinite}
.g-mueve .g-carta.g-entra .g-carta-in{animation:g-llega 650ms var(--cl-ease)}
.g-vivo .g-rama{stroke-dasharray:var(--l) var(--l);stroke-dashoffset:var(--l);animation:g-crece 900ms var(--cl-ease) forwards;animation-delay:calc(var(--d) * 140ms)}
.g-vivo .g-hoja,.g-vivo .g-nodo{opacity:0;animation:g-aparece 500ms var(--cl-ease) forwards;animation-delay:calc(var(--d) * 140ms + 300ms)}
@keyframes g-crece{to{stroke-dashoffset:0}}@keyframes g-aparece{to{opacity:1}}
@keyframes g-flota{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-7px) rotate(2.5deg)}}
@keyframes g-fluye{to{stroke-dashoffset:-18}}@keyframes g-llega{from{transform:rotateY(-90deg) translateY(12px)}}
@media (prefers-reduced-motion:reduce){.g-vivo .g-rama,.g-vivo .g-hoja,.g-vivo .g-nodo{animation:none;opacity:1;stroke-dashoffset:0}.g-mueve .g-st img,.g-mueve .g-rama.g-savia,.g-mueve .g-carta.g-entra .g-carta-in{animation:none}}
@media (max-width:600px){.g-st{width:60px}.g-st:nth-of-type(n+5){display:none}.g-caja{height:76vh}
  .g-carta{top:auto;bottom:62px;right:16px;left:16px;width:auto;aspect-ratio:auto;height:min(440px,70%)}.g-acc{bottom:-50px}.g-caja:has(.g-carta:not([hidden])) .g-zoom{display:none}}
.g-dlg{width:min(1180px,96vw);max-height:94vh;padding:0;border:1px solid var(--cl-line);border-radius:16px;background:var(--cl-sf);color:var(--cl-ink);font-family:var(--cl-font)}
.g-dlg::backdrop{background:rgba(8,20,28,.55)}
.g-dlg-in{display:flex;flex-direction:column;max-height:94vh}
.g-dlg header,.g-dlg footer{display:flex;align-items:center;gap:10px;padding:14px 20px;border-bottom:1px solid var(--cl-line)}
.g-dlg footer{border-top:1px solid var(--cl-line);border-bottom:0;justify-content:flex-end;flex-wrap:wrap}
.g-dlg h2{font-size:22px;margin:0;flex:1;font-family:var(--cl-font-b)}
.g-x{width:40px;height:40px;border-radius:10px;border:1.5px solid var(--cl-line);background:var(--cl-sf);color:var(--cl-ink);font-size:22px;cursor:pointer}
.g-dlg-cuerpo{display:grid;grid-template-columns:minmax(260px,320px) minmax(0,1fr);overflow:hidden;min-height:0;flex:1}
.g-ops{overflow:auto;padding:14px 20px;border-right:1px solid var(--cl-line)}
.g-ops fieldset{border:0;margin:0 0 14px;padding:0;display:grid;gap:6px}
.g-ops legend{font-family:var(--cl-font-sb);font-weight:600;margin-bottom:6px;font-size:14px}
.g-seg{display:flex;flex-wrap:wrap;gap:6px}.g-seg label{cursor:pointer}.g-seg input{position:absolute;opacity:0;pointer-events:none}
.g-seg span{display:inline-block;min-height:36px;padding:7px 12px;border:1.5px solid var(--cl-line);border-radius:99px;font-size:14px}
.g-seg input:checked+span{background:var(--cl-fill);border-color:var(--cl-fill);color:var(--cl-on-fill)}
.g-seg input:focus-visible+span{outline:2px solid var(--cl-acc);outline-offset:2px}
.g-solo-ficha{display:none!important}.g-es-ficha .g-solo-ficha{display:grid!important}.g-es-ficha .g-no-ficha{display:none!important}
.g-vista{overflow:auto;padding:18px;background:var(--cl-bg);display:grid;align-content:start;justify-items:center;gap:8px}
.g-hoja-l{width:min(100%,calc((94vh - 190px) * var(--ar,.77)));box-shadow:0 2px 4px rgba(8,20,28,.12),0 16px 40px rgba(8,20,28,.14);background:#fbfcfc}
.g-hoja-l svg{display:block;width:100%;height:auto}
.g-aviso{font-size:14px;color:var(--cl-ink2);max-width:640px;margin:0}.g-aviso:empty{display:none}
.g-estado{flex:1;font-size:14px;color:var(--cl-ink2)}
.g-chk{display:flex;align-items:center;gap:8px;min-height:32px;font-size:14px;cursor:pointer}.g-chk input{width:18px;height:18px;accent-color:var(--cl-fill)}.g-chk small{color:var(--cl-ink2)}
.g-chk input:focus-visible{outline:2px solid var(--cl-acc);outline-offset:2px}
.g-cita{margin:0;font-size:13px;line-height:1.45;color:var(--cl-ink2);overflow-wrap:anywhere}
.g-es-rel .g-solo-especies{display:none}
.g-vista-datos{justify-items:stretch}
.g-tabla{overflow:auto;max-height:calc(94vh - 220px);border:1px solid var(--cl-line);border-radius:8px;background:var(--cl-sf)}
.g-tabla:focus-visible{outline:2px solid var(--cl-acc);outline-offset:2px}
.g-tabla table{border-collapse:collapse;font-size:13px;min-width:100%}
.g-tabla th,.g-tabla td{padding:6px 10px;border-bottom:1px solid var(--cl-line);text-align:left;vertical-align:top;max-width:28ch}
.g-tabla th{position:sticky;top:0;background:var(--cl-wash);font-family:var(--cl-font-sb);font-weight:600;white-space:nowrap}
@media (max-width:760px){.g-dlg-cuerpo{grid-template-columns:minmax(0,1fr);overflow:auto}.g-ops{border-right:0;border-bottom:1px solid var(--cl-line);overflow:visible}.g-vista{overflow:visible}}
`;
