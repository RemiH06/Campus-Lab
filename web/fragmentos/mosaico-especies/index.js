/* Mosaico de especies con buscador: mismo empacador y paspartú que cl-kit.js. Lee los datos de especies; con Grupo en
   Configuración muestra solo esa colección (campo grupo de cada especie; sin campo, todas). */
(function () {
  var sec = fragmentElement.querySelector(".cl-mo");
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

  var hash = function (s) { var h = 2166136261; for (var i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; };
  var rng = function (seed) { return function () { seed |= 0; seed = seed + 0x6D2B79F5 | 0; var t = Math.imul(seed ^ seed >>> 15, 1 | seed); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; };
  var conParam = function (url, k, v) { return url + (url.indexOf("?") >= 0 ? "&" : "?") + k + "=" + encodeURIComponent(v); };
  var norm = function (s) { return String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase(); };
  /* ═══ Componente: mosaico (empacador tipo tetris de LinNeo, con azar sembrado para que no cambie en cada carga) ═══ */
  var FORMAS = {
    2: [[[0, 0], [1, 0]], [[0, 0], [0, 1]]],
    3: [[[0, 0], [1, 0], [0, 1]], [[0, 0], [1, 0], [1, 1]], [[0, 0], [0, 1], [1, 1]], [[1, 0], [0, 1], [1, 1]]],
    4: [[[0, 0], [1, 0], [0, 1], [1, 1]], [[0, 0], [1, 0], [2, 0], [1, 1]], [[0, 0], [0, 1], [0, 2], [1, 2]], [[1, 0], [2, 0], [0, 1], [1, 1]]],
    5: [[[0, 0], [0, 1], [0, 2], [0, 3], [1, 3]], [[0, 0], [1, 0], [2, 0], [3, 0], [0, 1]], [[0, 0], [1, 0], [1, 1], [1, 2], [1, 3]], [[3, 0], [0, 1], [1, 1], [2, 1], [3, 1]]]
  };
  function empacar(items, cols) {
    var occ = {}, out = [];
    var cabe = function (sh, x, y) { return sh.every(function (c) { return x + c[0] < cols && !occ[(x + c[0]) + "," + (y + c[1])]; }); };
    var busca = function (sh) { for (var y = 0; y < 4000; y++) for (var x = 0; x < cols; x++) if (cabe(sh, x, y)) return [x, y]; return null; };
    var orden = items.filter(function (e) { return e.partes.length === 4; }).concat(items.filter(function (e) { return e.partes.length !== 4; }));
    orden.forEach(function (e) {
      var R = rng(hash(e.id)), k = e.partes.length, sh;
      if (k <= 1) { sh = [[0, 0]]; if (k === 1 && R() < 0.35 && cols >= 6) { var big = [[0, 0], [1, 0], [0, 1], [1, 1]]; if (busca(big)) sh = big; } }
      else { var fs = FORMAS[Math.min(k, 5)].filter(function (f) { return f.every(function (c) { return c[0] < cols; }); }); sh = fs.length ? fs[Math.floor(R() * fs.length)] : [[0, 0]]; } /* en celular hay pocas columnas: solo las formas que caben */
      var pos = busca(sh); if (!pos) return;
      sh.forEach(function (c) { occ[(pos[0] + c[0]) + "," + (pos[1] + c[1])] = 1; });
      out.push({ e: e, x: pos[0], y: pos[1], sh: sh });
    });
    return out;
  }
  /* Paspartú de cada especie: una pieza blanca (capa SVG debajo de las fotos) con la forma del tetrominó. Las casillas
     están separadas por huecos, así que la pieza se arma en una retícula doble (casilla, hueco, casilla…): entra cada
     casilla, el hueco entre dos vecinas y el centro de un bloque de 2×2. Las fotos de una misma especie se estiran sobre
     el hueco hasta dejar una junta de 2 px y por fuera se meten 2 px (ver margenes()): el blanco que asoma es el marco,
     y entre especies queda el hueco completo */
  function contornos(piezas, cell, gap) {
    var px = function (j) { return (Math.floor(j / 2) * (cell + gap) + (j % 2 ? cell : 0)).toFixed(1); };
    return piezas.filter(function (b) { return b.e.partes.length; }).map(function (b) {
      var c = {}, L = {}, area = "";
      b.sh.forEach(function (s) { c[(b.x + s[0]) + "," + (b.y + s[1])] = 1; });
      var en = function (x, y) { return c[x + "," + y]; };
      Object.keys(c).forEach(function (k) {
        var x = +k.split(",")[0], y = +k.split(",")[1];
        L[2 * x + "," + 2 * y] = 1;
        if (en(x + 1, y)) L[(2 * x + 1) + "," + 2 * y] = 1;
        if (en(x, y + 1)) L[2 * x + "," + (2 * y + 1)] = 1;
        if (en(x + 1, y) && en(x, y + 1) && en(x + 1, y + 1)) L[(2 * x + 1) + "," + (2 * y + 1)] = 1;
      });
      Object.keys(L).forEach(function (k) {
        var i = +k.split(",")[0], j = +k.split(",")[1];
        area += "M" + px(i) + " " + px(j) + "H" + px(i + 1) + "V" + px(j + 1) + "H" + px(i) + "Z";
      });
      return '<g data-id="' + esc(b.e.id) + '"><path class="cl-mat" d="' + area + '"/></g>';
    }).join("");
  }
  /* Margen de cada foto: hacia una casilla de su misma especie se estira (--mi), hacia afuera se mete (--mo). Si se
     estira hacia dos lados y la casilla en diagonal no es de la especie (la esquina de adentro de una L), se le recorta
     esa esquina para que no se asome al hueco */
  function margenes(b, cub) {
    var suya = {}, mia = {};
    b.sh.forEach(function (s) { suya[(b.x + s[0]) + "," + (b.y + s[1])] = 1; });
    cub.forEach(function (c) { mia[c[0] + "," + c[1]] = 1; });
    var hacia = function (dx, dy) { return cub.some(function (c) { var k = (c[0] + dx) + "," + (c[1] + dy); return suya[k] && !mia[k]; }); };
    var ar = hacia(0, -1), de = hacia(1, 0), ab = hacia(0, 1), iz = hacia(-1, 0), x = cub[0][0], y = cub[0][1];
    var corta = function (a, b2, dx, dy) { return cub.length === 1 && a && b2 && !suya[(x + dx) + "," + (y + dy)]; };
    var m = "var(--m)", n = "calc(100% - var(--m))", s = function (v) { return v ? "var(--mi)" : "var(--mo)"; };
    var pts = [].concat(corta(ar, iz, -1, -1) ? ["0 " + m, m + " " + m, m + " 0"] : ["0 0"],
      corta(ar, de, 1, -1) ? [n + " 0", n + " " + m, "100% " + m] : ["100% 0"],
      corta(ab, de, 1, 1) ? ["100% " + n, n + " " + n, n + " 100%"] : ["100% 100%"],
      corta(ab, iz, -1, 1) ? [m + " 100%", m + " " + n, "0 " + n] : ["0 100%"]);
    return "margin:" + s(ar) + " " + s(de) + " " + s(ab) + " " + s(iz) + (pts.length > 4 ? ";clip-path:polygon(" + pts.join(",") + ")" : "");
  }
  /* Al pasar el mouse o llegar con el teclado a cualquier foto, se resalta la pieza completa de su especie */
  function resaltarPieza(el) {
    var marca = function (ev) {
      var c = ev.type === "mouseleave" ? null : ev.target.closest("[data-id]"), id = c && c.dataset.id;
      [].forEach.call(el.querySelectorAll(".cl-mos-svg g"), function (g) { g.classList.toggle("cl-on", g.dataset.id === id); });
    };
    el.addEventListener("mouseover", marca); el.addEventListener("focusin", marca); el.addEventListener("mouseleave", marca); el.addEventListener("focusout", marca);
  }
  var HUECO = 12; /* px entre fotos (Maya, 21-oct: que la vista respire) */
  var mosaico = {
    mount: function (el, items, cfg) {
      /* lado mínimo de la casilla: 149 px (116 en celular) y crece con el texto (--u); las columnas llenan el ancho, así cada
         casilla queda entre el mínimo y el doble. Todo se guarda como fracción del ancho */
      var w = el.clientWidth || 800, u = parseFloat(getComputedStyle(el).fontSize) / 16 || 1, min = (w < 520 ? 116 : 149) * u,
          cols = Math.max(2, Math.floor((w + HUECO) / (min + HUECO))), lado = (w - (cols - 1) * HUECO) / cols;
      el.style.setProperty("--cols", cols); el.style.setProperty("--cr", (lado / w).toFixed(5)); el.style.setProperty("--gr", (HUECO / w).toFixed(5));
      el._args = [items, cfg]; el._cols = cols;
      if (!el.dataset.pieza) {
        el.dataset.pieza = "1"; resaltarPieza(el);
        /* al cambiar el ancho (ventana, zoom, barra de scroll) solo se rearma si cambia el número de columnas; si no, todo escala solo */
        if (window.ResizeObserver) { var t; new ResizeObserver(function () { clearTimeout(t); t = setTimeout(function () {
          var ww = el.clientWidth, mm = (ww < 520 ? 116 : 149) * (parseFloat(getComputedStyle(el).fontSize) / 16 || 1);
          if (ww && Math.max(2, Math.floor((ww + HUECO) / (mm + HUECO))) !== el._cols) mosaico.mount(el, el._args[0], el._args[1]);
        }, 120); }).observe(el); }
      }
      if (!items.length) { el.innerHTML = '<p class="cl-mos-vacio">Ninguna especie coincide. Prueba con el nombre común, la familia o un jardín.</p>'; return; }
      var piezas = empacar(items, cols), filas = piezas.reduce(function (m, b) { return Math.max(m, b.y + Math.max.apply(null, b.sh.map(function (s) { return s[1]; })) + 1); }, 0);
      el.innerHTML = '<svg class="cl-mos-svg" aria-hidden="true" viewBox="0 0 ' + w + " " + (filas * (lado + HUECO) - HUECO).toFixed(1) + '">' + contornos(piezas, lado, HUECO) + "</svg>" + piezas.map(function (b) {
        var e = b.e, nombre = esc(e.com), href = esc(conParam(cfg.ficha, "id", e.id));
        if (!e.partes.length) return '<a class="cl-mos-c cl-falta" href="' + href + '" data-id="' + esc(e.id) + '" style="grid-area:' + (b.y + 1) + "/" + (b.x + 1) + '" aria-label="' + nombre + ', sin fotos todavía"><b>?</b>' + nombre + "</a>";
        var cells = b.sh.length === e.partes.length ? b.sh : b.sh.slice(0, 1);
        return cells.map(function (c, i) {
          var p = e.partes[i] || e.partes[0], area = (b.y + c[1] + 1) + "/" + (b.x + c[0] + 1) + (b.sh.length === 4 && e.partes.length === 1 ? "/span 2/span 2" : "");
          var first = i === 0, x = b.x + c[0], y = b.y + c[1], cub = /span/.test(area) ? [[x, y], [x + 1, y], [x, y + 1], [x + 1, y + 1]] : [[x, y]];
          return '<a class="cl-mos-c' + (first ? " cl-lbl" : "") + '" href="' + href + '" data-id="' + esc(e.id) + '" data-nombre="' + (first ? nombre : "") + '" style="grid-area:' + area + ";" + margenes(b, cub) + '"' +
            (first ? ' aria-label="' + nombre + ", " + e.partes.length + ' de 5 partes"' : ' tabindex="-1" aria-hidden="true"') + '><img loading="lazy" src="' + esc(foto(e.fotos[p].f, "chica")) + '" alt=""></a>';
        }).join("");
      }).join("");
    }
  };


  var el = sec.querySelector(".cl-mosaico"), input = sec.querySelector("input"), tabs = sec.querySelector(".cl-tabs"), tools = sec.querySelector(".cl-col-tools"), S = { q: "", filtro: "todas" }, t;
  var cfg = { ficha: (sec.dataset.ficha || "").trim() || "especie" }, grupo = (sec.dataset.grupo || "").trim();
  conDatos(function (D) {
    var E = D.especies.filter(function (e) { return !grupo || !e.grupo || e.grupo === grupo; });
    E.forEach(function (e) { e.partes = PARTES.filter(function (p) { return e.fotos[p]; }); });
    var con = E.filter(function (e) { return e.partes.length; }).length, partes = E.reduce(function (s, e) { return s + e.partes.length; }, 0), tot = E.length * PARTES.length;
    sec.querySelector(".cl-progreso").innerHTML = "<p><b>" + E.length + "</b> especies · <b>" + con + "</b> con foto · <b>" + partes + "</b> de " + tot + ' partes</p><div class="cl-barra-p" aria-hidden="true"><i style="width:' + (100 * partes / tot).toFixed(1) + '%"></i></div>';
    tabs.innerHTML = [["todas", "Todas"], ["con", "Con foto"], ["faltan", "Les faltan partes"], ["sin", "Sin foto"]].map(function (f) { return '<button class="cl-btn" type="button" data-filtro="' + f[0] + '" aria-pressed="' + (f[0] === S.filtro) + '">' + f[1] + "</button>"; }).join("");
    tools.hidden = false;
    var lista = function () {
      var q = norm(S.q.trim());
      return E.filter(function (e) {
        var k = e.partes.length;
        if (S.filtro === "con" && !k) return false; if (S.filtro === "sin" && k) return false; if (S.filtro === "faltan" && (k === 0 || k === PARTES.length)) return false;
        return !q || [e.sci, e.com, e.fam].concat(Object.keys(e.jar)).some(function (x) { return norm(x).indexOf(q) >= 0; });
      }).sort(function (a, b) { return b.n - a.n; });
    };
    var pinta = function () { mosaico.mount(el, lista(), cfg); };
    input.oninput = function () { S.q = input.value; clearTimeout(t); t = setTimeout(pinta, 120); };
    tabs.onclick = function (ev) { var b = ev.target.closest("[data-filtro]"); if (!b) return; S.filtro = b.dataset.filtro; tabs.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); pinta(); };
    pinta();
  });
})();
