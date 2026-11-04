/* Mapa chico: dónde está la especie en el campus. Mismo mapa que cl-kit.js */
(function () {
  var sec = fragmentElement.querySelector(".cl-mc");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var urlDatos = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/arboles-2";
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

  var prepara = function (D) {
    var esp = D.arboles.especies;
    D.byId = {}; esp.forEach(function (e) { e.partes = PARTES.filter(function (p) { return e.fotos[p]; }); D.byId[e.id] = e; });
    D.ptsOf = {}; D.placa = {};
    D.mapa.pts.forEach(function (p) { var e = esp[p[3]]; (D.ptsOf[e.id] = D.ptsOf[e.id] || []).push(p); D.placa[p[0]] = p; });
    return D;
  };
  var ambos = function (fn) {
    var urlMapa = (sec.dataset.mapa || "").trim() || "/documents/d/campuslab/mapa-campus";
    var va = function () { Promise.all([window.clJSON(urlDatos), window.clJSON(urlMapa)]).then(function (r) { fn(prepara({ arboles: r[0], mapa: r[1] })); }, function (err) { var a = sec.querySelector(".cl-aviso-editor"); a.hidden = false; a.textContent = "Aviso para quien edita: " + err.message + ". Revisa las URL en la Configuración."; }); };
    if (window.clJSON) va(); else document.addEventListener("cl-base", va, { once: true });
  };
  var reduce = window.matchMedia("(prefers-reduced-motion: reduce)");
  var conParam = function (url, k, v) { return url + (url.indexOf("?") >= 0 ? "&" : "?") + k + "=" + encodeURIComponent(v); };
  /* ═══ Componente: mapa del campus ═══ */
  var mapa = {
    mount: function (el, D, o) {
      // o: { hi: [ids], foco, placa, zoom: "todo"|"hi", controles, onPick(placa), ar, label }
      var M = D.mapa, pts = M.pts, esp = D.arboles.especies, hiSet = {};
      (o.hi || []).forEach(function (id) { hiSet[id] = 1; });
      var base = "<g>" + M.bld.map(function (d) { return '<path class="cl-bld" d="' + d + '"/>'; }).join("") + "</g><g>" + M.cam.map(function (d) { return '<path class="cl-cam" d="' + d + '"/>'; }).join("") + "</g>";
      var dots = "", top = "";
      pts.forEach(function (p) { var on = hiSet[esp[p[3]].id], c = '<circle class="cl-pt' + (on ? " cl-hi" : "") + '" cx="' + p[1] + '" cy="' + p[2] + '" r="' + (on ? 5 : 2.1) + '"/>'; if (on) top += c; else dots += c; });
      var q = o.placa && D.placa[o.placa], yo = q ? '<circle class="cl-pt cl-hi" cx="' + q[1] + '" cy="' + q[2] + '" r="4"/><circle class="cl-yo" cx="' + q[1] + '" cy="' + q[2] + '" r="10"/>' : "";
      var caja = function (list) { var xs = list.map(function (p) { return p[1]; }).sort(function (a, b) { return a - b; }), ys = list.map(function (p) { return p[2]; }).sort(function (a, b) { return a - b; }); var k = function (a, f) { return a[Math.floor((a.length - 1) * f)]; }; return list.length > 40 ? [k(xs, .03), k(ys, .03), k(xs, .97), k(ys, .97)] : [xs[0], ys[0], xs[xs.length - 1], ys[ys.length - 1]]; };
      var ar = o.ar || 1.6;
      var vb = function (b) { var pad = 30, w = Math.max(b[2] - b[0] + pad * 2, 120), h = Math.max(b[3] - b[1] + pad * 2, 120 / ar); if (w / h > ar) h = w / ar; else w = h * ar; var cx = (b[0] + b[2]) / 2, cy = (b[1] + b[3]) / 2; return [cx - w / 2, cy - h / 2, w, h]; };
      var hiPts = pts.filter(function (p) { return hiSet[esp[p[3]].id]; });
      var todo = vb(caja(pts)), enfoque = q ? vb([q[1] - 110, q[2] - 80, q[1] + 110, q[2] + 80]) : (o.zoom === "hi" && hiPts.length ? vb(caja(hiPts)) : todo);
      el.classList.add("cl-mapa"); el.classList.toggle("cl-foco", !!o.foco); el.style.setProperty("--ar", ar);
      el.innerHTML = '<svg viewBox="' + enfoque.join(" ") + '" role="img" aria-label="' + esc(o.label || "Mapa del campus") + '">' + base + "<g>" + dots + "</g><g>" + top + "</g>" + yo + "</svg>" +
        (o.controles ? '<div class="cl-mapa-zoom"><button class="cl-btn" type="button" data-z="todo">Todo el campus</button>' + (hiPts.length || q ? '<button class="cl-btn" type="button" data-z="foco">Acercar</button>' : "") + "</div>" : "");
      var svg = el.querySelector("svg"), cur = enfoque.slice();
      var ir = function (dst) {
        if (reduce.matches) { cur = dst; svg.setAttribute("viewBox", dst.join(" ")); return; }
        var src = cur.slice(), t0 = performance.now();
        var step = function (now) { var t = Math.min((now - t0) / 260, 1), k = 1 - Math.pow(1 - t, 3); cur = src.map(function (v, i) { return v + (dst[i] - v) * k; }); svg.setAttribute("viewBox", cur.join(" ")); if (t < 1) requestAnimationFrame(step); };
        requestAnimationFrame(step);
      };
      el.onclick = function (ev) {
        var z = ev.target.closest("[data-z]"); if (z) { ir(z.dataset.z === "todo" ? todo : enfoque); return; }
        if (!o.onPick) return;
        var pt = svg.createSVGPoint(); pt.x = ev.clientX; pt.y = ev.clientY; var m = svg.getScreenCTM(); if (!m) return; var loc = pt.matrixTransform(m.inverse());
        var tol = cur[2] / svg.clientWidth * 14, best = null, bd = tol * tol;
        pts.forEach(function (p) { var dx = p[1] - loc.x, dy = p[2] - loc.y, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = p; } });
        if (best) o.onPick(best[0]);
      };
    }
  };


  ambos(function (D) {
    var id = window.clEspecieId() || (enEditor ? sec.dataset.muestra : ""), e = D.byId[id], t = sec.querySelector(".cl-mc-t"), pag = (sec.dataset.pagina || "").trim() || "/mapas";
    if (!e) { sec.hidden = true; return; }
    t.innerHTML = "<h2>" + e.n + " " + (e.n === 1 ? "árbol" : "árboles") + " en el campus</h2><ul>" + Object.keys(e.jar).map(function (j) { return "<li><span>" + esc(j) + "</span><b>" + e.jar[j] + "</b></li>"; }).join("") + '</ul><a class="cl-btn" href="' + esc(conParam(pag, "id", e.id)) + '">Ver en el mapa</a>';
    mapa.mount(sec.querySelector(".cl-mc-m"), D, { hi: [e.id], foco: true, zoom: "hi", ar: 1.4, label: "Ubicación de " + e.com });
  });
})();
