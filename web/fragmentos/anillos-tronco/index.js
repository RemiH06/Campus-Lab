/* Anillos del tronco: cada parte fotografiada es un anillo. Mismo dibujo que cl-kit.js; cada especie tiene su contorno */
(function () {
  var sec = fragmentElement.querySelector(".cl-at");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var urlDatos = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/especies";
  var PARTES = ["fruto", "flor", "hoja", "tronco", "arbol_completo"]; /* de la médula hacia la corteza */
  var NOM = { arbol_completo: "Árbol completo", tronco: "Tronco", hoja: "Hoja", flor: "Flor", fruto: "Fruto" };
  var foto = function (nombre, tam) { return "/documents/d/campuslab/" + encodeURIComponent(nombre) + (tam === "chica" ? "?imageThumbnail=1" : tam === "grande" ? "?imagePreview=1" : ""); };
  var inat = function (e) { return "https://www.inaturalist.org/taxa/" + (e.inat || "search?q=" + encodeURIComponent(e.sci)); };
  /* la especie de esta página: ?id= hoy, /w/<especie> cuando exista la plantilla; en el editor, la de muestra */
  var especie = function (D) {
    var id = window.clEspecieId() || (enEditor ? sec.dataset.muestra : ""), e = null;
    D.especies.forEach(function (x) { if (x.id === id) e = x; });
    if (e) e.partes = PARTES.filter(function (p) { return e.fotos[p]; });
    return e;
  };
  var conDatos = function (fn) {
    var va = function () { window.clJSON(urlDatos).then(fn, function (err) { sec.querySelector(".cl-aviso-editor").hidden = false; sec.querySelector(".cl-aviso-editor").textContent = "Aviso para quien edita: " + err.message + ". Revisa la URL de los datos en la Configuración."; }); };
    if (window.clJSON) va(); else document.addEventListener("cl-base", va, { once: true });
  };

  var hash = function (s) { var h = 2166136261; for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };
  var rng = function (seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  var MIX = { fruto: "92%", flor: "76%", hoja: "60%", tronco: "44%", arbol_completo: "30%" };
  /* ═══ Componente: anillos del tronco (5 partes) ═══ */
  var anillos = {
    mount: function (el, e, sel, onPick) {
      var R = rng(hash(e.id)), cx = 110, cy = 110, r0 = 20, dr = 17.5;
      var ondas = [1 + R() * 3, 2 + R() * 4, 3 + R() * 5].map(function (f) { return { f: Math.round(f), ph: R() * 6.28, a: 0.8 + R() * 1.6 }; });
      var radio = function (r, a) { return r + ondas.reduce(function (s, o) { return s + o.a * (r / 100) * Math.sin(o.f * a + o.ph); }, 0); };
      var curva = function (r) { var d = ""; for (var i = 0; i <= 72; i++) { var a = i / 72 * Math.PI * 2, rr = radio(r, a); d += (i ? "L" : "M") + (cx + rr * Math.cos(a)).toFixed(1) + "," + (cy + rr * Math.sin(a)).toFixed(1); } return d + "Z"; };
      var svg = "";
      for (var i = PARTES.length - 1; i >= 0; i--) {
        var p = PARTES[i], ro = r0 + dr * (i + 1), ri = r0 + dr * i, has = !!e.fotos[p], grains = "";
        if (has) for (var g = 1; g <= 2; g++) grains += '<path class="cl-grain" d="' + curva(ri + dr * g / 3) + '"/>';
        svg += '<g class="cl-ring ' + (has ? "cl-has" : "cl-no") + (p === sel ? " cl-sel" : "") + '" style="--mix:' + MIX[p] + '" data-parte="' + p + '"' +
          (has ? ' role="button" tabindex="0" aria-label="Ver foto de ' + NOM[p].toLowerCase() + '"' : ' aria-hidden="true"') + '><path class="cl-band" d="' + curva(ro) + curva(ri) + '"/>' + grains + '<path class="cl-edge" d="' + curva(ro) + '"/></g>';
      }
      svg += '<path class="cl-medula" d="' + curva(r0) + '"/><text class="cl-medula-t" x="' + cx + '" y="' + cy + '">' + e.partes.length + "/5</text>";
      var leg = PARTES.slice().reverse().map(function (p) {
        var has = !!e.fotos[p];
        return '<li class="' + (has ? "" : "cl-no") + '" style="--mix:' + MIX[p] + '"><button type="button" data-parte="' + p + '" aria-pressed="' + (p === sel) + '"' + (has ? "" : " disabled") + '><span class="cl-sw"></span>' + NOM[p] + (has ? "" : " · falta foto") + "</button></li>";
      }).join("");
      el.innerHTML = '<svg viewBox="0 0 220 220" role="group" aria-label="Partes fotografiadas: ' + e.partes.length + ' de 5">' + svg + '</svg><ul class="cl-leyenda">' + leg + "</ul>";
      el.onclick = function (ev) { var t = ev.target.closest("[data-parte]"); if (t && e.fotos[t.dataset.parte]) onPick(t.dataset.parte); };
      el.onkeydown = function (ev) { if ((ev.key === "Enter" || ev.key === " ") && ev.target.matches(".cl-ring[role=button]")) { ev.preventDefault(); onPick(ev.target.dataset.parte); } };
    }
  };


  conDatos(function (D) {
    var e = especie(D), el = sec.querySelector(".cl-anillos");
    if (!e || (e.grupo && e.grupo !== "Árboles" && e.grupo !== "Palmas")) { sec.style.display = "none"; return; }
    var sel = e.partes[e.partes.length - 1] || null;
    var elige = function (p, callado) { sel = p; anillos.mount(el, e, sel, elige); if (!callado) document.dispatchEvent(new CustomEvent("cl-parte", { detail: p })); };
    document.addEventListener("cl-parte", function (ev) { if (ev.detail !== sel && e.fotos[ev.detail]) elige(ev.detail, true); });
    elige(sel, true);
  });
})();
