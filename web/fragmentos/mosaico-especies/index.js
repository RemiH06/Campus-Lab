/* Mosaico de especies con buscador: mismo empacador y paspartú que cl-kit.js. Lee los datos de especies; con Grupo en
   Configuración muestra solo esa colección (campo grupo de cada especie; sin campo, todas). */
(function () {
  var sec = fragmentElement.querySelector(".cl-mo");
  if (!sec) return;
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); };
  var enEditor = !!fragmentElement.closest(".page-editor");
  var urlDatos = (sec.dataset.datos || "").trim() || "/documents/d/campuslab/especies";
  var PARTES = ["general", "fruto", "flor", "hoja", "tronco", "arbol_completo"]; /* de la médula hacia la corteza */
  var NOM = { general: "Foto", arbol_completo: "Árbol completo", tronco: "Tronco", hoja: "Hoja", flor: "Flor", fruto: "Fruto" };
  /* un nombre de archivo o, en aves y orquídeas ya publicadas, su ruta larga */
  var foto = function (nombre, tam) { return (nombre.charAt(0) === "/" ? encodeURI(nombre) : "/documents/d/campuslab/" + encodeURIComponent(nombre)) + (tam === "chica" ? "?imageThumbnail=1" : tam === "grande" ? "?imagePreview=1" : ""); };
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
  /* Cantos de aves: cada uno suena por su cuenta y en bucle, con su volumen; "Detener cantos" los apaga todos */
  var sonando = {};
  var parar = sec.querySelector(".cl-cantos-parar");
  var cuentaCantos = function () {
    var n = Object.keys(sonando).length;
    parar.hidden = !n; parar.textContent = "Detener cantos (" + n + ")";
  };
  var marca = function (id, on) {
    [].forEach.call(sec.querySelectorAll('.cl-canto-c[data-id="' + id + '"]'), function (c) {
      c.querySelector(".cl-canto").setAttribute("aria-pressed", String(on));
      c.querySelector(".cl-canto-p").hidden = !on;
      if (on && sonando[id]) c.querySelector("input").value = sonando[id].volume;
    });
  };
  var tocaCanto = function (b) {
    var c = b.closest(".cl-canto-c"), id = c.dataset.id, a = sonando[id];
    if (a) { a.pause(); delete sonando[id]; marca(id, false); cuentaCantos(); return; }
    a = new Audio(encodeURI(b.dataset.canto)); a.loop = true; a.volume = 0.8;
    sonando[id] = a; marca(id, true); cuentaCantos();
    a.play().catch(function () { delete sonando[id]; marca(id, false); cuentaCantos(); });
  };
  parar.onclick = function () { Object.keys(sonando).forEach(function (id) { sonando[id].pause(); delete sonando[id]; marca(id, false); }); cuentaCantos(); };
  var botonCanto = function (e, estilo) {
    if (!e.canto) return "";
    var on = !!sonando[e.id];
    return '<span class="cl-canto-c" data-id="' + esc(e.id) + '"' + (estilo ? ' style="' + estilo + '"' : "") + '>' +
      '<button class="cl-canto" type="button" data-canto="' + esc(e.canto.f) + '" aria-pressed="' + on + '" aria-label="Escuchar el canto de ' + esc(e.com) + '" title="Escuchar el canto">' +
      '<svg class="cl-canto-i" viewBox="0 0 24 24" aria-hidden="true" width="18" height="18"><path d="M4 9v6h4l5 4V5L8 9zm12.5 3a4.5 4.5 0 0 0-2.5-4v8a4.5 4.5 0 0 0 2.5-4z" fill="currentColor"/></svg>' +
      '<span class="cl-canto-b" aria-hidden="true"><i></i><i></i><i></i></span></button>' +
      '<span class="cl-canto-p"' + (on ? "" : " hidden") + '><input type="range" min="0" max="1" step="0.05" value="' + (on ? sonando[e.id].volume : 0.8) + '" aria-label="Volumen del canto de ' + esc(e.com) + '"></span></span>';
  };
  sec.addEventListener("click", function (ev) { var b = ev.target.closest("[data-canto]"); if (b) { ev.preventDefault(); tocaCanto(b); } });
  sec.addEventListener("input", function (ev) {
    if (!ev.target.matches(".cl-canto-p input")) return;
    var a = sonando[ev.target.closest(".cl-canto-c").dataset.id];
    if (a) a.volume = +ev.target.value;
  });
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
          var f = e.fotos[p].f, tam = Math.round(lado * (cub.length === 4 ? 2 : 1));
          return '<a class="cl-mos-c' + (first ? " cl-lbl" : "") + '" href="' + href + '" data-id="' + esc(e.id) + '" data-nombre="' + (first ? nombre : "") + '" style="grid-area:' + area + ";" + margenes(b, cub) + '"' +
            (first ? ' aria-label="' + nombre + (e.fotos.general ? "" : ", " + e.partes.length + " de 5 partes") + '"' : ' tabindex="-1" aria-hidden="true"') + '><img loading="lazy" src="' + esc(foto(f, "chica")) + '" srcset="' + esc(foto(f, "chica") + " 300w, " + foto(f, "grande") + " 1000w") + '" sizes="' + tam + 'px" alt=""></a>' +
            (first ? botonCanto(e, "grid-area:" + area) : "");
        }).join("");
      }).join("");
    }
  };


  var el = sec.querySelector(".cl-mosaico"), input = sec.querySelector("input"), tabs = sec.querySelector(".cl-tabs"), tools = sec.querySelector(".cl-col-tools"), S = { q: "", filtro: "todas" }, t;
  var cfg = { ficha: (sec.dataset.ficha || "").trim() || "especie" }, grupo = (sec.dataset.grupo || "").trim(), jardin = (sec.dataset.jardin || "").trim();
  var conPartes = !grupo || grupo === "Árboles" || grupo === "Palmas", NPARTES = 5;
  /* cl-gabinete.js (rueda y generador de láminas): un solo archivo de Documentos y Medios, que se baja la primera vez que
     se pide y queda para toda la página. Mismo método que el Mapa 3D: el texto se vuelve módulo con un Blob */
  var gabinete = function () {
    if (!window.__clGabP) window.__clGabP = fetch((sec.dataset.gabinete || "").trim() || "/documents/d/campuslab/cl-gabinete", { credentials: "same-origin" })
      .then(function (r) { if (!r.ok) throw new Error("sin cl-gabinete"); return r.text(); })
      .then(function (codigo) { return import(URL.createObjectURL(new Blob([codigo], { type: "text/javascript" }))); })
      .then(function (m) { window.__clGab = m; return m; }, function (err) { window.__clGabP = null; throw err; });
    return window.__clGabP;
  };
  conDatos(function (D) {
    var E = D.especies.filter(function (e) { return (!grupo || !e.grupo || e.grupo === grupo) && (!jardin || e.jar[jardin]); });
    E.forEach(function (e) { e.partes = PARTES.filter(function (p) { return e.fotos[p]; }); });
    var con = E.filter(function (e) { return e.partes.length; }).length, partes = E.reduce(function (s, e) { return s + e.partes.length; }, 0), tot = E.length * NPARTES;
    sec.querySelector(".cl-progreso").innerHTML = "<p><b>" + E.length + "</b> especies · <b>" + con + "</b> con foto" + (conPartes ? " · <b>" + partes + "</b> de " + tot + " partes" : "") + '</p><div class="cl-barra-p" aria-hidden="true"><i style="width:' + (100 * (conPartes ? partes / (tot || 1) : con / (E.length || 1))).toFixed(1) + '%"></i></div>';
    tabs.innerHTML = [["todas", "Todas"], ["con", "Con foto"]].concat(conPartes ? [["faltan", "Les faltan partes"]] : [], [["sin", "Sin foto"]]).map(function (f) { return '<button class="cl-btn" type="button" data-filtro="' + f[0] + '" aria-pressed="' + (f[0] === S.filtro) + '">' + f[1] + "</button>"; }).join("");
    tools.hidden = false;
    var lista = function () {
      var q = norm(S.q.trim());
      return E.filter(function (e) {
        var k = e.partes.length;
        if (S.filtro === "con" && !k) return false; if (S.filtro === "sin" && k) return false; if (S.filtro === "faltan" && (k === 0 || k === NPARTES)) return false;
        return !q || [e.sci, e.com, e.fam].concat(Object.keys(e.jar)).some(function (x) { return norm(x).indexOf(q) >= 0; });
      }).sort(function (a, b) { return b.n - a.n; });
    };
    /* ═══ Vistas: mosaico (fotos), lista por letra (pocas a la vez) y tabla (sin fotos, con CSV) ═══ */
    var cajaMos = sec.querySelector(".cl-mos-caja"), cajaLis = sec.querySelector(".cl-mo-lista"), cajaTab = sec.querySelector(".cl-mo-tabla");
    var vistas = sec.querySelector(".cl-mo-vistas"), letras = sec.querySelector(".cl-mo-letras"), items = sec.querySelector(".cl-mo-items");
    var guardada = ""; try { guardada = localStorage.getItem("cl-mo-vista") || ""; } catch (x) { /* sin almacenamiento: se usa la de Configuración */ }
    S.vista = /^(mosaico|lista|tabla|arbol)$/.test(guardada) ? guardada : ((sec.dataset.vista || "").trim() || "mosaico");
    S.letra = ""; S.orden = "sci"; S.dir = 1;
    var ficha = function (e) { return conParam(cfg.ficha, "id", e.id); };
    /* la Ñ se separa antes de quitar acentos, porque al normalizar se volvería N */
    var inicial = function (s) { var c = String(s || "").trim().charAt(0).toUpperCase(); return c === "Ñ" ? c : norm(c).toUpperCase(); };
    var ABC = "ABCDEFGHIJKLMNÑOPQRSTUVWXYZ".split("");
    var pintaLista = function (L) {
      var hay = {}; L.forEach(function (e) { hay[inicial(e.com)] = 1; hay[inicial(e.sci)] = 1; });
      if (S.letra && !hay[S.letra]) S.letra = "";
      var buscando = !!S.q.trim();
      letras.innerHTML = ABC.map(function (x) { return '<button type="button" data-letra="' + x + '"' + (hay[x] ? "" : " disabled") + ' aria-pressed="' + (!buscando && x === S.letra) + '"' + (x === S.letra ? ' title="Quitar la letra"' : "") + ">" + x + "</button>"; }).join("");
      /* con la letra entran las especies cuyo nombre común o científico empieza con ella; buscando, todas las que coinciden */
      /* sin letra elegida se ven todas; con letra, las que empiezan con ella por nombre común o científico */
      var M = buscando || !S.letra ? L : L.filter(function (e) { return inicial(e.com) === S.letra || inicial(e.sci) === S.letra; });
      /* arriba va el nombre que empieza con la letra; si coinciden los dos, el común */
      var porSci = function (e) { return !buscando && !!S.letra && inicial(e.com) !== S.letra; };
      var clave = function (e) { return norm(porSci(e) ? e.sci : e.com); };
      M = M.slice().sort(function (a, b) { return clave(a) < clave(b) ? -1 : clave(a) > clave(b) ? 1 : 0; });
      items.innerHTML = M.length ? M.map(function (e) {
        var p = e.partes[e.partes.length - 1], otro = e.com !== e.sci;
        var nombres = porSci(e) ? "<b><i>" + esc(e.sci) + "</i></b>" + (otro ? "<span>" + esc(e.com) + "</span>" : "") : "<b>" + esc(e.com) + "</b>" + (otro ? "<i>" + esc(e.sci) + "</i>" : "");
        return '<li><a href="' + esc(ficha(e)) + '">' + (p ? '<img loading="lazy" src="' + esc(foto(e.fotos[p].f, "chica")) + '" alt="">' : '<span class="cl-mo-sinf" aria-hidden="true">?</span>') +
          "<span>" + nombres + (e.fam ? "<small>" + esc(e.fam) + "</small>" : "") + "</span></a>" + botonCanto(e) + "</li>";
      }).join("") : '<li class="cl-mos-vacio">Ninguna especie coincide.</li>';
    };
    var COLS = [["sci", "Nombre científico"], ["com", "Nombre común"], ["fam", "Familia"]]
      .concat(grupo ? [] : [["grupo", "Colección"]], conPartes ? [["n", "Ejemplares"]] : [], [["fotos", conPartes ? "Partes con foto" : "Foto"]]);
    var valor = function (e, k) { return k === "fotos" ? e.partes.length : k === "n" ? (e.n || 0) : (e[k] || ""); };
    var ordenar = function (L) {
      return L.slice().sort(function (a, b) {
        var x = valor(a, S.orden), y = valor(b, S.orden);
        if (typeof x === "string") { x = norm(x); y = norm(y); }
        return (x < y ? -1 : x > y ? 1 : 0) * S.dir || (norm(a.sci) < norm(b.sci) ? -1 : 1);
      });
    };
    var pintaTabla = function (L) {
      L = ordenar(L);
      cajaTab.querySelector("thead").innerHTML = "<tr>" + COLS.map(function (c) {
        var s = S.orden === c[0] ? (S.dir > 0 ? "ascending" : "descending") : "none";
        return '<th scope="col" aria-sort="' + s + '"' + (c[0] === "n" || c[0] === "fotos" ? ' class="cl-num"' : "") + '><button type="button" data-orden="' + c[0] + '">' + c[1] + "</button></th>";
      }).join("") + '<th scope="col"><span class="cl-sr">Ficha</span></th></tr>';
      cajaTab.querySelector("tbody").innerHTML = L.map(function (e) {
        return "<tr>" + COLS.map(function (c) {
          var v = valor(e, c[0]);
          if (c[0] === "sci") return '<th scope="row"><i>' + esc(v) + "</i></th>";
          if (c[0] === "fotos") return '<td class="cl-num">' + (conPartes ? v + " de " + NPARTES : v ? "Sí" : "No") + "</td>";
          if (c[0] === "n") return '<td class="cl-num">' + (v || "") + "</td>";
          return "<td>" + esc(c[0] === "com" && v === e.sci ? "" : v) + "</td>";
        }).join("") + '<td><a href="' + esc(ficha(e)) + '">Ficha<span class="cl-sr"> de ' + esc(e.com) + "</span></a></td></tr>";
      }).join("");
      sec.querySelector(".cl-mo-cuenta").textContent = L.length + (L.length === 1 ? " especie" : " especies");
      cajaTab._filas = L;
    };
    var celda = function (v) { v = String(v == null ? "" : v); return /[",\r\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; };
    cajaTab.querySelector("[data-csv]").onclick = function () {
      var base = location.origin + location.pathname.replace(/[^/]*$/, "");
      var filas = [["nombre_cientifico", "nombre_comun", "familia", "coleccion", "ejemplares", "jardines", "partes_con_foto", "inaturalist", "ficha"]].concat((cajaTab._filas || []).map(function (e) {
        return [e.sci, e.com === e.sci ? "" : e.com, e.fam, e.grupo || "", e.n || "", Object.keys(e.jar).map(function (j) { return j + ": " + e.jar[j]; }).join("; "), e.partes.length, inat(e), new URL(ficha(e), base).href];
      }));
      /* con BOM para que Excel lea los acentos; se arma en el navegador, no hace falta nada del servidor */
      var b = new Blob(["\ufeff" + filas.map(function (f) { return f.map(celda).join(","); }).join("\r\n")], { type: "text/csv;charset=utf-8" });
      var a = document.createElement("a"); a.href = URL.createObjectURL(b); a.download = "especies" + (grupo ? "-" + norm(grupo).replace(/[^a-z0-9]+/g, "-") : "") + ".csv";
      document.body.appendChild(a); a.click(); setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 0);
    };
    /* Árbol taxonómico: rangos de iNaturalist (no es una filogenia con distancias, pero los grupos son los vigentes).
       Las cadenas de un solo hijo se juntan en un renglón ("Plantae › Tracheophyta") para que el árbol no se alargue de más */
    var cajaArb = sec.querySelector(".cl-mo-arbol"), arb = sec.querySelector(".cl-arb"), RANGO = ["Reino", "Filo", "Clase", "Orden", "Familia", "Género"];
    S.cerrados = {};
    var armaArbol = function (L) {
      var raiz = { n: "", k: [], h: {}, clave: "" };
      L.forEach(function (e) {
        var lin = e.lin && e.lin.length ? e.lin : ["Sin clasificar", "", "", "", "", ""], nodo = raiz;
        lin.forEach(function (nom, i) {
          if (!nom) return;
          var hijo = nodo.h[nom];
          if (!hijo) { hijo = nodo.h[nom] = { n: nom, r: i, k: [], h: {}, clave: nodo.clave + "/" + nom }; nodo.k.push(hijo); }
          nodo = hijo;
        });
        nodo.k.push({ e: e });
      });
      /* solo los niveles altos que comparten todas (reino, filo, clase) se juntan en el encabezado; de orden para abajo,
         cada rango tiene su columna para que el árbol se lea igual en todas las ramas */
      while (raiz.k.length === 1 && raiz.k[0].k && raiz.k[0].r <= 2) { var h = raiz.k[0]; raiz.n = raiz.n ? raiz.n + " › " + h.n : h.n; raiz.r = h.r; raiz.k = h.k; raiz.clave = h.clave; }
      var ordena = function (nodo) {
        if (!nodo.k) return; /* hoja: una especie */
        nodo.k.forEach(ordena);
        nodo.k.sort(function (a, b) { var x = norm(a.e ? a.e.sci : a.n), y = norm(b.e ? b.e.sci : b.n); return x < y ? -1 : x > y ? 1 : 0; });
      };
      ordena(raiz);
      return raiz;
    };
    var cuenta = function (n) { return n.e ? 1 : n.k.reduce(function (s, h) { return s + cuenta(h); }, 0); };
    /* La rueda (gabinete del campus) vive en cl-gabinete.js, en Documentos y Medios: se baja solo al abrir el Árbol o
       al pedir una lámina. Si no llega, queda el árbol de renglones de abajo. */
    var hostRueda = document.createElement("div"); hostRueda.className = "cl-mo-rueda"; cajaArb.insertBefore(hostRueda, cajaArb.querySelector(".cl-mo-arbol-v"));
    var rueda = null, ruedaCerr = null, ruedaClave = "";
    var pintaRueda = function (L) {
      var clave = L.map(function (e) { return e.id; }).join(",");
      if (rueda && clave === ruedaClave) return true;
      if (rueda) rueda.destruir();
      ruedaClave = clave; ruedaCerr = new Set();
      if (L.length > 120) window.__clGab.familias(window.__clGab.arbol(L)).forEach(function (k) { ruedaCerr.add(k); }); /* colecciones grandes abren por familias */
      rueda = window.__clGab.rueda(hostRueda, L, { fichaUrl: ficha, cerrados: ruedaCerr });
      return true;
    };
    var pintaArbol = function (L) {
      if (window.__clGab && L.length) { cajaArb.querySelector(".cl-mo-arbol-v").hidden = true; hostRueda.hidden = false; if (pintaRueda(L)) return; }
      hostRueda.hidden = true; cajaArb.querySelector(".cl-mo-arbol-v").hidden = false;
      if (!window.__clGab && L.length) gabinete().then(function () { if (S.vista === "arbol") pinta(); }, function () { /* sin módulo: se queda el árbol de renglones */ });
      if (!L.length) { arb.style.height = ""; arb.innerHTML = '<p class="cl-mos-vacio">Ninguna especie coincide.</p>'; return; }
      var raiz = armaArbol(L), filas = [], lineas = [], prof = 0, FILA = 46;
      /* recorrido: cada hoja (o grupo cerrado) es un renglón; cada grupo queda a la mitad de sus hijos */
      var visita = function (n, d) {
        if (n.e || S.cerrados[n.clave]) { var y = filas.length; filas.push({ n: n, d: d }); prof = Math.max(prof, d); return y; }
        var ys = n.k.map(function (h) { return visita(h, d + 1); });
        n.y = (ys[0] + ys[ys.length - 1]) / 2; n.d = d; n.ys = ys; n.hijos = n.k;
        return n.y;
      };
      var y0 = visita(raiz, 0);
      var ancho = arb.parentNode.clientWidth || 800, COL = Math.max(96, Math.min(150, (ancho - 300) / Math.max(1, prof))), X = function (d) { return 16 + d * COL; }, xh = X(prof);
      arb.style.setProperty("--col", COL - 14 + "px");
      var html = [], dibuja = function (n) {
        if (n.e || S.cerrados[n.clave]) return;
        n.hijos.forEach(function (h, i) {
          var hy = n.ys[i], hx = h.e || S.cerrados[h.clave] ? xh : X(h.d);
          lineas.push("M" + X(n.d) + " " + (n.y * FILA + FILA / 2) + "V" + (hy * FILA + FILA / 2) + "H" + hx);
          if (!h.e && !S.cerrados[h.clave]) dibuja(h);
        });
        if (n.n && n !== raiz) html.push('<button type="button" class="cl-arb-g" data-clave="' + esc(n.clave) + '" aria-expanded="true" style="left:' + X(n.d) + "px;top:" + (n.y * FILA + FILA / 2) + 'px" title="' + RANGO[n.r] + ": " + esc(n.n) + ' (toca para cerrar)"><span' + (n.r === 5 ? ' class="cl-arb-gen"' : "") + ">" + esc(n.n) + "</span></button>");
      };
      dibuja(raiz);
      filas.forEach(function (f, y) {
        var top = y * FILA, n = f.n;
        if (n.e) {
          var e = n.e, p = e.partes[e.partes.length - 1];
          html.push('<a class="cl-arb-h" href="' + esc(ficha(e)) + '" style="left:' + xh + "px;top:" + top + 'px">' + (p ? '<img loading="lazy" src="' + esc(foto(e.fotos[p].f, "chica")) + '" alt="">' : '<span class="cl-mo-sinf" aria-hidden="true">?</span>') +
            "<span><b>" + esc(e.com) + "</b>" + (e.com !== e.sci ? "<i>" + esc(e.sci) + "</i>" : "") + "</span></a>");
        } else {
          html.push('<button type="button" class="cl-arb-g cl-arb-cerrado" data-clave="' + esc(n.clave) + '" aria-expanded="false" style="left:' + xh + "px;top:" + (top + FILA / 2) + 'px" title="' + RANGO[n.r] + ': toca para abrir"><span' + (n.r === 5 ? ' class="cl-arb-gen"' : "") + ">" + esc(n.n) + "</span> <small>" + cuenta(n) + " especies</small></button>");
          lineas.push("M" + X(f.d - 1) + " " + (top + FILA / 2) + "H" + xh);
        }
      });
      arb.style.height = filas.length * FILA + "px"; arb.style.minWidth = xh + 280 + "px";
      cajaArb.querySelector(".cl-arb-raiz").textContent = raiz.n || "";
      arb.innerHTML = '<svg class="cl-arb-l" aria-hidden="true" width="' + (xh + 8) + '" height="' + filas.length * FILA + '"><path d="' + lineas.join("") + '"/></svg>' + html.join("");
    };
    arb.addEventListener("click", function (ev) { var b = ev.target.closest("[data-clave]"); if (!b) return; var k = b.dataset.clave; if (S.cerrados[k]) delete S.cerrados[k]; else S.cerrados[k] = 1; pinta(); var n = arb.querySelector('[data-clave="' + k.replace(/"/g, '\\"') + '"]'); if (n) n.focus(); });
    cajaArb.querySelector("[data-abrir]").parentNode.onclick = function (ev) {
      var b = ev.target.closest("[data-abrir]"); if (!b) return;
      if (rueda && !hostRueda.hidden) { /* la rueda guarda sus grupos cerrados aparte */
        ruedaCerr.clear();
        if (b.dataset.abrir === "familias") window.__clGab.familias(window.__clGab.arbol(lista())).forEach(function (k) { ruedaCerr.add(k); });
        rueda.pinta(true); return;
      }
      S.cerrados = {};
      if (b.dataset.abrir === "familias") lista().forEach(function (e) { if (e.lin) S.cerrados["/" + e.lin.slice(0, 5).filter(Boolean).join("/")] = 1; });
      pinta();
    };
    var pinta = function () {
      var L = lista();
      cajaMos.hidden = S.vista !== "mosaico"; cajaLis.hidden = S.vista !== "lista"; cajaTab.hidden = S.vista !== "tabla"; cajaArb.hidden = S.vista !== "arbol";
      vistas.querySelectorAll("button").forEach(function (b) { b.setAttribute("aria-pressed", String(b.dataset.vista === S.vista)); });
      if (S.vista === "lista") pintaLista(L); else if (S.vista === "tabla") pintaTabla(L); else if (S.vista === "arbol") pintaArbol(L); else mosaico.mount(el, L, cfg);
    };
    var botonLamina = sec.querySelector("[data-lamina]");
    if (botonLamina) botonLamina.onclick = function () {
      botonLamina.disabled = true; botonLamina.setAttribute("aria-busy", "true");
      gabinete().then(function (G) { G.lamina({ lista: E, nombreGrupo: grupo || (sec.querySelector(".cl-h2") || {}).textContent || "Campus Lab" }); },
        function () { sec.querySelector(".cl-aviso-editor").hidden = false; sec.querySelector(".cl-aviso-editor").textContent = "No se pudo abrir el generador de láminas. Intenta de nuevo en un momento."; })
        .then(function () { botonLamina.disabled = false; botonLamina.removeAttribute("aria-busy"); });
    };
    var botonDatos = sec.querySelector("[data-armar-datos]");
    if (botonDatos) botonDatos.onclick = function () {
      botonDatos.disabled = true; botonDatos.setAttribute("aria-busy", "true");
      gabinete().then(function (G) { G.datos({ lista: E, todas: D.especies, nombreGrupo: grupo || (sec.querySelector(".cl-h2") || {}).textContent || "Campus Lab", ficha: ficha,
          interacciones: (sec.dataset.interacciones || "").trim() || "/documents/d/campuslab/interacciones" }); },
        function () { sec.querySelector(".cl-aviso-editor").hidden = false; sec.querySelector(".cl-aviso-editor").textContent = "No se pudo abrir el constructor de datos. Intenta de nuevo en un momento."; })
        .then(function () { botonDatos.disabled = false; botonDatos.removeAttribute("aria-busy"); });
    };
    vistas.onclick = function (ev) { var b = ev.target.closest("[data-vista]"); if (!b) return; S.vista = b.dataset.vista; try { localStorage.setItem("cl-mo-vista", S.vista); } catch (x) { /* no pasa nada */ } pinta(); };
    letras.onclick = function (ev) {
      var b = ev.target.closest("[data-letra]"); if (!b || b.disabled) return;
      S.letra = S.letra === b.dataset.letra ? "" : b.dataset.letra; /* tocar la letra marcada la quita y vuelven todas */
      if (S.q) { S.q = ""; input.value = ""; }
      pinta();
    };
    cajaTab.querySelector("thead").onclick = function (ev) { var b = ev.target.closest("[data-orden]"); if (!b) return; if (S.orden === b.dataset.orden) S.dir = -S.dir; else { S.orden = b.dataset.orden; S.dir = b.dataset.orden === "n" || b.dataset.orden === "fotos" ? -1 : 1; } pinta(); var f = cajaTab.querySelector('[data-orden="' + S.orden + '"]'); if (f) f.focus(); };
    input.oninput = function () { S.q = input.value; clearTimeout(t); t = setTimeout(pinta, 120); };
    tabs.onclick = function (ev) { var b = ev.target.closest("[data-filtro]"); if (!b) return; S.filtro = b.dataset.filtro; tabs.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); }); pinta(); };
    pinta();
  });
})();
